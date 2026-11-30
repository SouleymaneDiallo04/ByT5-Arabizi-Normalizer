"""Robustesse du modele servi a un arabizi ecrit autrement.

L'exigence ENF-08 (evaluation/test_robustesse.py) verifie qu'aucune entree
bruitee ne fait planter la baseline. Elle ne dit pas ce que le modele perd en
qualite quand l'arabizi n'est pas ecrit comme dans TerjamaBench. Ce script le
mesure : il bruite l'arabizi des 850 phrases, un seul bruit a la fois, et
compare phrase par phrase la sortie bruitee a la sortie propre.

Chaque bruit imite une habitude des vrais messages : majuscule du telephone,
lettres allongees, fautes de frappe, voyelles omises, conventions d'ecriture
d'un autre scripteur (sh ou x pour ch, 5 pour kh...). Le tirage est seme par
phrase et par bruit : deux executions bruitent pareil (ENF-04). Seules les
phrases qu'un bruit modifie entrent dans sa mesure.

Le modele passe par le chemin du service : nettoyer, puis Normaliseur, en int8
comme servi (QUANTIFIE=0 pour le fp32). Une entree bruitee que l'API
refuserait, plus de MAX_OCTETS octets, est comptee puis ecartee.

Deux bruits ajoutent ce que la reference ne porte pas : emojis et ponctuation.
Le modele n'est pas juge sur leur recopie. Pour eux, reference, sortie propre
et sortie bruitee sont comparees sans emojis, ou sans ponctuation.

Les resultats sont donnes sur le reglage et sur l'evaluation. Choisir quel
bruit traiter se fait sur le reglage ; l'evaluation ne sert qu'a mesurer.

Usage, depuis la racine du depot, dans l'image du service (README) :
    python -m evaluation.robustesse_modele            decode, ecrit robustesse.csv
    python -m evaluation.robustesse_modele --relire   relit robustesse.csv
"""

import argparse
import random
import re
import time
import unicodedata

import pandas as pd

from evaluation.apparier import signe
from evaluation.evaluate import mesurer as metriques
from evaluation.evaluate import normaliser
from evaluation.relecture import par_phrase
from service.normaliseur import MAX_OCTETS, nettoyer
from service.pretraitement import EMOJI

FICHIER = "robustesse.csv"
CACHE = "robustesse_cache.csv"
LOT = 64
VOYELLES = set("aeiouAEIOU")


def voisines(rangees):
    """Pour chaque lettre, ses voisines de gauche et de droite sur sa rangee."""
    return {c: [r[k] for k in (j - 1, j + 1) if 0 <= k < len(r)]
            for r in rangees for j, c in enumerate(r)}


VOISINES = voisines(("azertyuiop", "qsdfghjklm", "wxcvbn"))
VOISINES_QWERTY = {
    c: propres for c, v in voisines(("qwertyuiop", "asdfghjkl", "zxcvbnm")).items()
    if (propres := [x for x in v if x not in VOISINES[c]])}
VOYELLES_PROCHES = {"a": ["e"], "e": ["a", "i"], "i": ["e"], "o": ["u"], "u": ["o"]}
EMOJIS = ["😂", "🙏", "😍", "👍", "❤️"]
PONCTUATIONS = ["!!!", "???", "...", "?!", "!!"]


# --- Les bruits. Chacun prend une phrase et un tirage, rend la phrase bruitee.

def capitale(p, tirage):
    """Le telephone met une majuscule a la premiere lettre."""
    return p[:1].upper() + p[1:]


def majuscules(p, tirage):
    """Met toute la phrase en majuscules."""
    return p.upper()


def allonger(p, tirage):
    """Une voyelle repetee quatre fois dans un mot : bzaaaaf."""
    mots = p.split()
    choix = [i for i, m in enumerate(mots) if any(c in VOYELLES for c in m)]
    if not choix:
        return p
    i = tirage.choice(choix)
    m = mots[i]
    j = max(k for k, c in enumerate(m) if c in VOYELLES)
    mots[i] = m[:j] + m[j] * 4 + m[j + 1:]
    return " ".join(mots)


