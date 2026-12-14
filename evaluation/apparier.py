"""Deux modeles, phrase par phrase, sur les memes phrases de TerjamaBench.

Un CER global bouge aussi par hasard : sur 678 phrases, un ecart de trois
milliemes reste dans le bruit (journal du 21 novembre). Ce script compare deux
fichiers de predictions phrase par phrase, sur le reglage et sur l'evaluation :
phrases exactes gagnees et perdues, phrases meilleures et pires, chacune avec
le test du signe ; puis par variete regionale et par theme.

Le test du signe compte les phrases qui gagnent ou perdent des caracteres, et
les phrases exactes. Il ne dit rien de la taille d'un ecart, ni du WER. Le
bootstrap apparie complete : il retire les phrases au hasard avec remise, les
memes pour les deux modeles, et donne l'intervalle a 95 % de chaque ecart de
CER, WER et SA. Un intervalle qui contient 0 ne permet pas d'etablir un ecart,
sans prouver l'egalite. Il suppose les phrases independantes, ce que les
quasi-doublons du test ne respectent pas tout a fait, et ne mesure pas la
variation d'un entrainement a l'autre.

Il compte aussi les sorties restees en latin, et les caracteres que le modele
ajoute ou oublie le plus : espaces, ل et ا (journal du 21 novembre).
Avec --sans-latin, la comparaison se restreint aux phrases ou aucune des deux
sorties n'a de latin. Ce n'est qu'un diagnostic : la selection depend des
sorties, et une phrase recopiee en latin par un modele en sort.

--harmoniser applique donnees/harmoniser.py aux predictions, jamais aux
references : « apres » mesure ce que les regles apportent a un modele, « deux »
juge un entrainement harmonise contre un temoin qui a recu les memes regles.

La ventilation par categorie se lit avec :
    python -m evaluation.erreurs apres.csv avant.csv

Usage, depuis la racine du depot :
    python -m evaluation.apparier apres.csv avant.csv
    python -m evaluation.apparier apres.csv avant.csv --sans-latin
"""

import argparse
import collections
import math
import re

import numpy as np
import pandas as pd

from donnees.decouper_test import prelever
from donnees.harmoniser import harmoniser
from evaluation.erreurs import aligner
from evaluation.evaluate import distance, mesurer, normaliser
from evaluation.relecture import par_phrase

LATIN = re.compile(r"[A-Za-z]")
SURVEILLES = (" ", "ل", "ا")
TIRAGES = 10_000
GRAINE_BOOTSTRAP = 20261130


def signe(gagnees, perdues):
    """Test du signe bilateral exact : p de voir un ecart au moins aussi grand
    si chaque phrase avait une chance sur deux de pencher d'un cote."""
    n = gagnees + perdues
    if not n:
        return 1.0
    k = min(gagnees, perdues)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def a_du_latin(texte):
    """Vrai si le texte normalise contient une lettre latine."""
    return bool(LATIN.search(normaliser(str(texte))))


def comparer(d):
    """Metriques des deux modeles et bilan apparie, sur un cadre a colonnes
    darija_norm, avant et apres."""
    ref = d["darija_norm"].map(normaliser)
    a, b = par_phrase(ref, d["avant"]), par_phrase(ref, d["apres"])
    ma = mesurer(ref, d["avant"].map(normaliser))
    mb = mesurer(ref, d["apres"].map(normaliser))
    gagnees = int((b["exacte"] & ~a["exacte"]).sum())
    perdues = int((~b["exacte"] & a["exacte"]).sum())
    mieux = int((b["erreurs"] < a["erreurs"]).sum())
    pire = int((b["erreurs"] > a["erreurs"]).sum())
    return {
        "phrases": len(d),
        "cer": (ma["cer"], mb["cer"]), "wer": (ma["wer"], mb["wer"]),
        "sa": (ma["exactitude"], mb["exactitude"]),
        "exactes": (int(a["exacte"].sum()), int(b["exacte"].sum())),
        "latin": (int(d["avant"].map(a_du_latin).sum()),
                  int(d["apres"].map(a_du_latin).sum())),
        "gagnees": gagnees, "perdues": perdues, "p_exactes": signe(gagnees, perdues),
        "mieux": mieux, "pire": pire, "p_phrases": signe(mieux, pire),
    }


