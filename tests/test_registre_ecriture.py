"""Calculs de evaluation/registre.py, sur des donnees fabriquees."""

import pandas as pd

from evaluation.registre import (PHONETIQUE, apprendre, contradictions, lettres,
                                 mesurer_sorties, part_phonetique, score)


def train():
    return pd.DataFrame(
        [("walakin mchit", "والاكين مشيت", PHONETIQUE),
         ("3la slamtek", "علا سلامتك", PHONETIQUE),
         ("safi", "صافي", PHONETIQUE),
         ("Walakin mchit!", "ولكن مشيت", "autre"),
         ("safi", "صافي", "autre"),
         ("3la rasi", "على راسي", "autre")],
        columns=["transliteration", "darija_norm", "source"])


def test_lettres_sans_ponctuation_ni_latin():
    assert lettres("واش، donc نتا 3؟") == "واش نتا"


def test_part_phonetique():
    f = part_phonetique(train()).set_index(["source", "couple"])
    assert f.loc[(PHONETIQUE, "علا/على")].tolist() == [1, 0]
    assert f.loc[("autre", "علا/على")].tolist() == [0, 1]
    assert f.loc[("autre", "والاكين/ولكن")].tolist() == [0, 1]


def test_contradictions():
    # « walakin » a une autre cible ailleurs, « safi » la meme, « 3la slamtek »
    # n'est nulle part ailleurs.
    assert contradictions(train()) == (3, 2, 1)


def test_detecteur_separe_les_deux_ecritures():
    poids = apprendre(["لمدينا والاكين"] * 10, ["المدينة ولكن"] * 10)
    assert score("لمدينا", poids) > 0 > score("المدينة", poids)
    assert score("xyz", poids) == 0.0


def test_mesurer_sorties():
    poids = apprendre(["لمدينا والاكين لخدما"] * 10, ["المدينة ولكن الخدمة"] * 10)
    d = pd.DataFrame({
        "darija_norm": ["المدينة ولكن الخدمة"] * 2 + ["المدينة"],
        "prediction": ["لمدينا والاكين لخدما", "المدينة ولكن الخدمة", "لمدينا"]})
    m = mesurer_sorties(d, poids, 0.0)
    # La troisieme phrase est trop courte pour etre jugee.
    assert (m["phrases"], m["references"], m["sorties"], m["sorties seules"]) == (2, 0, 1, 1)
    assert 0 < m["erreurs"] < m["toutes les erreurs"]