def ponctuer(p, tirage):
    """Ajoute une ponctuation tiree au hasard a la fin."""
    return p.rstrip() + tirage.choice(PONCTUATIONS)


def emojier(p, tirage):
    """Ajoute un emoji tire au hasard a la fin, avec ou sans espace."""
    return p.rstrip() + tirage.choice(["", " "]) + tirage.choice(EMOJIS)


def fauter(p, tirage):
    """Deux caracteres voisins echanges dans un mot d'au moins quatre."""
    mots = p.split()
    choix = [(i, j) for i, m in enumerate(mots) if len(m) >= 4
             for j in range(len(m) - 1)
             if m[j].isalnum() and m[j + 1].isalnum() and m[j] != m[j + 1]]
    if not choix:
        return p
    i, j = tirage.choice(choix)
    m = mots[i]
    mots[i] = m[:j] + m[j + 1] + m[j] + m[j + 2:]
    return " ".join(mots)


def sans_voyelles(p, tirage):
    """Les voyelles internes d'un mot omises, comme en SMS : mzyan devient mzyn."""
    mots = p.split()
    choix = [i for i, m in enumerate(mots)
             if len(m) >= 4 and any(c in VOYELLES for c in m[1:-1])]
    if not choix:
        return p
    i = tirage.choice(choix)
    m = mots[i]
    mots[i] = m[0] + "".join(c for c in m[1:-1] if c not in VOYELLES) + m[-1]
    return " ".join(mots)


def coller(p, tirage):
    """Une espace oubliee entre deux mots."""
    mots = p.split()
    if len(mots) < 2:
        return p
    i = tirage.randrange(len(mots) - 1)
    return " ".join(mots[:i] + [mots[i] + mots[i + 1]] + mots[i + 2:])


# --- Bruits neufs, jamais montres au premier entrainement bruite (jeu « trois » de
# donnees/bruiter_entrainement.py). Le jeu « cinq » apprend la consonne oubliee et
# la lettre voisine : il se juge avec les bruits neufs2, plus bas.

def _une_lettre(p, tirage, convient, remplacer):
    """Change une lettre, tiree parmi celles qui conviennent dans les mots d'au
    moins quatre caracteres."""
    mots = p.split()
    choix = [(i, j) for i, m in enumerate(mots) if len(m) >= 4
             for j, c in enumerate(m) if convient(c)]
    if not choix:
        return p
    i, j = tirage.choice(choix)
    m = mots[i]
    mots[i] = m[:j] + remplacer(m[j]) + m[j + 1:]
    return " ".join(mots)


def oublier(p, tirage):
    """Une consonne oubliee. Les voyelles sont exclues : l'entrainement bruite
    en omet deja."""
    return _une_lettre(p, tirage,
                       lambda c: c.isascii() and c.isalpha() and c not in VOYELLES,
                       lambda c: "")


def doubler(p, tirage):
    """Une lettre tapee deux fois."""
    return _une_lettre(p, tirage, lambda c: c.isascii() and c.isalpha(), lambda c: c * 2)


def voisine(p, tirage):
    """Une lettre remplacee par sa voisine de rangee, sur un clavier AZERTY."""
    def remplacer(c):
        """Le caractere choisi, dans la casse de l'original."""
        v = tirage.choice(VOISINES[c.lower()])
        return v.upper() if c.isupper() else v
    return _une_lettre(p, tirage, lambda c: c.lower() in VOISINES, remplacer)


# --- Bruits neufs2 : absents des jeux d'entrainement « trois » et « cinq ».

def ajouter(p, tirage):
    """Une touche voisine (AZERTY) frappee en plus, juste apres la bonne."""
    return _une_lettre(p, tirage, lambda c: c.lower() in VOISINES,
                       lambda c: c + tirage.choice(VOISINES[c.lower()]))


