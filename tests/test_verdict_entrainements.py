"""Les verdicts de questions et de bruit5 suivent les regles ecrites dans le journal."""

import pandas as pd
import pytest

from evaluation.verdict_entrainements import (APPRIS, CANDIDAT, GENERALISATION, NON_CONCLUANT,
                                              NON_RETENU, REMPLACE, RETENU, apparier_bruits,
                                              issue_bruit5, issue_questions, verdict,
                                              verdict_bruit5)


def m(mieux=0, pire=0, p=1.0):
    """Bilan apparie d'un bruit : phrases meilleures et pires, test du signe."""
    return {"mieux": mieux, "pire": pire, "p": p}


def propre(mieux=60, pire=50, p_phrases=0.4, gagnees=10, perdues=8, p_exactes=0.8, latin=0):
    return {"mieux": mieux, "pire": pire, "p_phrases": p_phrases, "gagnees": gagnees,
            "perdues": perdues, "p_exactes": p_exactes, "latin": (0, latin)}


IC = {"cer": (-0.001, -0.004, 0.002), "wer": (-0.002, -0.01, 0.006), "sa": (0.003, -0.01, 0.02)}
TAPEES_OK = {"retires": 2, "ajoutes": 15, "p": 0.002, "perdus_apres": 10}
SUIVI_OK = {"retires": 2, "ajoutes": 3, "p": 1.0}


def juger_q(tapees=TAPEES_OK, c=None, ic=IC, suivi=SUIVI_OK):
    return issue_questions(tapees, c or propre(), ic, suivi)


# --- questions

def test_questions_retenu_si_tout_est_rempli():
    assert juger_q() == (RETENU, [])


@pytest.mark.parametrize("tapees, raison", [
    ({"retires": 2, "ajoutes": 6, "p": 0.29, "perdus_apres": 10}, "« ? » tapés : pas de gain significatif"),
    ({"retires": 8, "ajoutes": 2, "p": 0.11, "perdus_apres": 10}, "« ? » tapés : pas de gain significatif"),
    ({"retires": 2, "ajoutes": 15, "p": 0.002, "perdus_apres": 13}, "« ? » tapés : 13 perdus, plus de 12"),
])
def test_questions_condition_1(tapees, raison):
    assert juger_q(tapees=tapees) == (NON_RETENU, [raison])


def test_questions_douze_perdus_suffisent():
    assert juger_q(tapees={**TAPEES_OK, "perdus_apres": 12})[0] == RETENU


@pytest.mark.parametrize("c, raison", [
    (propre(mieux=40, pire=70, p_phrases=0.005), "phrases significativement pires"),
    (propre(gagnees=3, perdues=15, p_exactes=0.008), "phrases exactes significativement perdues"),
    (propre(mieux=40, pire=55, p_phrases=0.15), None),
])
def test_questions_condition_2_sur_les_phrases(c, raison):
    assert juger_q(c=c) == ((NON_RETENU, [raison]) if raison else (RETENU, []))


@pytest.mark.parametrize("cle, valeur, raison", [
    ("cer", (0.004, 0.001, 0.008), "CER significativement pire"),
    ("wer", (0.01, 0.002, 0.02), "WER significativement pire"),
    ("sa", (-0.02, -0.03, -0.001), "SA significativement pire"),
    ("sa", (-0.02, -0.03, 0.0), None),
])
def test_questions_condition_2_sur_les_intervalles(cle, valeur, raison):
    attendu = (NON_RETENU, [raison]) if raison else (RETENU, [])
    assert juger_q(ic={**IC, cle: valeur}) == attendu


@pytest.mark.parametrize("latin, nature", [(2, RETENU), (3, NON_RETENU)])
def test_questions_condition_3(latin, nature):
    assert juger_q(c=propre(latin=latin))[0] == nature


def test_questions_condition_4():
    assert juger_q(suivi={"retires": 10, "ajoutes": 1, "p": 0.012}) == (
        NON_RETENU, ["questions probables : perte significative de ؟"])


def test_questions_plusieurs_raisons_sont_toutes_donnees():
    nature, raisons = juger_q(tapees={**TAPEES_OK, "perdus_apres": 20},
                              c=propre(latin=5))
    assert nature == NON_RETENU and len(raisons) == 2


# --- bruit5

APPRIS_OK = {n: m(120, 60, 0.001) for n in APPRIS}
GEN_OK = {n: m(80, 50, 0.01) for n in GENERALISATION[:2]} | {n: m(60, 55, 0.7) for n in GENERALISATION[2:]}


def juger_b(c=None, appris=APPRIS_OK, gen=GEN_OK, tapees=None, suivi=SUIVI_OK):
    tapees = tapees or {"retires": 3, "ajoutes": 2, "p": 1.0}
    return issue_bruit5(c or propre(), {**appris, **gen}, tapees, suivi)


