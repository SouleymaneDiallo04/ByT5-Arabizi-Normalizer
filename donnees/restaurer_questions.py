"""Remet le ؟ des cibles dont l'arabizi finit par un « ? » tape.

DODa-audio a perdu presque tous ses ؟ : 1 516 de ses lignes ont un « ? » en
arabizi et aucun ؟ en arabe. Elles apprennent au modele a effacer un signe que
l'utilisateur a tape (journal du 1er decembre).

La regle ne devine rien. Elle agit seulement si l'arabizi finit par un « ? » et
que la cible n'a ni « ? » ni ؟, et ne finit pas par une autre ponctuation. Un
« ? » au milieu de la phrase est laisse : sa place en arabe n'est pas connue.
Jamais sur une reference du test, ni sur le dev, pour que sa perte reste
comparable.

Seule la colonne darija_norm change, celle qu'apprend le modele. Les lignes,
leur ordre et leur arabizi ne changent pas.

Usage, avant donnees.bruiter_entrainement et donnees.melanger :
    python -m donnees.restaurer_questions entree.csv sortie.csv
"""

import re
import sys

import pandas as pd

QUESTION_FINALE = re.compile(r"\?[\s!.?]*$")
PONCTUATION_FINALE = tuple(".!,;:…،؛")


def restaurer(arabizi, arabe):
    """La cible avec son ؟ final si l'arabizi en a un, sinon la cible telle quelle."""
    texte = arabe.rstrip()
    if (not texte or not QUESTION_FINALE.search(arabizi) or "؟" in texte or "?" in texte
            or texte.endswith(PONCTUATION_FINALE)):
        return arabe
    return texte + "؟"


def restaurer_fichier(d):
    """Cibles restaurees, et nombre de lignes changees par source.

    Raises:
        ValueError: le fichier contient des phrases du test.
    """
    if d["id"].astype(str).str.startswith("terjama_").any():
        raise ValueError("ce fichier contient des phrases du test : ses "
                         "references ne se modifient pas")
    plein = d["darija_norm"].notna() & d["transliteration"].notna()
    avant = d.loc[plein, "darija_norm"].astype(str)
    apres = pd.Series([restaurer(l, a) for l, a in
                       zip(d.loc[plein, "transliteration"].astype(str), avant)],
                      index=avant.index, dtype=object)
    changees = d.loc[plein, "source"][apres != avant]
    d = d.copy()
    d.loc[plein, "darija_norm"] = apres
    return d, changees.value_counts()


def main():
    """Restaure un fichier de paires et affiche les lignes changees par source.

    Raises:
        SystemExit: nombre d'arguments incorrect.
    """
    if len(sys.argv) != 3:
        raise SystemExit("usage : python -m donnees.restaurer_questions entree.csv sortie.csv")
    entree, sortie = sys.argv[1:3]
    d, bilan = restaurer_fichier(pd.read_csv(entree, low_memory=False))
    d.to_csv(sortie, index=False, encoding="utf-8-sig")
    print(f"{int(bilan.sum())} cibles ont retrouve leur ؟, sur {len(d)} lignes")
    print(bilan.to_string())
    print(f"ecrit dans {sortie}")


if __name__ == "__main__":
    main()
