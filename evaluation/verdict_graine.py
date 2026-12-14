"""Applique la regle sur la graine, telle que le journal l'a fixee.

L'entrainement harmonise est compare a son temoin de meme graine. La regle et
son garde-fou sont dans docs/project/decisions.md (30 novembre et 1er decembre
2026). Ce script, ecrit avant de lire les predictions, calcule l'issue sans
laisser de place au jugement :

  - la comparaison qui decide porte sur les deux checkpoints du pas 7 500 ;
  - celle de controle, sur les deux modeles gardes par l'entrainement ;
  - si leurs issues different, le resultat est non concluant.

Les regles de sortie sont appliquees aux deux modeles. Seule l'evaluation
decide, et aucune phrase n'est affichee. Les controles des poids et de la
relecture se font avant (journal du 1er decembre) : ce script ne les refait pas.

Usage, depuis la racine du depot :
    python -m evaluation.verdict_graine \
        --decide harmonise_7500.csv temoin_7500.csv \
        --controle harmonise.csv temoin.csv
"""

import argparse

import pandas as pd

from donnees.decouper_test import prelever
from evaluation.apparier import comparer, intervalles
from evaluation.questions import afficher, garde_fou, preparer, retirer, suivre

CONFIRME = "gain confirme"
NON_CONCLUANT = "non concluant"
NON_REPRODUIT = "gain non reproduit"
NON_RETENU = "non retenu"
LATIN_MAX = 2


def issue(comparaison, ic, suivi, sans):
    """Issue d'une comparaison, et ses raisons si le modele n'est pas retenu.

    Args:
        comparaison: bilan de evaluation.apparier.comparer.
        ic: ecarts et intervalles de CER, WER et SA.
        suivi: ؟ retires et ajoutes sur les questions probables.
        sans: memes ecarts que `ic`, calcules sans aucun ؟.
    """
    sa, bas, _ = ic["sa"]
    raisons = [f"{m.upper()} significativement pire" for m in ("cer", "wer") if ic[m][1] > 0]
    if comparaison["latin"][1] > LATIN_MAX:
        raisons.append(f"{comparaison['latin'][1]} sorties en latin")
    if sa <= 0:
        tableau, raisons = NON_REPRODUIT, []
    elif bas <= 0:
        tableau, raisons = NON_CONCLUANT, []
    else:
        tableau = NON_RETENU if raisons else CONFIRME

    gardees, gain = garde_fou(suivi, sans)
    garde = ([] if gardees else ["perte significative de ؟"])
    # Une SA qui baisse deja avec les ؟ a sa propre issue : la repeter n'apprend rien.
    if not gain and sa > 0:
        garde.append("pas de gain de SA sans les ؟")
    if not garde:
        return tableau, raisons
    if tableau in (NON_CONCLUANT, NON_REPRODUIT):
        raisons = [f"issue du tableau : {tableau}"]
    return NON_RETENU, garde + raisons


def verdict(decide, controle):
    """Issue finale : celle des deux comparaisons, ou non concluant si elles different."""
    return decide if decide == controle else NON_CONCLUANT


def analyser(apres, avant):
    """Affiche une comparaison sur l'evaluation, et rend son issue et ses raisons."""
    _, x = prelever(preparer(apres, avant))
    y = x.assign(**{c: x[c].map(retirer) for c in ("darija_norm", "avant", "apres")})
    c, ic, sans, s = comparer(x), intervalles(x), intervalles(y), suivre(x)
    afficher(f"avec les ؟, {len(x)} phrases", c, ic)
    print(f"   sorties en latin : {c['latin'][0]} -> {c['latin'][1]}")
    afficher("sans les ؟", comparer(y), sans)
    print(f"-- ؟ final parmi {s['questions']} questions probables : {s['avant']} -> "
          f"{s['apres']} ; {s['retires']} retires, {s['ajoutes']} ajoutes, p = {s['p']:.3f}")
    nature, raisons = issue(c, ic, s, sans)
    print(f"-- issue : {nature}" + "".join(f" ; {r}" for r in raisons))
    return nature, raisons


def main():
    """Analyse les deux comparaisons, puis affiche le verdict."""
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    for nom, aide in (("--decide", "pas 7 500"), ("--controle", "modeles gardes")):
        p.add_argument(nom, nargs=2, required=True, metavar=("HARMONISE", "TEMOIN"),
                       help=f"predictions du modele harmonise puis de son temoin, {aide}")
    a = p.parse_args()

    natures = []
    for nom, fichiers in (("comparaison qui decide, pas 7 500", a.decide),
                          ("comparaison de controle, modeles gardes", a.controle)):
        print(f"\n== {nom} : {fichiers[0]} contre {fichiers[1]}")
        natures.append(analyser(*(pd.read_csv(f) for f in fichiers))[0])
    print(f"\n== verdict : {verdict(*natures)}")


if __name__ == "__main__":
    main()
