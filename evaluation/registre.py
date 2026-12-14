"""Deux facons d'ecrire dans le corpus : courante et phonetique. Diagnostic.

DODa-10K ecrit la darija comme elle s'entend : والاكين pour ولكن, علا pour على,
لمدينا pour المدينة. Les autres sources locales ont l'ecriture courante, et la
plupart des phrases de DODa-10K y figurent aussi, avec le meme arabizi et une
autre cible. Le modele apprend donc deux reponses a la meme entree, et ses
sorties passent parfois d'une ecriture a l'autre (journal du 30 novembre).

Trois mesures :

  - part de la forme phonetique de quelques mots courants, par source. Les
    couples sont choisis dans le corpus, jamais dans le test ;
  - lignes de DODa-10K dont l'arabizi a une autre cible ailleurs ;
  - sorties au registre phonetique, par un detecteur appris sur des suites de 2 a
    4 lettres, sans ponctuation. Il oppose DODa-10K a un echantillon des autres
    sources. Son seuil laisse 1 % de fausses alertes sur des lignes courantes
    non vues, et il ne juge que les phrases de trois mots et plus.

Le detecteur manque une partie des lignes phonetiques, et peut signaler une
phrase courante. Les erreurs d'une sortie signalee ne viennent pas toutes du
registre : leur part est un ordre de grandeur, pas une mesure de cause.

Rien n'est modifie. Usage, depuis la racine du depot :
    python -m evaluation.registre train_v3.csv predictions.csv [autres.csv ...]
    python -m evaluation.registre train_v3.csv --robustesse rob.csv --contre temoin.csv

La seconde forme compare deux modeles sur les memes entrees bruitees, sorties
de evaluation/robustesse_modele.py. train_v3.csv doit contenir DODa-10K, dont le
detecteur apprend l'ecriture : c'est le fichier d'avant donnees.retirer_source.
"""

import argparse
import collections
import math
import os
import re

import numpy as np
import pandas as pd

from donnees.decouper_test import prelever
from donnees.normalisation import cle_arabe, cle_latine
from evaluation.apparier import signe
from evaluation.evaluate import distance, normaliser
from evaluation.robustesse_modele import lire

PHONETIQUE = "MBZUAI-Paris/DODa-10K"
COUPLES = [("والاكين", "ولكن"), ("علا", "على"), ("لمدينا", "المدينة"),
           ("لخدما", "الخدمة"), ("موشكيل", "مشكل")]
PAR_SOURCE, GRAINE, APPRIS = 2500, 1, 0.7
# Les bruits du critere fixe au journal, puis ceux donnes pour information.
CRITERE = ("capitale", "majuscules")
SUIVIS = CRITERE + ("propre", "emoji", "ponctuation")


def lettres(texte):
    """Lettres arabes seules : la ponctuation trahirait la source, pas l'ecriture."""
    t = re.sub(r"[^ء-ي ]", " ", normaliser(str(texte)))
    return re.sub(r"\s+", " ", t).strip()


def assez_long(textes):
    """Vrai pour les textes normalises d'au moins trois mots, donc deux espaces."""
    return textes.str.count(" ") >= 2


def part_phonetique(train):
    """Pour chaque source et chaque couple : occurrences (phonetique, courante)."""
    lignes = []
    for source, d in train.groupby("source"):
        t = d["darija_norm"].astype(str)
        for phonetique, courante in COUPLES:
            a, b = (int(t.str.count(rf"(?<!\w)و?{m}(?!\w)").sum())
                    for m in (phonetique, courante))
            lignes.append({"source": source, "couple": f"{phonetique}/{courante}",
                           "phonetique": a, "courante": b})
    return pd.DataFrame(lignes)


def contradictions(train, source=PHONETIQUE):
    """Lignes de la source ; celles dont l'arabizi est ailleurs ; et avec une autre cible."""
    cl, ca = train["transliteration"].map(cle_latine), train["darija_norm"].map(cle_arabe)
    ici = train["source"] == source
    ailleurs = ca[~ici].groupby(cl[~ici]).agg(set)
    partage = [(k, a) for k, a in zip(cl[ici], ca[ici]) if k in ailleurs.index]
    return int(ici.sum()), len(partage), sum(a not in ailleurs[k] for k, a in partage)


def grammes(texte):
    """Suites de 2, 3 et 4 caracteres du texte entoure d'espaces."""
    t = f" {texte} "
    return [t[i:i + n] for n in (2, 3, 4) for i in range(len(t) - n + 1)]


def apprendre(phonetiques, courants, minimum=5):
    """Poids de chaque suite de lettres : log-rapport des frequences, lissees."""
    a, b = collections.Counter(), collections.Counter()
    for textes, compte in ((phonetiques, a), (courants, b)):
        for t in textes:
            compte.update(grammes(t))
    vocabulaire = [g for g in set(a) | set(b) if a[g] + b[g] >= minimum]
    na = sum(a[g] for g in vocabulaire) + len(vocabulaire)
    nb = sum(b[g] for g in vocabulaire) + len(vocabulaire)
    return {g: math.log((a[g] + 1) / na) - math.log((b[g] + 1) / nb) for g in vocabulaire}


def score(texte, poids):
    """Positif : plutot phonetique ; negatif : plutot courant."""
    v = [poids[g] for g in grammes(lettres(texte)) if g in poids]
    return float(np.mean(v)) if v else 0.0


