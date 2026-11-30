"""Regles de donnees/harmoniser.py."""

import pandas as pd
import pytest

from donnees.harmoniser import (coller_fa, harmoniser, harmoniser_fichier,
                                retirer_question, virgule_arabe)


def test_coller_fa():
    assert coller_fa("أنا ف الدار وف الزنقة") == "أنا فالدار وفالزنقة"
    # Ni « في ال », ni un mot qui finit par ف, ni ف devant un mot sans article.
    for t in ("في الدار", "خفيف الدم", "ف سلا", "ف ال robot", "فالدار"):
        assert coller_fa(t) == t


def test_virgule_arabe():
    assert virgule_arabe("صافي, شكرا,لاباس") == "صافي، شكرا،لاباس"
    assert virgule_arabe("عام 2024, وعام 2025") == "عام 2024، وعام 2025"


def test_virgule_des_nombres_et_du_francais_gardee():
    for t in ("10,000 درهم", "4,5%", "شي jeu, كل واحد", "صافي, donc", "un jeu , صافي"):
        assert virgule_arabe(t) == t


def test_harmoniser_est_stable():
    t = harmoniser("ف الدار, وف الزنقة")
    assert t == "فالدار، وفالزنقة"
    assert harmoniser(t) == t


def test_fichier_cibles_seules_et_bilan():
    d = pd.DataFrame({"id": ["a", "b", "c"], "source": ["x", "x", "y"],
                      "transliteration": ["f ddar, safi", "fddar", "ok"],
                      "darija_norm": ["ف الدار, صافي", "فالدار", None]})
    h, bilan = harmoniser_fichier(d)
    assert h["darija_norm"].tolist()[:2] == ["فالدار، صافي", "فالدار"]
    assert pd.isna(h["darija_norm"][2])
    assert h["transliteration"].equals(d["transliteration"])
    assert d["darija_norm"][0] == "ف الدار, صافي"
    assert bilan.loc["x"].to_dict() == {
        "lignes": 2, "fal colle": 1, "f al isole": 1, "lignes fal": 1, "lignes virgule": 1}


def test_le_test_est_refuse():
    d = pd.DataFrame({"id": ["terjama_0001"], "source": ["x"], "darija_norm": ["ف الدار"]})
    with pytest.raises(ValueError, match="test"):
        harmoniser_fichier(d)


def test_retirer_question():
    assert retirer_question("wach kliti", "واش كليتي؟") == "واش كليتي"
    assert retirer_question("wach kliti", "واش كليتي ؟") == "واش كليتي"
    # L'entree pose la question, ou le signe n'est pas final : rien ne change.
    assert retirer_question("wach kliti?", "واش كليتي؟") == "واش كليتي؟"
    assert retirer_question("wach kliti؟", "واش كليتي؟") == "واش كليتي؟"
    assert retirer_question("labas hamdulah", "لاباس؟ حمد الله") == "لاباس؟ حمد الله"
