"""Le verdict sur la graine suit la regle ecrite dans le journal, sans jugement."""

import pandas as pd
import pytest

from evaluation import verdict_graine
from evaluation.verdict_graine import (CONFIRME, NON_CONCLUANT, NON_REPRODUIT, NON_RETENU,
                                       issue, verdict)


def juger(sa=(0.02, 0.005, 0.035), cer=(-0.001, -0.003, 0.001), wer=(-0.01, -0.02, 0.001),
          latin=0, retires=2, ajoutes=1, p=1.0, sa_sans=0.01):
    """L'issue d'une comparaison ; par defaut, toutes les conditions sont remplies."""
    return issue({"latin": (9, latin)}, {"sa": sa, "cer": cer, "wer": wer},
                 {"retires": retires, "ajoutes": ajoutes, "p": p}, {"sa": (sa_sans, 0, 0)})


def test_toutes_les_conditions_remplies():
    assert juger() == (CONFIRME, [])


@pytest.mark.parametrize("sa", [(0.02, -0.001, 0.04), (0.02, 0.0, 0.04)])
def test_un_intervalle_de_sa_qui_touche_zero_ne_conclut_pas(sa):
    assert juger(sa=sa) == (NON_CONCLUANT, [])


@pytest.mark.parametrize("ecart", [0.0, -0.01])
def test_une_sa_egale_ou_en_baisse_n_est_pas_reproduite(ecart):
    assert juger(sa=(ecart, -0.03, 0.01)) == (NON_REPRODUIT, [])


@pytest.mark.parametrize("mesure, nom", [("cer", "CER"), ("wer", "WER")])
def test_une_metrique_significativement_pire_empeche_de_retenir(mesure, nom):
    nature, raisons = juger(**{mesure: (0.01, 0.001, 0.02)})
    assert nature == NON_RETENU
    assert raisons == [f"{nom} significativement pire"]


def test_un_intervalle_de_cer_qui_commence_a_zero_n_est_pas_entierement_pire():
    assert juger(cer=(0.01, 0.0, 0.02))[0] == CONFIRME


@pytest.mark.parametrize("latin, nature", [(2, CONFIRME), (3, NON_RETENU)])
def test_au_plus_deux_sorties_en_latin(latin, nature):
    assert juger(latin=latin)[0] == nature


def test_le_latin_compte_est_celui_du_modele_juge():
    assert juger(latin=0) == (CONFIRME, [])  # son temoin en a 9


def test_une_perte_significative_de_questions_empeche_de_retenir():
    nature, raisons = juger(retires=10, ajoutes=1, p=0.012)
    assert nature == NON_RETENU
    assert raisons == ["perte significative de ؟"]


def test_un_gain_de_sa_qui_disparait_sans_les_questions_n_est_pas_retenu():
    nature, raisons = juger(sa_sans=0.0)
    assert nature == NON_RETENU
    assert raisons == ["pas de gain de SA sans les ؟"]


def test_le_garde_fou_passe_avant_les_autres_issues_et_garde_leur_nom():
    nature, raisons = juger(sa=(0.02, -0.001, 0.04), retires=10, ajoutes=1, p=0.012)
    assert nature == NON_RETENU
    assert raisons == ["perte significative de ؟", f"issue du tableau : {NON_CONCLUANT}"]


@pytest.mark.parametrize("nature", [CONFIRME, NON_CONCLUANT, NON_REPRODUIT, NON_RETENU])
def test_deux_comparaisons_d_accord_donnent_leur_issue(nature):
    assert verdict(nature, nature) == nature


def test_deux_comparaisons_en_desaccord_ne_concluent_pas():
    assert verdict(CONFIRME, NON_CONCLUANT) == NON_CONCLUANT
    assert verdict(NON_RETENU, CONFIRME) == NON_CONCLUANT


def test_une_sa_en_baisse_avec_et_sans_les_questions_reste_non_reproduite():
    assert juger(sa=(-0.01, -0.03, 0.01), sa_sans=-0.01) == (NON_REPRODUIT, [])


def test_l_analyse_compare_l_evaluation_seule_et_le_modele_juge_vient_en_premier(monkeypatch):
    # Un faux decoupage : la phrase du reglage est la seule ou le temoin gagne.
    d = pd.DataFrame({"darija_norm": ["نعم"] + ["كيف"] * 20, "question": False,
                      "avant": ["نعم"] + ["كي"] * 20, "apres": ["لا"] + ["كيف"] * 20})
    monkeypatch.setattr(verdict_graine, "preparer", lambda apres, avant: d)
    monkeypatch.setattr(verdict_graine, "prelever", lambda x: (x.iloc[:1], x.iloc[1:]))
    assert verdict_graine.analyser(None, None) == (CONFIRME, [])
