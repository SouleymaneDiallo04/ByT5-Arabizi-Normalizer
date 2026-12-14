"""Regles de evaluation/conventions.py."""

import pandas as pd
import pytest

from evaluation.conventions import (appliquer, clitiques, finales, hamzas, noter,
                                    ponctuation, present, relatif)


def test_clitiques_ramenes_a_la_forme_collee():
    assert {clitiques(t) for t in ("فالدار", "ف الدار", "في الدار")} == {"فالدار"}
    # Un clitique en fin de phrase n'a pas de mot a rejoindre.
    assert clitiques("مشا ف") == "مشا ف"


def test_present_epargne_les_mots_qui_lui_ressemblent():
    assert present("كايدير وكاتقول") == "كيدير وكتقول"
    for mot in ("كانت", "كانو", "كاين", "كاينة", "كاينين"):
        assert present(mot) == mot


def test_autres_regles():
    assert relatif("داكشي لي بغيت") == "داكشي اللي بغيت"
    assert relatif("ليا ديالي") == "ليا ديالي"
    assert hamzas("أش إلا آش") == "اش الا اش"
    assert finales("مدرسة مدرسه هاد") == "مدرسا مدرسا هاد"
    assert appliquer("كيفك؟", [ponctuation]) == "كيفك"


def test_noter_rend_les_trois_metriques():
    d = pd.DataFrame({"darija_norm": ["فالدار", "واش لاباس؟"],
                      "prediction": ["ف الدار", "واش لاباس"]})
    _, wer, sa = noter(d, [])
    # « ف الدار » coute deux operations, « لاباس » une, pour trois mots.
    assert wer == pytest.approx(1.0) and sa == 0
    assert noter(d, [ponctuation, clitiques]) == (0, 0, 1)