def couper(p, tirage):
    """Une espace en trop dans un mot, chaque morceau gardant deux caracteres."""
    mots = p.split()
    choix = [(i, j) for i, m in enumerate(mots) for j in range(2, len(m) - 1)
             if m[j - 1].isalnum() and m[j].isalnum()]
    if not choix:
        return p
    i, j = tirage.choice(choix)
    mots[i] = mots[i][:j] + " " + mots[i][j:]
    return " ".join(mots)


def changer_voyelle(p, tirage):
    """Une voyelle prise pour une proche : a/e, e/i, o/u."""
    def remplacer(c):
        """Le caractere choisi, dans la casse de l'original."""
        v = tirage.choice(VOYELLES_PROCHES[c.lower()])
        return v.upper() if c.isupper() else v
    return _une_lettre(p, tirage, lambda c: c.lower() in VOYELLES_PROCHES, remplacer)


def voisine_qwerty(p, tirage):
    """Une voisine de rangee sur un clavier QWERTY, qui ne l'est pas en AZERTY.

    Ces paires ne sont jamais apprises : le modele qui les corrige a appris a
    corriger une lettre remplacee, et non retenu des paires de lettres.
    """
    def remplacer(c):
        """Le caractere choisi, dans la casse de l'original."""
        v = tirage.choice(VOISINES_QWERTY[c.lower()])
        return v.upper() if c.isupper() else v
    return _une_lettre(p, tirage, lambda c: c.lower() in VOISINES_QWERTY, remplacer)


def convention(motif, remplacement):
    """Un autre scripteur, une autre convention, appliquee partout."""
    def bruit(p, tirage):
        """Remplace chaque occurrence du motif, sans tenir compte de la casse."""
        return re.sub(motif, remplacement, p, flags=re.IGNORECASE)
    return bruit


def chiffre(c, lettre):
    """Un chiffre-lettre remplace par une lettre, dans les mots seulement :
    le 7 de « 7 ayam » est un nombre et reste."""
    return convention(rf"(?<=[A-Za-z]){c}|{c}(?=[A-Za-z])", lettre)


def sans_emojis(t):
    """Le texte sans emojis, ses espaces ramenes a un seul."""
    return re.sub(r"\s+", " ", EMOJI.sub("", t)).strip()


def sans_ponctuation(t):
    """Le texte sans ponctuation, ses espaces ramenes a un seul."""
    t = "".join(c for c in t if not unicodedata.category(c).startswith("P"))
    return re.sub(r"\s+", " ", t).strip()


# nom, bruit, transformation appliquee avant de comparer
BRUITS = [
    ("capitale", capitale, None),
    ("majuscules", majuscules, None),
    ("allongement", allonger, None),
    ("ponctuation", ponctuer, sans_ponctuation),
    ("emoji", emojier, sans_emojis),
    ("faute de frappe", fauter, None),
    ("voyelles omises", sans_voyelles, None),
    ("mots colles", coller, None),
    ("ch en sh", convention("ch", "sh"), None),
    ("ch en x", convention("ch", "x"), None),
    ("ou en u", convention("ou", "u"), None),
    ("kh en 5", convention("kh", "5"), None),
    ("9 en q", chiffre("9", "q"), None),
    ("7 en h", chiffre("7", "h"), None),
]
BRUITS_NEUFS = [
    ("consonne oubliee", oublier, None),
    ("lettre doublee", doubler, None),
    ("lettre voisine", voisine, None),
]
BRUITS_NEUFS2 = [
    ("lettre ajoutee", ajouter, None),
    ("mot coupe", couper, None),
    ("voyelle changee", changer_voyelle, None),
    ("voisine qwerty", voisine_qwerty, None),
]
JEUX = {"base": BRUITS, "neufs": BRUITS_NEUFS, "neufs2": BRUITS_NEUFS2}
TOUS = BRUITS + BRUITS_NEUFS + BRUITS_NEUFS2


