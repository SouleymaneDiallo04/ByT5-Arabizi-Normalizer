"""Ecrit les predictions d'un modele ou d'un checkpoint sur les 850 phrases du test.

L'entrainement n'ecrit les predictions que du checkpoint garde, celui dont la
perte de validation est la plus basse. Deux entrainements peuvent donc etre
compares a des nombres de pas differents. Ce script relit un checkpoint precis,
pour les comparer a nombre de pas egal (journal du 1er decembre).

Le decodage est celui de l'entrainement : fp32, glouton, lots de 16, memes
longueurs maximales et meme ordre. Sur le meme materiel, relire le modele garde
doit donc redonner son fichier de predictions : c'est le controle a faire avant
de se fier a un autre checkpoint.

Usage, depuis la racine du depot :
    python -m evaluation.predire_test MODELE sortie.csv
    python -m evaluation.predire_test byt5-x/checkpoint-7500 sortie.csv --pas 7500
    python -m evaluation.predire_test DEPOT sortie.csv --revision SHA
"""

import argparse
import json
from pathlib import Path

from donnees.decouper_test import charger
from modele.inference import predire

TOKENIZER = "google/byt5-small"
COLONNES = ["id", "transliteration", "darija", "darija_norm", "topic",
            "annotator_dialect", "mot_isole"]


def verifier_pas(dossier, attendu):
    """Controle le nombre de pas d'un checkpoint.

    Raises:
        SystemExit: etat d'entrainement absent, ou nombre de pas different.
    """
    etat = Path(dossier) / "trainer_state.json"
    if not etat.exists():
        raise SystemExit(f"{etat} absent : nombre de pas impossible a verifier")
    pas = json.loads(etat.read_text(encoding="utf-8"))["global_step"]
    if pas != attendu:
        raise SystemExit(f"{dossier} est au pas {pas}, {attendu} attendu")


def ecrire(test, textes, sortie):
    """Ecrit les predictions, avec les colonnes du fichier ecrit par l'entrainement."""
    resultat = test[COLONNES].copy()
    resultat["prediction"] = textes
    resultat.to_csv(sortie, index=False, encoding="utf-8-sig")


def main():
    """Charge le modele, decode le test et ecrit le fichier de predictions."""
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("modele", help="dossier d'un modele ou d'un checkpoint, ou depot Hugging Face")
    p.add_argument("sortie", help="fichier CSV a ecrire")
    p.add_argument("--revision", help="revision exacte, pour un depot Hugging Face")
    p.add_argument("--pas", type=int, help="nombre de pas attendu du checkpoint")
    a = p.parse_args()
    if a.pas is not None:
        verifier_pas(a.modele, a.pas)

    import torch
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    appareil = "cuda" if torch.cuda.is_available() else "cpu"
    # ByT5 n'a pas de vocabulaire appris : son tokenizer est le meme pour tous nos
    # modeles, et un checkpoint n'en contient pas toujours un.
    tok = AutoTokenizer.from_pretrained(TOKENIZER)
    modele = (AutoModelForSeq2SeqLM.from_pretrained(a.modele, revision=a.revision)
              .to(appareil).eval())
    test = charger("test_real.csv")
    textes, _ = predire(modele, tok, test["transliteration"].astype(str).tolist(), appareil)
    ecrire(test, textes, a.sortie)
    print(f"{len(test)} predictions de {a.modele} dans {a.sortie}, sur {appareil}")


if __name__ == "__main__":
    main()
