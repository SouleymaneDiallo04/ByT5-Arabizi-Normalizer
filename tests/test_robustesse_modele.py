"""Bruits et mesure de evaluation/robustesse_modele.py, sans modele."""

import random

import pandas as pd
import pytest

from evaluation.robustesse_modele import (
    BRUITS_NEUFS, BRUITS_NEUFS2, TOUS, VOISINES, VOISINES_QWERTY, VOYELLES,
    VOYELLES_PROCHES, ajouter, allonger, bruiter, capitale, changer_voyelle,
    chiffre, coller, convention, couper, doubler, emojier, fauter, mesurer, oublier, sans_emojis,
    sans_ponctuation, sans_voyelles, voisine, voisine_qwerty)


def t(graine="x"):
    return random.Random(graine)


def test_capitale_et_conventions():
    assert capitale("wach nta mzyan", t()) == "Wach nta mzyan"
    assert convention("ch", "sh")("chrit chi haja", t()) == "shrit shi haja"
    assert convention("kh", "5")("Khouya", t()) == "5ouya"


def test_les_chiffres_nombres_ne_sont_pas_touches():
    sept = chiffre("7", "h")
    assert sept("s7i7 had 7 ayam", t()) == "shih had 7 ayam"
    assert chiffre("9", "q")("9alb 9 dyal", t()) == "qalb 9 dyal"


def test_allonger_repete_la_derniere_voyelle_d_un_mot():
    b = allonger("bzaf", t())
    assert b == "bzaaaaf"


def test_fauter_echange_deux_caracteres_voisins():
    b = fauter("mzyan bzaf", t())
    assert b != "mzyan bzaf"
    assert sorted(b) == sorted("mzyan bzaf")


def test_sans_voyelles_et_coller():
    assert sans_voyelles("mzyan", t()) == "mzyn"
    assert coller("wach nta", t()) == "wachnta"
    # Un mot seul n'a rien a coller.
    assert coller("salam", t()) == "salam"


def test_emojier_ajoute_un_emoji_a_la_fin():
    b = emojier("safi", t())
    assert b.startswith("safi") and sans_emojis(b) == "safi"


def test_transformations_de_comparaison():
    assert sans_emojis("واخا 😂 ❤️") == "واخا"
    assert sans_ponctuation("واش نتا مزيان؟؟؟!") == "واش نتا مزيان"


def test_bruiter_est_reproductible_et_ne_garde_que_ce_qui_change():
    test = pd.DataFrame({"id": ["a", "b"], "transliteration": ["salam", "s7i7 chi haja"]})
    l1, l2 = bruiter(test), bruiter(test)
    assert l1.equals(l2)
    # « salam » n'a ni ch, ni kh, ni chiffre : ces bruits ne la touchent pas.
    bruits_a = set(l1[l1["id"] == "a"]["bruit"])
    assert "ch en sh" not in bruits_a and "7 en h" not in bruits_a
    assert "propre" in bruits_a and "majuscules" in bruits_a
    assert {"ch en sh", "7 en h"} <= set(l1[l1["id"] == "b"]["bruit"])
    assert len(TOUS) == len({nom for nom, _, _ in TOUS})


def test_mesurer():
    d = pd.DataFrame({"darija_norm": ["شريت", "واش"],
                      "propre": ["شريت", "واش"],
                      "bruitee": ["شريط", "واش"]})
    m = mesurer(d)
    assert m["cer_propre"] == 0
    assert m["cer_bruite"] == pytest.approx(1 / 7)
    assert (m["wer_propre"], m["wer_bruite"]) == (0, 0.5)
    assert (m["sa_propre"], m["sa_bruite"]) == (1, 0.5)
    assert (m["pire"], m["mieux"], m["perdues"], m["changees"]) == (1, 0, 1, 1)


def test_bruits_neufs_changent_une_seule_lettre():
    for graine in range(30):
        b = oublier("mzyan", t(graine))
        assert len(b) == 4 and [c for c in b if c in VOYELLES] == ["a"]
        assert len(doubler("mzyan", t(graine))) == 6
        v = voisine("mzyan", t(graine))
        (avant, apres), = [(x, y) for x, y in zip("mzyan", v) if x != y]
        assert apres in VOISINES[avant]


def test_bruits_neufs_epargnent_les_chiffres_et_les_mots_courts():
    for bruit in (oublier, doubler, voisine):
        assert bruit("chi 2024 wa", t()) == "chi 2024 wa"


def test_voisines_sont_celles_d_un_clavier_azerty():
    assert VOISINES["a"] == ["z"] and VOISINES["s"] == ["q", "d"]
    assert set(VOISINES) == set("abcdefghijklmnopqrstuvwxyz")


def test_bruiter_avec_les_bruits_neufs():
    test = pd.DataFrame({"id": ["a"], "transliteration": ["wach nta mzyan"]})
    assert set(bruiter(test, BRUITS_NEUFS)["bruit"]) == {
        "propre", "consonne oubliee", "lettre doublee", "lettre voisine"}


def test_bruits_neufs2():
    for graine in range(30):
        b = ajouter("mzyan", t(graine))
        assert len(b) == 6
        assert any(b[:j] + b[j + 1:] == "mzyan" and b[j] in VOISINES[b[j - 1]]
                   for j in range(1, 6))
        morceaux = couper("mzyan", t(graine)).split(" ")
        assert "".join(morceaux) == "mzyan" and min(map(len, morceaux)) >= 2
        v = changer_voyelle("mzyan", t(graine))
        assert v == "mzyen"
        q = voisine_qwerty("mzyan", t(graine))
        (avant, apres), = [(x, y) for x, y in zip("mzyan", q) if x != y]
        assert apres in VOISINES_QWERTY[avant] and apres not in VOISINES[avant]
    assert couper("daba", t()) == "da ba"
    assert couper("chi", t()) == "chi"


def test_aucune_paire_qwerty_n_est_une_paire_azerty():
    assert VOISINES_QWERTY["a"] == ["s"] and VOISINES_QWERTY["n"] == ["m"]
    assert all(x not in VOISINES[c] for c, v in VOISINES_QWERTY.items() for x in v)
    assert set(VOYELLES_PROCHES) == set("aeiou")


def test_les_bruits_neufs2_ne_sont_pas_appris():
    from donnees.bruiter_entrainement import JEUX as APPRIS

    appris = {f for jeu in APPRIS.values() for _, f in jeu}
    assert not appris & {f for _, f, _ in BRUITS_NEUFS2}
