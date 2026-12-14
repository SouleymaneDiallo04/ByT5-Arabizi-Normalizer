"""Applique les regles de questions et de bruit5, telles que le journal les a fixees.

Les regles sont dans docs/project/decisions.md (1er et 2 decembre 2026, et
30 novembre pour le second entrainement bruite). Ce script, ecrit avant de lire
les resultats, calcule l'issue sans laisser de place au jugement. Seule
l'evaluation decide, et aucune phrase n'est affichee.

questions, contre le modele sans DODa-10K :
  1. « ? » tapes : les ؟ retablis depassent significativement les ؟ retires
     (p < 0,05), et au plus 12 ؟ sont perdus sur les entrees avec un « ? » ;
  2. texte propre, sans les ؟ et avec les regles de sortie : ni les phrases ni
     les phrases exactes ne se degradent significativement, et aucun intervalle
     de CER, WER ou SA n'est entierement du mauvais cote ;
  3. au plus 2 sorties contiennent du latin ;
  4. questions probables : pas de perte significative de ؟.

bruit5, contre questions :
  1. texte propre, avec les regles de sortie : ni les phrases ni les phrases
     exactes ne se degradent significativement, au plus 2 sorties en latin ;
  2. au moins 4 des 5 fautes apprises progressent (p < 0,05) ;
  3. au moins 2 des 4 fautes neuves progressent, aucune ne se degrade ;
  plus deux garde-fous : pas de perte significative de ؟ sur les questions
  probables, ni sur les « ? » tapes.
  Avec 1 et 2 seulement, bruit5 reste candidat pour les fautes apprises. Si
  questions n'est pas retenu pour sa seule condition 1, bruit5 doit remplir sa
  regle contre questions et contre le modele sans DODa-10K ; pour toute autre
  raison, il n'est pas retenu.

Chaque comparaison se fait au pas 7 500 (decide) et, si un checkpoint garde
n'est pas le dernier, entre modeles gardes (controle). Deux issues differentes
donnent « non concluant ». Un modele dont le checkpoint garde est le dernier
reprend le meme fichier dans les deux comparaisons.

Usage, depuis la racine du depot. Chaque comparaison prend, dans l'ordre, les
predictions du modele juge, celles du temoin, puis les sorties de robustesse
du modele juge et du temoin ; plusieurs fichiers de robustesse se separent par
des virgules (jeux base, neufs et neufs2) :

    python -m evaluation.verdict_entrainements questions \\
        --decide byt5_questions.csv byt5_sans_doda10k.csv \\
                 rob_questions_base.csv rob_sans_doda10k.csv

    python -m evaluation.verdict_entrainements bruit5 --questions retenu \\
        --decide byt5_bruit5.csv byt5_questions.csv \\
                 rob_bruit5_base.csv,rob_bruit5_neufs.csv,rob_bruit5_neufs2.csv \\
                 rob_questions_base.csv,rob_questions_neufs.csv,rob_questions_neufs2.csv

--questions vaut retenu, condition1 (non retenu pour sa seule condition 1, et
alors --decide-doda est demande) ou autre.
"""

import argparse

import pandas as pd

from donnees.decouper_test import prelever
from evaluation.apparier import comparer, intervalles
from evaluation.questions import preparer, retirer, suivre
from evaluation.questions_tapees import compter, reunir
from evaluation.robustesse_modele import lire, mesurer

RETENU, REMPLACE, CANDIDAT = "retenu", "remplace le temoin", "candidat pour les fautes apprises"
NON_RETENU, NON_CONCLUANT = "non retenu", "non concluant"
APPRIS = ("faute de frappe", "voyelles omises", "mots colles", "consonne oubliee", "lettre voisine")
GENERALISATION = ("lettre ajoutee", "mot coupe", "voyelle changee", "voisine qwerty")
SEUIL, LATIN_MAX, PERDUS_MAX = 0.05, 2, 12
CONDITION_1 = "« ? » tapés"