def bruiter(test, bruits=BRUITS):
    """Une ligne par phrase et par bruit qui la modifie, plus la phrase propre."""
    lignes = []
    for x in test.itertuples():
        texte = str(x.transliteration)
        lignes.append({"id": x.id, "bruit": "propre", "entree": texte, "refusee": False})
        for nom, bruit, _ in bruits:
            b = bruit(texte, random.Random(f"{nom}|{x.id}"))
            if nettoyer(b) == nettoyer(texte):
                continue
            lignes.append({"id": x.id, "bruit": nom, "entree": b,
                           "refusee": len(nettoyer(b).encode("utf-8")) > MAX_OCTETS})
    return pd.DataFrame(lignes)


def decoder(entrees, regles=(), cache=CACHE):
    """Sorties du modele servi pour chaque entree, a travers les regles.

    Le modele ne voit chaque texte qu'une fois : ses sorties sont gardees dans
    un cache, par revision et variante. C'est possible parce que le decodage
    est deterministe, une phrase a la fois en int8 (service/normaliseur.py).
    """
    import os

    from service.normaliseur import Normaliseur
    from service.pretraitement import appliquer

    n = Normaliseur()
    cle = f"{n.revision}:{n.variante}"
    print(f"modele : {n.nom}@{n.revision[:7]} en {n.variante} ; regles : "
          f"{', '.join(regles) or 'aucune'}")
    connu = {}
    if os.path.exists(cache):
        c = pd.read_csv(cache, keep_default_na=False)
        c = c[c["modele"] == cle]
        connu = {e: (s, float(conf), f == "True")
                 for e, s, conf, f in zip(c["texte"], c["sortie"], c["confiance"], c["complete"])}
    debut, nouveaux = time.time(), []

    def modele(textes):
        """Rend une sortie par texte ; ne decode que ceux absents du cache."""
        manquants = [t for t in dict.fromkeys(textes) if t not in connu]
        for i in range(0, len(manquants), LOT):
            lot = manquants[i:i + LOT]
            for t, r in zip(lot, n.normaliser(lot)):
                connu[t] = r
                nouveaux.append((cle, t) + tuple(r))
            fait = i + len(lot)
            print(f"  {fait}/{len(manquants)} textes nouveaux, "
                  f"{(time.time() - debut) / fait:.2f} s par texte", flush=True)
            pd.DataFrame(nouveaux, columns=["modele", "texte", "sortie", "confiance", "complete"]
                         ).to_csv(cache, mode="a", index=False, encoding="utf-8",
                                  header=not os.path.exists(cache))
            nouveaux.clear()
        return [connu[t] for t in textes]

    return [s for s, _, _ in appliquer(modele, [nettoyer(e) for e in entrees], regles)]


def mesurer(d, transformation=None):
    """CER, WER, exactitude (SA) et bilan apparie, sur les phrases d'un bruit.

    d porte darija_norm, propre et bruitee, une ligne par phrase.
    """
    t = transformation or (lambda x: x)
    ref, a, b = (d[c].map(lambda x: t(normaliser(str(x))))
                 for c in ("darija_norm", "propre", "bruitee"))
    pa, pb = par_phrase(ref, a), par_phrase(ref, b)
    ma, mb = metriques(ref, a), metriques(ref, b)
    mieux, pire = int((pb["erreurs"] < pa["erreurs"]).sum()), int((pb["erreurs"] > pa["erreurs"]).sum())
    perdues = int((pa["exacte"] & ~pb["exacte"]).sum())
    gagnees = int((~pa["exacte"] & pb["exacte"]).sum())
    return {"phrases": len(d),
            "cer_propre": ma["cer"], "cer_bruite": mb["cer"],
            "wer_propre": ma["wer"], "wer_bruite": mb["wer"],
            "sa_propre": ma["exactitude"], "sa_bruite": mb["exactitude"],
            "changees": int((a.values != b.values).sum()),
            "mieux": mieux, "pire": pire, "p": signe(mieux, pire),
            "perdues": perdues, "gagnees": gagnees, "p_exactes": signe(gagnees, perdues)}


