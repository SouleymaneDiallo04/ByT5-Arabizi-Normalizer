"""Reglages du service, modifiables par variables d'environnement."""

import os

MODELE = os.environ.get("MODELE", "sawti-nlp/byt5-arabizi-normalizer")

# Revision figee du depot Hugging Face : celle de questions, branche questions
# (journal du 7 decembre ; ENF-04). La calibration est liee a cette revision, et le service refuse de
# demarrer si elles ne concordent pas. Pour un modele copie en local, MODELE est
# un chemin et MODELE_REVISION doit dire de quelle revision il provient.
REVISION = os.environ.get("MODELE_REVISION",
                          "2db23bae3449c6d55d086d8a2206f2c536ca2cd0")

CALIBRATION = os.environ.get(
    "CALIBRATION", os.path.join(os.path.dirname(__file__), "calibration.json"))

# Modele servi quantifie en entier 8 bits, ses 129 couches lineaires, decodees
# une phrase a la fois (journal du 7 decembre).
# QUANTIFIE=0 sert le modele en pleine precision, avec sa propre calibration
# (CALIBRATION) : la quantification deplace les confiances.
QUANTIFIE = os.environ.get("QUANTIFIE", "1") != "0"

# Phrases par requete de lot (EF-06). Au-dela, mieux vaut plusieurs requetes :
# sur processeur, un lot de 16 prend deja une quinzaine de secondes.
MAX_LOT = int(os.environ.get("MAX_LOT", 64))

# Base du registre de validation humaine. Definie, chaque prediction y est
# enregistree avant que la reponse parte ; absente, le service n'enregistre
# rien, comme dans les tests ou hors de la chaine docker compose.
DATABASE_URL = os.environ.get("DATABASE_URL")
