"""Regle du choix des couches int8 du modele a servir (journal du 7 decembre 2026).

Deux configurations sont comparees au meme modele en pleine precision, sur les
172 phrases du reglage, en decodant une phrase a la fois comme le service :

  116  tout sauf la tete et la sortie des feed-forward de l'encodeur ;
  129  toutes les couches lineaires.

Une configuration est exclue si, face au fp32, ses phrases sont
significativement pires (test du signe, p < 0,05), si elle perd
significativement des phrases exactes, ou si elle coupe plus de sorties que le
fp32. Parmi celles qui restent, 129 est preferee : le cahier des charges demande
un modele quantifie et rapide, et elle quantifie le plus. Si les deux sont
exclues, aucune n'est servie sans nouvelle decision.

Ce module ne depend ni de torch ni de transformers : evaluation/quantification.py
decode, et lui demande le bilan et le choix.
"""

from evaluation.apparier import signe
from evaluation.relecture import par_phrase
from modele.quantification import GROUPES

CONFIGURATIONS = {
    "116": tuple(g for g in GROUPES if g not in ("tete", "enc_ffn_sortie")),
    "129": tuple(GROUPES),
}
PREFERENCE = ("129", "116")
AUCUNE = "aucune"
SEUIL = 0.05


def bilan(references, fp32, int8, completes_fp32, completes_int8):
    """Comparaison phrase par phrase d'une configuration int8 au fp32.

    Une sortie est coupee quand le modele atteint la longueur maximale sans
    terminer la sequence.
    """
    a, b = par_phrase(references, fp32), par_phrase(references, int8)
    pire, mieux = int((b["erreurs"] > a["erreurs"]).sum()), int((b["erreurs"] < a["erreurs"]).sum())
    perdues = int((a["exacte"] & ~b["exacte"]).sum())
    gagnees = int((~a["exacte"] & b["exacte"]).sum())
    return {"pire": pire, "mieux": mieux, "p_phrases": signe(mieux, pire),
            "perdues": perdues, "gagnees": gagnees, "p_exactes": signe(gagnees, perdues),
            "coupees": sum(not c for c in completes_int8),
            "coupees_fp32": sum(not c for c in completes_fp32)}


def raisons(r):
    """Les raisons d'exclure une configuration, vide si elle est admise."""
    sortie = []
    if r["pire"] > r["mieux"] and r["p_phrases"] < SEUIL:
        sortie.append("phrases significativement pires que le fp32")
    if r["perdues"] > r["gagnees"] and r["p_exactes"] < SEUIL:
        sortie.append("phrases exactes significativement perdues")
    if r["coupees"] > r["coupees_fp32"]:
        sortie.append(f"plus de sorties coupées que le fp32 : {r['coupees']} contre {r['coupees_fp32']}")
    return sortie


def choisir(bilans):
    """La configuration retenue, ou AUCUNE, et les raisons d'exclure chacune."""
    motifs = {nom: raisons(r) for nom, r in bilans.items()}
    admises = [nom for nom in PREFERENCE if nom in motifs and not motifs[nom]]
    return (admises[0] if admises else AUCUNE), motifs