def taux(m):
    """WER puis SA, propres -> bruites, en pourcentage."""
    return (f"{100 * m['wer_propre']:>8.1f}->{100 * m['wer_bruite']:>4.1f}"
            f"{100 * m['sa_propre']:>8.1f}->{100 * m['sa_bruite']:>4.1f}")


def tableau(resultats, partie):
    """Affiche, pour chaque bruit, son effet sur le CER, le WER et la SA."""
    d = resultats[resultats["partie"] == partie]
    propre = d[d["bruit"] == "propre"].set_index("id")
    tout = mesurer(propre.assign(propre=propre["sortie"], bruitee=propre["sortie"]))
    print(f"\n== {partie}, {len(propre)} phrases ; CER propre de toutes : "
          f"{tout['cer_propre']:.4f}, WER {100 * tout['wer_propre']:.1f} %, "
          f"SA {100 * tout['sa_propre']:.1f} %")
    print(f"{'bruit':<17}{'phrases':>8}{'refusees':>9}{'CER propre':>11}{'bruite':>8}"
          f"{'ecart':>8}{'WER %':>14}{'SA %':>14}{'changees':>9}{'pires/meill.':>13}{'p':>7}{'exactes -/+':>12}")
    for nom, _, t in TOUS:
        x = d[d["bruit"] == nom]
        refusees = int(x["refusee"].sum())
        x = x[~x["refusee"]].set_index("id")
        if x.empty:
            continue
        m = mesurer(x.assign(propre=propre.loc[x.index, "sortie"],
                             bruitee=x["sortie"]), t)
        ecart = (m["cer_bruite"] - m["cer_propre"]) / max(m["cer_propre"], 1e-9)
        print(f"{nom:<17}{m['phrases']:>8}{refusees:>9}{m['cer_propre']:>11.4f}"
              f"{m['cer_bruite']:>8.4f}{100 * ecart:>+7.0f}%{taux(m)}{m['changees']:>9}"
              f"{m['pire']:>7}/{m['mieux']:<5}{m['p']:>7.3f}"
              f"{m['perdues']:>7}/{m['gagnees']:<4}")


def exemples(resultats, partie, n=2):
    """Les phrases que chaque bruit degrade le plus, pour lire ce qui se passe."""
    from evaluation.evaluate import distance

    d = resultats[(resultats["partie"] == partie) & ~resultats["refusee"]]
    propre = d[d["bruit"] == "propre"].set_index("id")
    print(f"\n== exemples, {partie}")
    for nom, _, t in TOUS:
        t = t or (lambda x: x)
        x = d[d["bruit"] == nom].set_index("id")
        if x.empty:
            continue
        ref = x["darija_norm"].map(lambda r: t(normaliser(str(r))))
        ea = [distance(t(normaliser(str(s))), r) for s, r in zip(propre.loc[x.index, "sortie"], ref)]
        eb = [distance(t(normaliser(str(s))), r) for s, r in zip(x["sortie"], ref)]
        ecart = pd.Series([b - a for a, b in zip(ea, eb)], index=x.index).sort_values()
        print(f"-- {nom}")
        for i in ecart.index[::-1][:n]:
            if ecart[i] <= 0:
                break
            print(f"  {ecart[i]:+d}  {propre.loc[i, 'entree']}  ->  {x.loc[i, 'entree']}\n"
                  f"       propre : {propre.loc[i, 'sortie']}\n       bruite : {x.loc[i, 'sortie']}")


def lire(chemin):
    """Lit un fichier de sorties, la colonne refusee etant convertie en booleen."""
    r = pd.read_csv(chemin, keep_default_na=False)
    r["refusee"] = r["refusee"].astype(str) == "True"
    return r


