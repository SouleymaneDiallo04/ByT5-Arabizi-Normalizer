"""Calcule les mesures des figures et des tableaux, et les ecrit dans mesures.json.

Les predictions ne sont pas publiees : ce script les lit en local, et seul son
resultat, des agregats, est verse dans le depot. tracer.py dessine les figures a
partir de mesures.json, et tests/test_article.py verifie que l'article cite bien
ces valeurs.

Chaque intervalle est un bootstrap a 95 % : 10 000 tirages des phrases, avec
remise. L'ecart entre deux systemes est apparie, les memes phrases etant tirees
pour les deux. Ces intervalles supposent les phrases independantes, et ne
mesurent pas la variation d'un entrainement a l'autre.

Usage, depuis la racine du depot :
    python -m docs.figures.mesurer DOSSIER_DES_PREDICTIONS
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from donnees.decouper_test import prelever
from evaluation.evaluate import distance, normaliser

SORTIE = Path(__file__).with_name("mesures.json")
SYSTEMES = [
    ("baseline", "Baseline, dictionnaire et règles", "baseline_predictions.csv"),
    ("reference", "ByT5, corpus seul", "byt5_predictions.csv"),
    ("melange1", "ByT5, mélange 1", "byt5_melange.csv"),
    ("melange2", "ByT5, mélange 2", "byt5_melange2.csv"),
    ("melange3", "ByT5, mélange 3", "byt5_melange3.csv"),
    ("candidat", "ByT5, sans DODa-10K", "mesures_locales/byt5_sans_doda10k.csv"),
    # Servi depuis le 14 decembre 2026 (journal des decisions).
    ("questions", "ByT5, questions (servi)", "mesures_locales/byt5_questions.csv"),
]
LONGUEURS = [("1 mot", 1, 1), ("2 ou 3", 2, 3), ("4 ou 5", 4, 5), ("6 à 8", 6, 8),
             ("9 et plus", 9, 10**6)]
TIRAGES, GRAINE = 10_000, 20261130


def comptes(d):
    """Par phrase : erreurs et longueur en caracteres, en mots, et exactitude."""
    lignes = []
    for r, p in zip(d["darija_norm"], d["prediction"]):
        r, p = normaliser(str(r)), normaliser(str(p))
        lignes.append((distance(p, r), len(r), distance(p.split(), r.split()),
                       len(r.split()), p == r))
    return np.array(lignes, dtype=float)


def metriques(c, poids):
    """CER, WER et exactitude de phrase (SA), au niveau du corpus, par tirage."""
    s = poids @ c
    return np.stack([s[:, 0] / s[:, 1], s[:, 2] / s[:, 3],
                     s[:, 4] / poids.sum(axis=1)], axis=1)


def tirages(n):
    """Nombre de fois ou chaque phrase est tiree, pour chaque tirage."""
    return np.random.default_rng(GRAINE).multinomial(n, np.full(n, 1 / n), size=TIRAGES)


def resume(valeurs, tirees):
    """Valeur et intervalle a 95 % de chaque metrique, arrondis."""
    bas, haut = np.percentile(tirees, [2.5, 97.5], axis=0)
    return {m: {"valeur": round(float(valeurs[i]), 6), "bas": round(float(bas[i]), 6),
                "haut": round(float(haut[i]), 6)}
            for i, m in enumerate(("cer", "wer", "sa"))}


def mesurer(c):
    """Mesures d'un systeme sur les phrases de c."""
    n = len(c)
    return resume(metriques(c, np.ones((1, n)))[0], metriques(c, tirages(n)))


def ecart(a, b):
    """Ecart apparie des mesures de b a celles de a, sur les memes phrases."""
    n, w = len(a), tirages(len(a))
    un = np.ones((1, n))
    return resume((metriques(b, un) - metriques(a, un))[0], metriques(b, w) - metriques(a, w))


def main():
    """Lit les predictions, calcule toutes les mesures et ecrit mesures.json."""
    if len(sys.argv) != 2:
        raise SystemExit("usage : python -m docs.figures.mesurer DOSSIER_DES_PREDICTIONS")
    dossier = Path(sys.argv[1])
    jeux = {}
    for cle, _, fichier in SYSTEMES:
        _, jeux[cle] = prelever(pd.read_csv(dossier / fichier))
    ref = jeux["melange3"]
    for cle, d in jeux.items():
        if d["id"].tolist() != ref["id"].tolist():
            raise SystemExit(f"{cle} ne porte pas les memes phrases")
    c = {cle: comptes(d) for cle, d in jeux.items()}

    mots = c["melange3"][:, 3]
    regions = ref["annotator_dialect"].to_numpy()
    effectifs = ref["annotator_dialect"].value_counts()
    isole = ref["mot_isole"].to_numpy(dtype=bool)
    resultat = {
        "phrases": len(ref), "tirages": TIRAGES, "graine": GRAINE,
        "systemes": [{"cle": k, "nom": nom, **mesurer(c[k])} for k, nom, _ in SYSTEMES],
        "ecarts": {
            "melange3 - baseline": ecart(c["baseline"], c["melange3"]),
            "melange3 - reference": ecart(c["reference"], c["melange3"]),
            "candidat - melange3": ecart(c["melange3"], c["candidat"]),
            "questions - baseline": ecart(c["baseline"], c["questions"]),
            "questions - melange3": ecart(c["melange3"], c["questions"]),
        },
        "longueurs": [{"nom": nom, "phrases": int(m.sum()),
                       **{k: mesurer(c[k][m])["sa"] for k in ("baseline", "melange3")}}
                      for nom, bas, haut in LONGUEURS
                      for m in [(mots >= bas) & (mots <= haut)]],
        "regions": [{"nom": r, "phrases": int(n),
                     **{k: mesurer(c[k][regions == r])["cer"] for k in ("baseline", "melange3")}}
                    for r, n in effectifs.items()],
        "mots isoles": {"phrases": int(isole.sum()), **mesurer(c["melange3"][isole])},
        "phrases entieres": {"phrases": int((~isole).sum()), **mesurer(c["melange3"][~isole])},
    }
    SORTIE.write_text(json.dumps(resultat, ensure_ascii=False, indent=1) + "\n",
                      encoding="utf-8", newline="\n")
    print(f"{SORTIE} ecrit, {len(ref)} phrases")


if __name__ == "__main__":
    main()
