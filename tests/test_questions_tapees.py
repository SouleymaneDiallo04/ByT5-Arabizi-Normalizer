"""Un « ? » tape dans l'entree doit devenir un ؟ : compte des pertes entre deux modeles."""

import pandas as pd
import pytest

from evaluation.questions_tapees import compter, reunir


def passe(sorties, bruit="ponctuation", entrees=("fin???", "salam?!", "safi!!"), refusee=False):
    return pd.DataFrame({"id": ["a", "b", "c"], "bruit": bruit, "entree": entrees,
                         "refusee": refusee, "partie": "evaluation", "sortie": sorties})


def test_compte_les_signes_perdus_et_le_sens_de_chaque_changement():
    d = reunir(passe(["فين", "سلام؟", "صافي"]), passe(["فين؟", "سلام", "صافي"]))
    assert compter(d) == {"entrees": 2, "perdus_avant": 1, "perdus_apres": 1,
                          "retires": 1, "ajoutes": 1, "p": 1.0}


def test_seules_les_entrees_avec_un_signe_tape_comptent():
    d = reunir(passe(["فين؟", "سلام؟", "صافي؟"]), passe(["فين؟", "سلام؟", "صافي؟"]))
    assert d["entree"].tolist() == ["fin???", "salam?!"]


def test_les_autres_bruits_et_les_entrees_refusees_sont_ignores():
    assert reunir(passe("x", bruit="emoji"), passe("x", bruit="emoji")).empty
    assert reunir(passe("x", refusee=True), passe("x", refusee=True)).empty


def test_une_sortie_vide_est_une_perte():
    d = reunir(passe([None, "سلام؟", "صافي"]), passe(["فين؟", "سلام؟", "صافي"]))
    assert compter(d)["retires"] == 1


def test_le_test_du_signe_est_bilateral_et_exact():
    d = pd.DataFrame({"avant": [True] * 6, "apres": [False] * 6})
    assert compter(d)["p"] == pytest.approx(2 / 2 ** 6)


def test_des_entrees_differentes_sont_refusees():
    with pytest.raises(SystemExit, match="memes entrees"):
        reunir(passe("x"), passe("x", entrees=("fin?", "salam?!", "safi!!")))
