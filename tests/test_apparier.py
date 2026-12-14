"""Calculs de evaluation/apparier.py, sur des donnees fabriquees."""

import pandas as pd
import pytest

from evaluation.apparier import a_du_latin, asymetries, comparer, intervalles, signe


def test_signe():
    assert signe(0, 0) == 1.0
    assert signe(3, 3) == 1.0
    # Cinq phrases sur cinq du meme cote : 2 / 2^5.
    assert signe(5, 0) == pytest.approx(0.0625)
    assert signe(0, 5) == pytest.approx(0.0625)
    # 63 contre 54 : le journal du 21 novembre donne 0,46.
    assert signe(63, 54) == pytest.approx(0.46, abs=0.005)


def test_a_du_latin():
    assert a_du_latin("درت une bonne préparation")
    assert not a_du_latin("درت واحد التحضير مزيان")
    # Les chiffres ne sont pas du latin.
    assert not a_du_latin("جابت 18/20")


def test_comparer():
    d = pd.DataFrame({
        "darija_norm": ["شريت", "واش", "كنقرا"],
        "avant": ["شريت", "واخ", "كنقرا"],
        "apres": ["شريت", "واش", "كنقرا l'informatique"],
    })
    c = comparer(d)
    assert c["exactes"] == (2, 2)
    assert c["sa"] == (pytest.approx(2 / 3), pytest.approx(2 / 3))
    assert (c["gagnees"], c["perdues"]) == (1, 1)
    assert (c["mieux"], c["pire"]) == (1, 1)
    assert c["latin"] == (0, 1)


def test_asymetries():
    # Une espace en trop, un ا manquant.
    c = asymetries(["فالدار", "باش"], ["ف الدار", "بش"])
    assert c[(" ", "en trop")] == 1
    assert c[("ا", "manquant")] == 1
    assert c[("ل", "en trop")] == 0


def jeu(n):
    """n phrases : une sur deux gagnee, les autres fausses des deux cotes."""
    return pd.DataFrame({
        "darija_norm": ["واش لاباس", "شريت الخبز"] * (n // 2),
        "avant": ["واخ لاباس", "شريت الخبر"] * (n // 2),
        "apres": ["واش لاباس", "شريت الخبر"] * (n // 2),
    })


def test_intervalles_retrouvent_les_ecarts_du_corpus():
    d = jeu(40)
    c, ic = comparer(d), intervalles(d, tirages=2000)
    for m in ("cer", "wer", "sa"):
        ecart, bas, haut = ic[m]
        assert ecart == pytest.approx(c[m][1] - c[m][0])
        assert bas < ecart < haut
    assert ic["cer"][2] < 0 and ic["wer"][2] < 0 and ic["sa"][1] > 0


def test_intervalles_reproductibles_et_symetriques():
    d = jeu(20)
    assert intervalles(d, tirages=500) == intervalles(d, tirages=500)
    inverse = d.rename(columns={"avant": "apres", "apres": "avant"})
    a, b = intervalles(d, tirages=500)["wer"], intervalles(inverse, tirages=500)["wer"]
    assert a == pytest.approx((-b[0], -b[2], -b[1]))


def test_modeles_identiques_ecart_nul():
    d = jeu(10).assign(apres=lambda x: x["avant"])
    assert set(intervalles(d, tirages=200).values()) == {(0.0, 0.0, 0.0)}