def test_bruit5_remplace_le_temoin_si_tout_est_rempli():
    assert juger_b() == (REMPLACE, [])


def test_bruit5_texte_propre():
    assert juger_b(c=propre(mieux=40, pire=70, p_phrases=0.005)) == (
        NON_RETENU, ["texte propre : phrases significativement pires"])
    assert juger_b(c=propre(latin=3))[0] == NON_RETENU


def test_bruit5_quatre_fautes_apprises_sur_cinq_suffisent():
    appris = {**APPRIS_OK, APPRIS[0]: m(70, 65, 0.7)}
    assert juger_b(appris=appris)[0] == REMPLACE
    appris[APPRIS[1]] = m(70, 65, 0.7)
    assert juger_b(appris=appris) == (NON_RETENU, ["fautes apprises : 3 sur 5 en progrès"])


def test_bruit5_sans_generalisation_reste_candidat():
    gen = {n: m(60, 55, 0.7) for n in GENERALISATION}
    gen[GENERALISATION[0]] = m(80, 50, 0.01)
    assert juger_b(gen=gen) == (CANDIDAT, ["fautes neuves : 1 sur 4 en progrès"])


def test_bruit5_une_faute_neuve_degradee_empeche_de_remplacer():
    gen = {**GEN_OK, GENERALISATION[3]: m(40, 80, 0.001)}
    nature, raisons = juger_b(gen=gen)
    assert nature == CANDIDAT
    assert raisons == [f"fautes neuves : {GENERALISATION[3]} significativement dégradée"]


@pytest.mark.parametrize("tapees, suivi, raison", [
    ({"retires": 12, "ajoutes": 2, "p": 0.013}, SUIVI_OK, "« ? » tapés : perte significative"),
    (None, {"retires": 10, "ajoutes": 1, "p": 0.012}, "questions probables : perte significative de ؟"),
])
def test_bruit5_les_garde_fous_sur_les_questions(tapees, suivi, raison):
    assert juger_b(tapees=tapees, suivi=suivi) == (NON_RETENU, [raison])


def test_bruit5_un_bruit_absent_est_une_erreur():
    appris = dict(APPRIS_OK)
    del appris[APPRIS[0]]
    with pytest.raises(KeyError):
        juger_b(appris=appris)


# --- combinaisons

@pytest.mark.parametrize("nature", [RETENU, NON_RETENU, REMPLACE, CANDIDAT])
def test_deux_comparaisons_d_accord(nature):
    assert verdict(nature, nature) == nature


def test_deux_comparaisons_en_desaccord():
    assert verdict(RETENU, NON_RETENU) == NON_CONCLUANT
    assert verdict(RETENU, None) == RETENU     # pas de controle : la decision seule


@pytest.mark.parametrize("questions, contre_q, contre_d, attendu", [
    ((RETENU, []), REMPLACE, None, REMPLACE),
    ((RETENU, []), CANDIDAT, None, CANDIDAT),
    ((NON_RETENU, ["« ? » tapés : pas de gain significatif"]), REMPLACE, REMPLACE, REMPLACE),
    ((NON_RETENU, ["« ? » tapés : 13 perdus, plus de 12"]), REMPLACE, CANDIDAT, CANDIDAT),
    ((NON_RETENU, ["« ? » tapés : pas de gain significatif"]), REMPLACE, NON_RETENU, NON_RETENU),
    ((NON_RETENU, ["« ? » tapés : pas de gain significatif"]), REMPLACE, None, NON_RETENU),
    ((NON_RETENU, ["WER significativement pire"]), REMPLACE, REMPLACE, NON_RETENU),
    ((NON_CONCLUANT, []), REMPLACE, REMPLACE, NON_RETENU),
])
def test_bruit5_depend_de_l_issue_de_questions(questions, contre_q, contre_d, attendu):
    assert verdict_bruit5(questions, contre_q, contre_d)[0] == attendu


# --- comparaison des passes bruitees

def passe(sorties, bruit="mots colles", entrees=("a b", "c d")):
    return pd.DataFrame({"id": ["x", "y"], "bruit": bruit, "entree": list(entrees),
                         "refusee": False, "partie": "evaluation",
                         "darija_norm": ["ب", "د"], "sortie": sorties})


def test_les_bruits_sont_apparies_phrase_par_phrase():
    apres = pd.concat([passe(["ب", "د"]), passe(["ب", "د"], bruit="propre")])
    avant = pd.concat([passe(["ت", "د"]), passe(["ب", "د"], bruit="propre")])
    r = apparier_bruits(apres, avant)
    assert r["mots colles"]["mieux"] == 1 and r["mots colles"]["pire"] == 0
    assert r["propre"]["mieux"] == 0


def test_des_entrees_differentes_sont_refusees():
    with pytest.raises(SystemExit, match="memes entrees"):
        apparier_bruits(passe(["ب", "د"]), passe(["ب", "د"], entrees=("a b", "autre")))
