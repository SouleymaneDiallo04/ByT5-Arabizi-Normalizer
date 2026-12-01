"""Relire un checkpoint precis : le bon pas, et le format attendu par les mesures."""

import json

import pandas as pd
import pytest

from evaluation.predire_test import COLONNES, ecrire, verifier_pas


def etat(dossier, pas):
    (dossier / "trainer_state.json").write_text(json.dumps({"global_step": pas}),
                                                encoding="utf-8")


def test_le_pas_attendu_est_accepte(tmp_path):
    etat(tmp_path, 7500)
    verifier_pas(tmp_path, 7500)


def test_un_autre_pas_est_refuse(tmp_path):
    etat(tmp_path, 5000)
    with pytest.raises(SystemExit, match="pas 5000, 7500 attendu"):
        verifier_pas(tmp_path, 7500)


def test_sans_etat_le_pas_ne_se_verifie_pas(tmp_path):
    with pytest.raises(SystemExit, match="impossible a verifier"):
        verifier_pas(tmp_path, 7500)


def test_le_fichier_garde_l_ordre_et_les_colonnes(tmp_path):
    test = pd.DataFrame({c: [f"{c}0", f"{c}1"] for c in COLONNES} | {"key_ar": ["x", "y"]})
    ecrire(test, ["أ", "ب"], tmp_path / "p.csv")
    lu = pd.read_csv(tmp_path / "p.csv")
    assert lu.columns.tolist() == COLONNES + ["prediction"]
    assert lu["prediction"].tolist() == ["أ", "ب"]
    assert lu["id"].tolist() == ["id0", "id1"]