def _comptes(references, predictions):
    """Par phrase : erreurs et longueur en caracteres, en mots, et exactitude."""
    lignes = []
    for r, p in zip(references, predictions):
        r, p = normaliser(str(r)), normaliser(str(p))
        lignes.append((distance(p, r), len(r), distance(p.split(), r.split()),
                       len(r.split()), p == r))
    return np.array(lignes, dtype=float)


def _metriques(comptes, poids):
    """CER, WER et SA de chaque tirage, au niveau du corpus comme mesurer."""
    s = poids @ comptes
    return np.stack([s[:, 0] / s[:, 1], s[:, 2] / s[:, 3],
                     s[:, 4] / poids.sum(axis=1)], axis=1)


def intervalles(d, tirages=TIRAGES, graine=GRAINE_BOOTSTRAP):
    """Ecart apres - avant de chaque metrique, et son intervalle a 95 %."""
    a = _comptes(d["darija_norm"], d["avant"])
    b = _comptes(d["darija_norm"], d["apres"])
    n = len(d)
    ecart = (_metriques(b, np.ones((1, n))) - _metriques(a, np.ones((1, n))))[0]
    poids = np.random.default_rng(graine).multinomial(n, np.full(n, 1 / n), size=tirages)
    tires = _metriques(b, poids) - _metriques(a, poids)
    bas, haut = np.percentile(tires, [2.5, 97.5], axis=0)
    return {m: (float(ecart[i]), float(bas[i]), float(haut[i]))
            for i, m in enumerate(("cer", "wer", "sa"))}


def asymetries(references, predictions, caracteres=SURVEILLES):
    """Pour chaque caractere, combien de fois il est en trop ou manquant."""
    comptes = collections.Counter()
    for r, p in zip(references, predictions):
        for nature, avant, apres in aligner(normaliser(str(p)), normaliser(str(r))):
            if nature == "en trop" and avant in caracteres:
                comptes[(avant, "en trop")] += 1
            elif nature == "manquant" and apres in caracteres:
                comptes[(apres, "manquant")] += 1
    return comptes


def afficher(nom, c):
    """Affiche les metriques avant et apres, et les deux tests du signe."""
    print(f"\n== {nom}, {c['phrases']} phrases")
    print(f"{'':8}{'CER':>9}{'WER':>9}{'SA':>8}{'exactes':>9}{'latin':>7}")
    for i, lib in enumerate(("avant", "apres")):
        print(f"{lib:8}{c['cer'][i]:>9.4f}{100 * c['wer'][i]:>8.1f}%{100 * c['sa'][i]:>7.1f}%"
              f"{c['exactes'][i]:>9}{c['latin'][i]:>7}")
    print(f"exactes gagnees / perdues : {c['gagnees']} / {c['perdues']}, "
          f"p = {c['p_exactes']:.3f}")
    print(f"phrases meilleures / pires : {c['mieux']} / {c['pire']}, "
          f"p = {c['p_phrases']:.3f}")


def afficher_intervalles(ic):
    """Affiche les ecarts de CER, WER et SA, avec leur intervalle a 95 %."""
    (c, cb, ch), (w, wb, wh), (s, sb, sh) = ic["cer"], ic["wer"], ic["sa"]
    print("ecart apres - avant, intervalle a 95 % (bootstrap apparie) :")
    print(f"  CER {c:+.4f} [{cb:+.4f} ; {ch:+.4f}]")
    for nom, e, bas, haut in (("WER", w, wb, wh), ("SA ", s, sb, sh)):
        print(f"  {nom} {100 * e:+.1f} points [{100 * bas:+.1f} ; {100 * haut:+.1f}]")


