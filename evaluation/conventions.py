"""Quelle part du WER vient des conventions d'ecriture ? Diagnostic, pas metrique.

La darija n'a pas d'orthographe officielle : le meme mot s'ecrit اللي ou لي,
« dans la maison » فالدار, ف الدار ou في الدار. Chaque ecart avec la reference
compte pour un mot faux. Ce script neutralise ces conventions, des deux cotes,
une a une puis en cumul, et rend a chaque pas les trois metriques du projet :
CER, WER et exactitude de phrase (SA).

La mesure stricte reste la principale (journal du 25 novembre). Les autres
lignes sont des plafonds, de plus en plus permissifs : certaines regles
confondent des mots distincts. PO-01 rejette par exemple la neutralisation de
ة et ه pour cette raison. Le squelette, sans voyelles longues ni hamzas, en
confond davantage encore : il borne ce que l'orthographe peut expliquer.

Dans le theme incorrect_spellings, la reference porte elle aussi des fautes
volontaires (البوم pour اليوم). Un modele qui ecrit juste y est compte faux ;
--sans-fautes l'ecarte.

Usage, depuis la racine du depot :
    python -m evaluation.conventions predictions.csv [autres.csv ...] [--sans-fautes]
"""

import argparse
import os
import re
import unicodedata

import pandas as pd

from donnees.decouper_test import prelever
from evaluation.evaluate import mesurer, normaliser

# Mots qui commencent comme un present en كا sans en etre un.
PAS_UN_PRESENT = r"(?!كان|كاين|كاتب)"


def ponctuation(t):
    """Remplace chaque signe de ponctuation par une espace."""
    return "".join(" " if unicodedata.category(c).startswith("P") else c for c in t)


def hamzas(t):
    """Ramene les lettres a hamza a leur support, et retire ء seule."""
    return re.sub("[أإآ]", "ا", t).replace("ؤ", "و").replace("ئ", "ي").replace("ء", "")


def finales(t):
    """ة, ه et ا confondus en fin de mot."""
    return re.sub(r"[ةه](?!\w)", "ا", t)


def velaires(t):
    """Ramene ڭ, گ et ݣ a ك, ڤ a ف, et پ a ب."""
    return re.sub("[ڭگݣ]", "ك", t).replace("ڤ", "ف").replace("پ", "ب")


def clitiques(t):
    """« في الدار » et « ف الدار » valent « فالدار » ; de meme ب ل و د ك isoles."""
    t = re.sub(r"(?<!\w)في (?=\w)", "ف ", t)
    return re.sub(r"(?<!\w)([فبلودك]) (?=\w)", r"\1", t)


def relatif(t):
    """Ecrit اللي le relatif لي, seulement quand il forme un mot entier."""
    return re.sub(r"(?<!\w)لي(?!\w)", "اللي", t)


def present(t):
    """كايدير vaut كيدير, كاتدير vaut كتدير."""
    return re.sub(rf"(?<!\w)(و?){PAS_UN_PRESENT}كا(?=[يت]\w\w)", r"\1ك", t)


def squelette(t):
    """Retire les voyelles longues, ة, ى et les hamzas."""
    return re.sub("[اويىةأإآؤئء]", "", t)


CONVENTIONS = [
    ("ponctuation ignoree", ponctuation),
    ("hamzas", hamzas),
    ("ة ه ا en fin de mot", finales),
    ("velaires, ڤ/ف, پ/ب", velaires),
    ("clitiques, في et ف", clitiques),
    ("اللي / لي", relatif),
    ("كاي / كي", present),
]


def appliquer(texte, regles):
    """Normalise un texte, puis lui applique les regles dans l'ordre."""
    t = normaliser(str(texte))
    for regle in regles:
        t = re.sub(r"\s+", " ", regle(t)).strip()
    return t


def noter(d, regles):
    """CER, WER et exactitude de phrase, apres les regles, des deux cotes."""
    m = mesurer(d["darija_norm"].map(lambda t: appliquer(t, regles)),
                d["prediction"].map(lambda t: appliquer(t, regles)))
    return m["cer"], m["wer"], m["exactitude"]


def ligne(nom, notes):
    """Affiche CER, WER et SA de chaque fichier, sous un meme jeu de regles."""
    print(f"{nom:<26}" + "".join(f"{c:>9.4f}{100 * w:>7.1f}{100 * s:>7.1f}  "
                                 for c, w, s in notes))


def main():
    """Mesure chaque fichier sous des conventions de plus en plus tolerantes."""
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("fichiers", nargs="+", help="fichiers de predictions")
    p.add_argument("--sans-fautes", action="store_true",
                   help="sans le theme incorrect_spellings, aux references fautives")
    a = p.parse_args()

    jeux = []
    for f in a.fichiers:
        _, evaluation = prelever(pd.read_csv(f))
        if a.sans_fautes:
            evaluation = evaluation[evaluation["topic"] != "incorrect_spellings"]
        jeux.append(evaluation)
    print(f"{len(jeux[0])} phrases d'evaluation ; pour chaque fichier : CER, WER %, SA %")
    for f in a.fichiers:
        print("  ", os.path.basename(f))

    print("\n== chaque convention seule")
    ligne("strict", [noter(d, []) for d in jeux])
    for nom, regle in CONVENTIONS:
        ligne(nom, [noter(d, [regle]) for d in jeux])

    print("\n== en cumul")
    regles = []
    ligne("strict", [noter(d, regles) for d in jeux])
    for nom, regle in CONVENTIONS:
        regles.append(regle)
        ligne("+ " + nom, [noter(d, regles) for d in jeux])
    ligne("+ squelette (borne)", [noter(d, regles + [squelette]) for d in jeux])


if __name__ == "__main__":
    main()
