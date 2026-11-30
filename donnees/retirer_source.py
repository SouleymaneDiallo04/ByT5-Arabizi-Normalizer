"""Copie un fichier d'entrainement sans une de ses sources, pour une experience.

La source reste dans le corpus : seul un entrainement compare a son temoin dit
s'il faut l'ecarter (journal du 30 novembre, DODa-10K). L'ordre et le contenu
des autres lignes ne changent pas.

Usage, depuis le dossier des donnees, apres donnees.ajouter_source :
    python -m donnees.retirer_source train_v3.csv train_sans_doda10k.csv \\
        MBZUAI-Paris/DODa-10K
"""

import sys

import pandas as pd


def retirer(train, source):
    """Les lignes des autres sources, dans leur ordre d'origine.

    Raises:
        ValueError: source absente. Une faute de frappe dans son nom rendrait
            un fichier complet, et l'experience ne mesurerait rien.
    """
    masque = train["source"] == source
    if not masque.any():
        raise ValueError(f"source absente : {source} ; presentes : "
                         f"{', '.join(sorted(train['source'].astype(str).unique()))}")
    return train[~masque].reset_index(drop=True)


def main():
    """Point d'entree : lit, retire la source, ecrit et affiche le bilan."""
    if len(sys.argv) != 4:
        raise SystemExit("usage : python -m donnees.retirer_source entree.csv "
                         "sortie.csv source")
    entree, sortie, source = sys.argv[1:4]
    train = pd.read_csv(entree, low_memory=False)
    reste = retirer(train, source)
    reste.to_csv(sortie, index=False, encoding="utf-8-sig")
    print(f"{len(train)} lignes lues, {len(train) - len(reste)} retirees ({source}), "
          f"{len(reste)} ecrites dans {sortie}")
    print(reste["source"].value_counts().to_string())


if __name__ == "__main__":
    main()
