"""Deux conventions d'ecriture harmonisees, dans les cibles d'entrainement.

Les sources se contredisent, et le modele hesite (journal du 30 novembre) :

  - « ف ال » devient « فال ». Les references du reglage collent 11 fois sur 11 ;
    les autres clitiques sont deja colles, et restent hors de la regle. « في ال »
    n'est pas touche : c'est un autre mot, que le test emploie aussi ;
  - la virgule latine devient arabe, comme le demande PO-03. Pas entre deux
    chiffres (10,000), ni contre une lettre latine : PO-02 ne touche pas au
    francais.

La regle sert a deux endroits : sur les cibles d'un fichier d'entrainement, et
sur les sorties d'un modele (evaluation/apparier.py --harmoniser). Jamais sur
une reference. normaliser_cible n'est pas modifiee : elle fixe aussi la
reference du test, et tous les chiffres publies en dependent.

Elle s'applique au melange final et non au train seul : NileChat en fournit 42 %.
Le dev n'est pas touche, pour que la perte de depart reste comparable.

Usage, apres donnees.melanger :
    python -m donnees.harmoniser train_melange.csv train_harmonise.csv
"""

import re
import sys

import pandas as pd

ARABE = "[ء-ي]"
FA_ISOLE = re.compile(rf"(?<!\w)(و?ف) (?=ال{ARABE})")
FA_COLLE = re.compile(rf"(?<!\w)و?فال(?={ARABE})")
LATIN = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ]")


def coller_fa(texte):
    """Colle « ف » a l'article qui suit : ف الدار devient فالدار."""
    return FA_ISOLE.sub(r"\1", texte)


def virgule_arabe(texte):
    """Ecrit la virgule latine en arabe.

    Elle reste latine entre deux chiffres et a cote d'une lettre latine.
    """
    def remplacer(m):
        """La virgule a ecrire, d'apres les caracteres voisins."""
        avant, apres = texte[:m.start()], texte[m.end():]
        if avant[-1:].isdigit() and apres[:1].isdigit():
            return ","
        voisins = avant.rstrip()[-1:] + apres.lstrip()[:1]
        return "," if LATIN.search(voisins) else "،"
    return re.sub(",", remplacer, texte)


def harmoniser(texte):
    """Applique les deux regles a une cible ou a une sortie, jamais a une reference."""
    return virgule_arabe(coller_fa(texte))


def harmoniser_fichier(d):
    """Cibles harmonisees, et bilan par source : lignes, formes avant, changements."""
    if d["id"].astype(str).str.startswith("terjama_").any():
        raise ValueError("ce fichier contient des phrases du test : ses "
                         "references ne se modifient pas")
    avant = d["darija_norm"]
    plein = avant.notna()
    textes = avant[plein].astype(str)
    fa, virgule = textes.map(coller_fa), textes.map(virgule_arabe)
    bilan = pd.DataFrame({
        "source": d.loc[plein, "source"].astype(str),
        "lignes": 1,
        "fal colle": textes.str.count(FA_COLLE),
        "f al isole": textes.str.count(FA_ISOLE),
        "lignes fal": (fa != textes).astype(int),
        "lignes virgule": (virgule != textes).astype(int),
    }).groupby("source").sum()
    d = d.copy()
    d.loc[plein, "darija_norm"] = textes.map(harmoniser)
    return d, bilan.sort_values("lignes", ascending=False)


def main():
    """Harmonise un fichier de paires et affiche les lignes changees par source.

    Raises:
        SystemExit: nombre d'arguments incorrect.
    """
    if len(sys.argv) != 3:
        raise SystemExit("usage : python -m donnees.harmoniser entree.csv sortie.csv")
    entree, sortie = sys.argv[1:3]
    d, bilan = harmoniser_fichier(pd.read_csv(entree, low_memory=False))
    d.to_csv(sortie, index=False, encoding="utf-8-sig")
    print("avant harmonisation, par source ; les deux dernieres colonnes comptent "
          "les lignes changees")
    print(bilan.to_string())
    total = bilan.sum()
    print(f"total : {total['lignes fal']} lignes changees pour « ف ال », "
          f"{total['lignes virgule']} pour la virgule, sur {total['lignes']}")
    print(f"ecrit dans {sortie}")


if __name__ == "__main__":
    main()