def detecteur(train):
    """Poids, seuil, et part des lignes phonetiques non vues retrouvees."""
    d = train.assign(p=train["darija_norm"].map(lettres))
    d = d[assez_long(d["p"])]
    pho = d[d["source"] == PHONETIQUE].sample(frac=1, random_state=GRAINE)["p"]
    cou = pd.concat([x.sample(min(len(x), PAR_SOURCE), random_state=GRAINE)
                     for s, x in d[d["source"] != PHONETIQUE].groupby("source", sort=False)])
    cou = cou.sample(frac=1, random_state=GRAINE)["p"]
    i, j = int(APPRIS * len(pho)), int(APPRIS * len(cou))
    poids = apprendre(pho[:i], cou[:j])
    seuil = float(np.percentile([score(t, poids) for t in cou[j:]], 99))
    retrouve = float(np.mean([score(t, poids) > seuil for t in pho[i:]]))
    return poids, seuil, retrouve, len(pho) - i, len(cou) - j


def mesurer_sorties(d, poids, seuil):
    """Sorties phonetiques, celles dont la reference ne l'est pas, et leurs erreurs."""
    r, s = d["darija_norm"].map(normaliser), d["prediction"].map(normaliser)
    long_ = assez_long(r.map(lettres))
    ref = r.map(lambda t: score(t, poids) > seuil) & long_
    sor = s.map(lambda t: score(t, poids) > seuil) & long_
    erreurs = pd.Series([distance(a, b) for a, b in zip(s, r)], index=d.index)
    seules = sor & ~ref
    return {"phrases": int(long_.sum()), "references": int(ref.sum()), "sorties": int(sor.sum()),
            "sorties seules": int(seules.sum()), "erreurs": int(erreurs[seules].sum()),
            "toutes les erreurs": int(erreurs.sum())}


def basculements(temoin, modele, poids, seuil, bruit, partie="evaluation"):
    """Sorties phonetiques des deux modeles, sur les memes phrases d'un bruit.

    quittent : phonetiques chez le temoin seulement ; arrivent : chez le modele
    seulement. Seules les references de trois mots et plus sont comptees.
    """
    a, b = (x[(x["bruit"] == bruit) & (x["partie"] == partie) & ~x["refusee"]]
            .set_index("id") for x in (temoin, modele))
    if set(a.index) != set(b.index):
        raise ValueError(f"les deux fichiers n'ont pas les memes phrases pour {bruit}")
    a = a[assez_long(a["darija_norm"].map(lettres))]
    b = b.loc[a.index]
    if not a["entree"].equals(b["entree"]):
        raise ValueError(f"les deux fichiers n'ont pas les memes entrees pour {bruit}")
    qa, qb = (x["sortie"].map(lambda t: score(t, poids) > seuil) for x in (a, b))
    quittent, arrivent = int((qa & ~qb).sum()), int((~qa & qb).sum())
    return {"phrases": len(a), "temoin": int(qa.sum()), "modele": int(qb.sum()),
            "quittent": quittent, "arrivent": arrivent, "p": signe(quittent, arrivent)}


def main():
    """Affiche le diagnostic de l'ecriture phonetique.

    Juge aussi des predictions, ou compare un modele a son temoin sur des
    entrees bruitees.
    """
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("train", help="corpus d'entrainement, avec DODa-10K")
    p.add_argument("predictions", nargs="*")
    p.add_argument("--robustesse", help="sorties bruitees du modele a juger")
    p.add_argument("--contre", help="sorties bruitees de son temoin")
    a = p.parse_args()
    if bool(a.robustesse) != bool(a.contre) or not (a.predictions or a.robustesse):
        p.error("donner des predictions, ou --robustesse avec --contre")
    train = pd.read_csv(a.train, usecols=["transliteration", "darija_norm", "source"],
                        low_memory=False).dropna()

    f = part_phonetique(train)
    f["part"] = [f"{100 * x / (x + y):.0f} % ({x + y})" if x + y else "-"
                 for x, y in zip(f["phonetique"], f["courante"])]
    print("== part de la forme phonetique, par source (occurrences des deux formes)")
    print(f.pivot(index="source", columns="couple", values="part").to_string())

    n, partage, autre = contradictions(train)
    print(f"\n== {PHONETIQUE} : {partage} lignes sur {n} ({100 * partage / n:.1f} %) ont leur "
          f"arabizi dans une autre source, dont {autre} avec une autre cible")

    poids, seuil, retrouve, n_pho, n_cou = detecteur(train)
    print(f"\n== detecteur : 1 % de fausses alertes sur {n_cou} lignes courantes non vues, "
          f"{100 * retrouve:.1f} % des {n_pho} lignes phonetiques non vues retrouvees")
    if a.robustesse:
        temoin, modele = lire(a.contre), lire(a.robustesse)
        print("\n== evaluation, memes phrases : sorties phonetiques, temoin puis modele")
        for bruit in SUIVIS:
            m = basculements(temoin, modele, poids, seuil, bruit)
            print(f"  {bruit:12}{'[critere]' if bruit in CRITERE else '':10}"
                  f"{m['temoin']:>3} -> {m['modele']:>3} sur {m['phrases']} ; "
                  f"{m['quittent']} quittent, {m['arrivent']} arrivent, p = {m['p']:.4f}")
    if a.predictions:
        print("\nsorties au registre phonetique, phrases de trois mots et plus :")
    for chemin in a.predictions:
        for nom, d in zip(("reglage", "evaluation"), prelever(pd.read_csv(chemin))):
            m = mesurer_sorties(d, poids, seuil)
            print(f"  {os.path.basename(chemin)[:30]:31}{nom:11}{m['sorties']:>3} sur {m['phrases']} "
                  f"({100 * m['sorties'] / m['phrases']:.1f} %), references {m['references']} ; "
                  f"{m['sorties seules']} sans la reference, {m['erreurs']} des "
                  f"{m['toutes les erreurs']} erreurs "
                  f"({100 * m['erreurs'] / max(m['toutes les erreurs'], 1):.1f} %)")


if __name__ == "__main__":
    main()