def comparer_passes(base, autre, partie):
    """Les memes entrees, deux passes : sans puis avec des regles, ou deux modeles."""
    cles = ["id", "bruit"]
    d = base.merge(autre[cles + ["sortie"]], on=cles, suffixes=("_base", "_regles"))
    d = d[(d["partie"] == partie) & ~d["refusee"]]
    print(f"\n== {partie} : passe --contre -> passe --fichier, sur les memes entrees")
    print(f"{'bruit':<17}{'phrases':>8}{'changees':>9}{'CER contre':>11}{'fichier':>8}{'WER %':>14}{'SA %':>14}"
          f"{'pires/meill.':>13}{'p':>7}{'exactes -/+':>12}")
    for nom, t in [("propre", None)] + [(nom, t) for nom, _, t in TOUS]:
        x = d[d["bruit"] == nom]
        if x.empty:
            continue
        m = mesurer(x.assign(propre=x["sortie_base"], bruitee=x["sortie_regles"]), t)
        print(f"{nom:<17}{m['phrases']:>8}{m['changees']:>9}{m['cer_propre']:>11.4f}"
              f"{m['cer_bruite']:>8.4f}{taux(m)}{m['pire']:>7}/{m['mieux']:<5}{m['p']:>7.3f}"
              f"{m['perdues']:>7}/{m['gagnees']:<4}")


def main():
    """Decode les phrases bruitees, ou relit leurs sorties, puis affiche les mesures."""
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--relire", action="store_true", help="relit --fichier sans decoder")
    p.add_argument("--fichier", default=FICHIER, help="fichier des sorties, ecrit ou relu")
    p.add_argument("--regles", default="",
                   help="regles de service/pretraitement.py, separees par des virgules")
    p.add_argument("--partie", choices=["reglage", "evaluation", "toutes"], default="toutes")
    p.add_argument("--jeu", choices=list(JEUX), default="base",
                   help="base : les 14 bruits ; neufs : trois fautes absentes du premier "
                        "entrainement bruite ; neufs2 : quatre fautes absentes des deux")
    p.add_argument("--contre", help="autre fichier de sorties : compare les deux passes")
    p.add_argument("--cache", default=CACHE,
                   help="cache des sorties ; un par modele quand le modele est un dossier local")
    a = p.parse_args()
    regles = tuple(r for r in a.regles.split(",") if r)
    parties = ["reglage", "evaluation"] if a.partie == "toutes" else [a.partie]

    if not a.relire:
        from huggingface_hub import hf_hub_download

        from donnees.decouper_test import DEPOT, TEST, prelever
        test = pd.read_csv(hf_hub_download(DEPOT, f"splits/{TEST}", repo_type="dataset"))
        reglage, _ = prelever(test)
        test["partie"] = ["reglage" if i in reglage.index else "evaluation" for i in test.index]
        test = test[test["partie"].isin(parties)]
        lignes = bruiter(test, JEUX[a.jeu])
        print(f"{len(lignes)} entrees, dont {int(lignes['refusee'].sum())} que l'API refuserait")
        a_decoder = lignes[~lignes["refusee"]]
        lignes.loc[a_decoder.index, "sortie"] = decoder(a_decoder["entree"].tolist(), regles, a.cache)
        colonnes = ["id", "partie", "darija_norm", "topic", "annotator_dialect", "mot_isole"]
        lignes = lignes.merge(test[colonnes], on="id")
        lignes.to_csv(a.fichier, index=False, encoding="utf-8-sig")
        print(f"ecrit dans {a.fichier}")

    resultats = lire(a.fichier)
    if a.contre:
        for partie in parties:
            comparer_passes(lire(a.contre), resultats, partie)
        return
    for partie in parties:
        tableau(resultats, partie)
    exemples(resultats, parties[0])


if __name__ == "__main__":
    main()