def par_groupe(d, colonne):
    """Affiche la comparaison pour chaque valeur d'une colonne."""
    print(f"\n== evaluation, par {colonne}")
    print(f"{'avant -> apres':22}{'phrases':>8}{'CER':>17}{'WER %':>15}{'SA %':>15}"
          f"{'meilleures':>12}{'pires':>7}{'latin apres':>13}")
    for valeur, x in sorted(d.groupby(colonne), key=lambda kv: -len(kv[1])):
        c = comparer(x)
        print(f"{str(valeur)[:22]:22}{c['phrases']:>8}"
              f"{c['cer'][0]:>9.4f}->{c['cer'][1]:.4f}"
              f"{100 * c['wer'][0]:>9.1f}->{100 * c['wer'][1]:>4.1f}"
              f"{100 * c['sa'][0]:>9.1f}->{100 * c['sa'][1]:>4.1f}{c['mieux']:>12}{c['pire']:>7}{c['latin'][1]:>13}")


def main():
    """Compare deux fichiers de predictions, phrase par phrase.

    Raises:
        SystemExit: les deux fichiers ne portent pas les memes phrases.
    """
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("apres", help="predictions du modele a juger")
    p.add_argument("avant", help="predictions du modele de reference")
    p.add_argument("--sans-latin", action="store_true",
                   help="seulement les phrases ou aucune sortie n'a de latin")
    p.add_argument("--harmoniser", choices=["apres", "deux"],
                   help="harmonise les predictions du premier fichier, ou des deux")
    a = p.parse_args()

    apres, avant = pd.read_csv(a.apres), pd.read_csv(a.avant)
    if apres["id"].tolist() != avant["id"].tolist():
        raise SystemExit("les deux fichiers ne portent pas les memes phrases")
    d = apres.rename(columns={"prediction": "apres"}).assign(avant=avant["prediction"])
    cotes = {"apres": ["apres"], "deux": ["apres", "avant"]}
    for colonne in cotes.get(a.harmoniser, []):
        d[colonne] = d[colonne].map(lambda t: harmoniser(normaliser(str(t))))
    # Le prelevement se fait sur les 850 phrases, avant tout filtre : il est
    # stratifie et seme, et ne retomberait pas sur les memes phrases sinon.
    reglage, evaluation = prelever(d)
    if a.sans_latin:
        garder = lambda x: x[~(x["avant"].map(a_du_latin) | x["apres"].map(a_du_latin))]
        d, reglage, evaluation = garder(d), garder(reglage), garder(evaluation)
        print("Phrases ou aucune des deux sorties n'a de latin : diagnostic seulement.")

    for nom, x in (("reglage", reglage), ("evaluation", evaluation)):
        afficher(nom, comparer(x))
        afficher_intervalles(intervalles(x))
    par_groupe(evaluation, "annotator_dialect")
    par_groupe(evaluation, "topic")

    print(f"\n== caracteres en trop ou manquants, sur les {len(d)} phrases")
    av = asymetries(d["darija_norm"], d["avant"])
    ap = asymetries(d["darija_norm"], d["apres"])
    for car in SURVEILLES:
        for nature in ("en trop", "manquant"):
            k = (car, nature)
            print(f"  {car!r:>5} {nature:<10}{av[k]:>6}{ap[k]:>6}{ap[k] - av[k]:>+6}")

    latines = d[d["avant"].map(a_du_latin) | d["apres"].map(a_du_latin)]
    if len(latines):
        print(f"\n== {len(latines)} phrases ou une sortie garde du latin")
        for _, x in latines.iterrows():
            print(f"  {x['id']}  {x['transliteration']}\n    avant : {x['avant']}"
                  f"\n    apres : {x['apres']}")


if __name__ == "__main__":
    main()