def progres(r):
    """Vrai si un bilan apparie montre significativement plus de phrases meilleures."""
    return r["mieux"] > r["pire"] and r["p"] < SEUIL


def recul(gagnees, perdues, p):
    """Vrai si les pertes depassent significativement les gains."""
    return perdues > gagnees and p < SEUIL


def raisons_propre(c):
    """Phrases et phrases exactes : les degradations significatives."""
    r = []
    if recul(c["mieux"], c["pire"], c["p_phrases"]):
        r.append("phrases significativement pires")
    if recul(c["gagnees"], c["perdues"], c["p_exactes"]):
        r.append("phrases exactes significativement perdues")
    return r


def issue_questions(tapees, propre, ic_sans, suivi):
    """Issue de questions contre son temoin, et ses raisons s'il n'est pas retenu.

    Args:
        tapees: bilan de evaluation.questions_tapees.compter.
        propre: bilan de evaluation.apparier.comparer, sans les ؟.
        ic_sans: ecarts et intervalles de CER, WER et SA, sans les ؟.
        suivi: ؟ retires et ajoutes sur les questions probables.
    """
    r = []
    if not (tapees["ajoutes"] > tapees["retires"] and tapees["p"] < SEUIL):
        r.append(f"{CONDITION_1} : pas de gain significatif")
    if tapees["perdus_apres"] > PERDUS_MAX:
        r.append(f"{CONDITION_1} : {tapees['perdus_apres']} perdus, plus de {PERDUS_MAX}")
    r += raisons_propre(propre)
    r += [f"{m.upper()} significativement pire" for m in ("cer", "wer") if ic_sans[m][1] > 0]
    if ic_sans["sa"][2] < 0:
        r.append("SA significativement pire")
    if propre["latin"][1] > LATIN_MAX:
        r.append(f"{propre['latin'][1]} sorties en latin")
    if recul(suivi["ajoutes"], suivi["retires"], suivi["p"]):
        r.append("questions probables : perte significative de ؟")
    return (NON_RETENU, r) if r else (RETENU, [])


def issue_bruit5(propre, bruits, tapees, suivi):
    """Issue de bruit5 contre un temoin, et ses raisons.

    Args:
        propre: bilan de evaluation.apparier.comparer, avec les ؟.
        bruits: bilan apparie de chaque bruit, par nom.
        tapees: bilan de evaluation.questions_tapees.compter.
        suivi: ؟ retires et ajoutes sur les questions probables.

    Raises:
        KeyError: un bruit de la regle manque.
    """
    bloquant = [f"texte propre : {x}" for x in raisons_propre(propre)]
    if propre["latin"][1] > LATIN_MAX:
        bloquant.append(f"texte propre : {propre['latin'][1]} sorties en latin")
    appris = sum(progres(bruits[n]) for n in APPRIS)
    if appris < 4:
        bloquant.append(f"fautes apprises : {appris} sur {len(APPRIS)} en progrès")
    if recul(tapees["ajoutes"], tapees["retires"], tapees["p"]):
        bloquant.append(f"{CONDITION_1} : perte significative")
    if recul(suivi["ajoutes"], suivi["retires"], suivi["p"]):
        bloquant.append("questions probables : perte significative de ؟")
    if bloquant:
        return NON_RETENU, bloquant

    neuves = sum(progres(bruits[n]) for n in GENERALISATION)
    general = [] if neuves >= 2 else [f"fautes neuves : {neuves} sur {len(GENERALISATION)} en progrès"]
    general += [f"fautes neuves : {n} significativement dégradée" for n in GENERALISATION
                if recul(bruits[n]["mieux"], bruits[n]["pire"], bruits[n]["p"])]
    return (CANDIDAT, general) if general else (REMPLACE, [])


def verdict(decide, controle):
    """Issue finale : celle des deux comparaisons, ou non concluant si elles different."""
    return decide if controle in (None, decide) else NON_CONCLUANT


