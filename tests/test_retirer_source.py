"""Retrait d'une source, donnees/retirer_source.py."""

import pandas as pd
import pytest

from donnees.retirer_source import retirer


def train():
    """Trois lignes, deux sources."""
    return pd.DataFrame({"id": ["a", "b", "c"], "source": ["x", "y", "x"],
                         "darija_norm": ["1", "2", "3"]})


def test_retire_la_source_et_garde_l_ordre():
    reste = retirer(train(), "y")
    assert reste["id"].tolist() == ["a", "c"]
    assert list(reste.columns) == list(train().columns)


def test_une_source_absente_arrete():
    with pytest.raises(ValueError, match="source absente"):
        retirer(train(), "Y")
