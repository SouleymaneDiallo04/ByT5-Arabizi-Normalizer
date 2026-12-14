"""Un score ne doit pas monter parce qu'un modele retire des ؟ justes."""

import pandas as pd
import pytest

from evaluation.questions import garde_fou, question_probable, retirer, suivre


@pytest.mark.parametrize("anglais, attendu", [
    ("what's wrong with you, boy?", True),
    ("how is the weather there", True),
    ("have you eaten anything", True),
    ("Where are you", True),
    ("what's your name", True),
    ("I bought three cars", False),
    ("the weather is nice", False),
    ("", False),
])
def test_question_probable(anglais, attendu):
    assert question_probable(anglais) is attendu


def test_retirer_ne_laisse_ni_question_ni_espace_en_trop():
    assert retirer("فين غادي دابا؟") == "فين غادي دابا"
    assert retirer("واش بصح ؟ إيه") == "واش بصح إيه"


def cadre():
    return pd.DataFrame({
        "darija_norm": ["فين", "فين", "دار", "واش"],
        "avant": ["فين؟", "فين؟", "دار", "واش"],
        "apres": ["فين", "فين؟", "دار؟", "واش؟"],
        "question": [True, True, False, True],
    })


def test_suivre_compte_les_questions_a_part():
    s = suivre(cadre())
    assert (s["retires"], s["ajoutes"]) == (1, 1)      # parmi les questions probables
    assert s["p"] == 1.0
    assert (s["avant"], s["apres"], s["questions"]) == (2, 2, 3)


def test_le_garde_fou_refuse_des_questions_perdues():
    d = pd.DataFrame({"darija_norm": ["فين"] * 12, "avant": ["فين؟"] * 12,
                      "apres": ["فين"] * 12, "question": [True] * 12})
    sans = {"sa": (0.0, 0.0, 0.0)}
    assert garde_fou(suivre(d), sans) == (False, False)


def test_le_garde_fou_demande_un_gain_sans_les_questions():
    d = cadre()
    assert garde_fou(suivre(d), {"sa": (0.01, -0.01, 0.02)}) == (True, True)
    assert garde_fou(suivre(d), {"sa": (0.0, -0.01, 0.01)}) == (True, False)


def test_la_perte_se_juge_dans_le_bon_sens():
    # Des ؟ ajoutes en grand nombre ne sont pas une perte de questions.
    d = pd.DataFrame({"darija_norm": ["فين"] * 12, "avant": ["فين"] * 12,
                      "apres": ["فين؟"] * 12, "question": [True] * 12})
    s = suivre(d)
    assert s["p"] < 0.05
    assert garde_fou(s, {"sa": (0.01, 0.0, 0.02)}) == (True, True)