def verdict_bruit5(questions, contre_questions, contre_doda):
    """Issue de bruit5 selon celle de questions.

    Args:
        questions: issue de questions et ses raisons.
        contre_questions: issue de bruit5 contre questions.
        contre_doda: issue de bruit5 contre le modele sans DODa-10K, ou None.
    """
    nature, raisons = questions
    if nature == RETENU:
        return contre_questions, []
    if nature == NON_RETENU and raisons and all(r.startswith(CONDITION_1) for r in raisons):
        if contre_doda is None:
            return NON_RETENU, ["comparaison au modèle sans DODa-10K manquante"]
        ordre = [NON_RETENU, NON_CONCLUANT, CANDIDAT, REMPLACE]
        return min(contre_questions, contre_doda, key=ordre.index), []
    return NON_RETENU, ["questions non retenu pour une autre raison que les « ? » tapés : "
                        "bruit5 est à refaire sans la correction"]


def lire_plusieurs(chemins):
    """Sorties de robustesse de plusieurs jeux, la phrase propre une seule fois."""
    d = pd.concat([lire(c) for c in chemins.split(",")], ignore_index=True)
    return d.drop_duplicates(["id", "bruit"])


def apparier_bruits(apres, avant, partie="evaluation"):
    """Bilan apparie de chaque bruit, modele juge contre temoin, memes entrees.

    Raises:
        SystemExit: les deux fichiers ne portent pas les memes entrees.
    """
    cles = ["id", "bruit"]
    d = avant.merge(apres[cles + ["entree", "sortie", "refusee"]], on=cles,
                    suffixes=("_avant", "_apres"))
    if len(d) != len(avant) or len(d) != len(apres) or \
            (d["entree_avant"] != d["entree_apres"]).any():
        raise SystemExit("les deux fichiers ne portent pas les memes entrees")
    d = d[(d["partie"] == partie) & ~d["refusee_avant"] & ~d["refusee_apres"]]
    return {nom: mesurer(x.assign(propre=x["sortie_avant"], bruitee=x["sortie_apres"]))
            for nom, x in d.groupby("bruit")}


def mesurer_paire(pred_apres, pred_avant, rob_apres, rob_avant):
    """Toutes les mesures d'une comparaison, sur l'evaluation."""
    _, x = prelever(preparer(pd.read_csv(pred_apres), pd.read_csv(pred_avant)))
    y = x.assign(**{c: x[c].map(retirer) for c in ("darija_norm", "avant", "apres")})
    ra, rv = lire_plusieurs(rob_apres), lire_plusieurs(rob_avant)
    t = reunir(ra, rv)
    return {"avec": comparer(x), "ic_avec": intervalles(x),
            "sans": comparer(y), "ic_sans": intervalles(y), "suivi": suivre(x),
            "tapees": compter(t[t["partie"] == "evaluation"]),
            "bruits": apparier_bruits(ra, rv)}


