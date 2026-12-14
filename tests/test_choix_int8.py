"""Le choix des couches int8 suit la regle du journal (7 decembre)."""

import pytest

from evaluation.choix_int8 import AUCUNE, CONFIGURATIONS, bilan, choisir


def b(pire=10, mieux=10, p=1.0, perdues=3, gagnees=3, p_exactes=1.0, coupees=0, coupees_fp32=0):
    return {"pire": pire, "mieux": mieux, "p_phrases": p, "perdues": perdues,
            "gagnees": gagnees, "p_exactes": p_exactes, "coupees": coupees,
            "coupees_fp32": coupees_fp32}


def test_les_deux_configurations_comparees():
    assert set(CONFIGURATIONS) == {"116", "129"}
    assert len(CONFIGURATIONS["129"]) == len(CONFIGURATIONS["116"]) + 2


def test_129_est_prefere_si_aucune_n_est_exclue():
    assert choisir({"116": b(), "129": b()}) == ("129", {"116": [], "129": []})


@pytest.mark.parametrize("defaut, raison", [
    (dict(pire=30, mieux=12, p=0.01), "phrases significativement pires que le fp32"),
    (dict(perdues=12, gagnees=2, p_exactes=0.04), "phrases exactes significativement perdues"),
    (dict(coupees=2, coupees_fp32=1), "plus de sorties coupées que le fp32 : 2 contre 1"),
])
def test_une_configuration_exclue_laisse_l_autre(defaut, raison):
    choix, raisons = choisir({"116": b(), "129": b(**defaut)})
    assert choix == "116" and raisons["129"] == [raison]


def test_autant_de_sorties_coupees_que_le_fp32_est_admis():
    assert choisir({"116": b(), "129": b(coupees=1, coupees_fp32=1)})[0] == "129"


def test_aucune_configuration_si_les_deux_sont_exclues():
    choix, raisons = choisir({"116": b(pire=30, mieux=10, p=0.001), "129": b(coupees=3)})
    assert choix == AUCUNE and all(raisons.values())


def test_un_bilan_apparie_contre_le_fp32():
    r = bilan(["سلام", "واش", "فين"], ["سلام", "واش", "فن"], ["سلم", "واش", "فين"],
              [True, True, True], [True, False, True])
    assert (r["pire"], r["mieux"], r["perdues"], r["gagnees"]) == (1, 1, 1, 1)
    assert (r["coupees"], r["coupees_fp32"]) == (1, 0)
    assert r["p_phrases"] == 1.0
