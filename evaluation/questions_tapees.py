"""Le modele garde-t-il un « ? » tape par l'utilisateur ?

Un « ? » de l'entree doit devenir un ؟. Le tableau de robustesse ne voit pas
cette perte : pour le bruit « ponctuation », il compare les sorties sans
ponctuation (journal du 1er decembre). Ce script relit les sorties de ce bruit
pour deux modeles, et compte les ؟ perdus parmi les entrees qui ont un « ? ».

Il ne dit pas si la phrase est une vraie question : il verifie que le signe
tape n'est pas efface, sans lire la reference. Aucune phrase n'est affichee.

Les deux fichiers sont ceux de evaluation.robustesse_modele, jeu « base ».

Usage, depuis la racine du depot :
    python -m evaluation.questions_tapees rob_apres.csv rob_avant.csv
"""

import argparse

import pandas as pd

from evaluation.apparier import signe

BRUIT = "ponctuation"


def lire(d):
    """Les entrees du bruit qui portent un « ? » et que l'API accepte."""
    d = d[(d["bruit"] == BRUIT) & d["entree"].astype(str).str.contains("?", regex=False)
          & (d["refusee"].astype(str) != "True")]
    return d.set_index("id")


def reunir(apres, avant):
    """Reunit les deux modeles : vrai si la sortie contient un ؟.

    Raises:
        SystemExit: les deux passes ne portent pas sur les memes entrees.
    """
    a, b = lire(avant), lire(apres)
    if a["entree"].to_dict() != b["entree"].to_dict():
        raise SystemExit("les deux fichiers ne portent pas les memes entrees")
    garde = {nom: x["sortie"].fillna("").astype(str).str.contains("؟")
             for nom, x in (("avant", a), ("apres", b))}
    return b[["partie", "entree"]].assign(**garde)


def compter(d):
    """Les ؟ perdus par chaque modele, et les changements de l'un a l'autre."""
    avant, apres = d["avant"].astype(bool), d["apres"].astype(bool)
    retires, ajoutes = int((avant & ~apres).sum()), int((~avant & apres).sum())
    return {"entrees": len(d), "perdus_avant": int((~avant).sum()),
            "perdus_apres": int((~apres).sum()), "retires": retires,
            "ajoutes": ajoutes, "p": signe(retires, ajoutes)}


def main():
    """Affiche les pertes des deux modeles, sur le reglage puis sur l'evaluation."""
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("apres", help="sorties de robustesse du modele a juger")
    p.add_argument("avant", help="sorties de robustesse de son temoin")
    a = p.parse_args()
    d = reunir(pd.read_csv(a.apres), pd.read_csv(a.avant))
    for partie in ("reglage", "evaluation"):
        c = compter(d[d["partie"] == partie])
        print(f"{partie} : {c['entrees']} entrees avec un « ? » ; ؟ perdus "
              f"{c['perdus_avant']} -> {c['perdus_apres']} ; {c['retires']} retires, "
              f"{c['ajoutes']} ajoutes, p = {c['p']:.4f}")


if __name__ == "__main__":
    main()