def afficher(m, bruits):
    """Affiche les mesures d'une comparaison."""
    for nom, c, ic in (("avec les ؟", m["avec"], m["ic_avec"]), ("sans les ؟", m["sans"], m["ic_sans"])):
        print(f"-- texte propre, {nom}, {c['phrases']} phrases, regles de sortie sur les deux")
        for k, f, n in (("cer", 1, 4), ("wer", 100, 1), ("sa", 100, 1)):
            e, bas, haut = (f * v for v in ic[k])
            print(f"   {k.upper():3} {f * c[k][0]:.{n}f} -> {f * c[k][1]:.{n}f} : "
                  f"{e:+.{n}f} [{bas:+.{n}f} ; {haut:+.{n}f}]")
        print(f"   meilleures / pires {c['mieux']} / {c['pire']}, p = {c['p_phrases']:.3f} ; "
              f"exactes gagnees / perdues {c['gagnees']} / {c['perdues']}, p = {c['p_exactes']:.3f} ; "
              f"latin {c['latin'][0]} -> {c['latin'][1]}")
    s, t = m["suivi"], m["tapees"]
    print(f"-- questions probables : {s['retires']} ؟ retires, {s['ajoutes']} ajoutes, p = {s['p']:.3f}")
    print(f"-- « ? » tapes, {t['entrees']} entrees : perdus {t['perdus_avant']} -> {t['perdus_apres']} ; "
          f"{t['retires']} retires, {t['ajoutes']} retablis, p = {t['p']:.4f}")
    for nom in bruits:
        r = m["bruits"][nom]
        print(f"   {nom:17} {r['phrases']:4} phrases, CER {r['cer_propre']:.4f} -> {r['cer_bruite']:.4f}, "
              f"WER {100 * r['wer_propre']:.1f} -> {100 * r['wer_bruite']:.1f}, "
              f"SA {100 * r['sa_propre']:.1f} -> {100 * r['sa_bruite']:.1f} ; "
              f"meilleures / pires {r['mieux']} / {r['pire']}, p = {r['p']:.4f}")


def juger(modele, fichiers):
    """Mesure, affiche et rend l'issue d'une comparaison."""
    m = mesurer_paire(*fichiers)
    if modele == "questions":
        afficher(m, ())
        nature, raisons = issue_questions(m["tapees"], m["sans"], m["ic_sans"], m["suivi"])
    else:
        manque = [n for n in APPRIS + GENERALISATION if n not in m["bruits"]]
        if manque:
            raise SystemExit(f"fautes absentes des fichiers de robustesse : {', '.join(manque)} ; "
                             "donner les jeux base, neufs et neufs2 des deux modeles")
        afficher(m, APPRIS + GENERALISATION)
        nature, raisons = issue_bruit5(m["avec"], m["bruits"], m["tapees"], m["suivi"])
    print(f"-- issue : {nature}" + "".join(f" ; {r}" for r in raisons))
    return nature, raisons


def main():
    """Analyse les comparaisons prevues, puis affiche le verdict."""
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("modele", choices=["questions", "bruit5"])
    noms = ("PRED_JUGE", "PRED_TEMOIN", "ROB_JUGE", "ROB_TEMOIN")
    p.add_argument("--decide", nargs=4, required=True, metavar=noms, help="pas 7 500")
    p.add_argument("--controle", nargs=4, metavar=noms, help="modeles gardes")
    p.add_argument("--questions", choices=["retenu", "condition1", "autre"],
                   help="bruit5 : issue de questions")
    p.add_argument("--decide-doda", nargs=4, metavar=noms, help="bruit5 contre sans DODa-10K")
    p.add_argument("--controle-doda", nargs=4, metavar=noms)
    a = p.parse_args()
    if a.modele == "bruit5" and not a.questions:
        p.error("bruit5 demande --questions")

    def deux(decide, controle, nom):
        """Comparaison qui decide, puis de controle s'il y en a une ; rend l'issue."""
        print(f"\n== {nom}, comparaison qui decide (pas 7 500)")
        d = juger(a.modele, decide)
        c = None
        if controle:
            print(f"\n== {nom}, comparaison de controle (modeles gardes)")
            c = juger(a.modele, controle)
        return verdict(d[0], c and c[0]), d[1]

    nature, raisons = deux(a.decide, a.controle, "contre son temoin")
    if a.modele == "bruit5":
        issue_q = {"retenu": (RETENU, []), "condition1": (NON_RETENU, [CONDITION_1]),
                   "autre": (NON_RETENU, ["autre"])}[a.questions]
        doda = deux(a.decide_doda, a.controle_doda, "contre le modele sans DODa-10K")[0] \
            if a.decide_doda else None
        nature, raisons = verdict_bruit5(issue_q, nature, doda)
    print(f"\n== verdict : {nature}" + "".join(f" ; {r}" for r in raisons))


if __name__ == "__main__":
    main()
