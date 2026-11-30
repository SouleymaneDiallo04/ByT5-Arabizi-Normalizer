"""Typographie du texte francais qui cite de l'arabe, sans dependance.

Ajoute des espaces insecables et des marques de sens invisibles, et retablit une
apostrophe que Sphinx a prise pour un guillemet. Aucun autre caractere visible ne
change : tests/test_article.py le verifie.
"""

import re

INSECABLE, FINE, GAUCHE_DROITE = "\u00a0", "\u202f", "\u200e"

REGLES = [
    # Avant du code, Sphinx fait un guillemet fermant de l'apostrophe de « l'id ».
    (re.compile(r"(?<=\b[cdjlmnstCDJLMNST])\u201d$|(?<=\b[Qq]u)\u201d$"), "\u2019"),
    # 186 861 ne se coupe pas en fin de ligne.
    (re.compile(r"(?<=\d) (?=\d{3}(?!\d))"), FINE),
    (re.compile(r" (?=[;!?](?:\s|$))"), FINE),
    (re.compile(r" (?=:(?:\s|$)|[%»])"), INSECABLE),
    (re.compile(r"(?<=«) "), INSECABLE),
    (re.compile(r"(?<=\d) (?=(?:s|h|Mo|Go|pas|points?|phrases|paires)\b)"), INSECABLE),
    # Entre deux mots arabes, une virgule ou une fleche prend leur sens : sans
    # cette marque, une liste ou « reference, fleche, sortie » s'affiche a l'envers.
    (re.compile(r"(?<=[ء-يٱ-ۓ])(?=\s*[,;:.()/→«»])"),
     GAUCHE_DROITE),
]


def typographier(texte):
    """Pose les espaces insecables, et garde le sens du francais autour de l'arabe."""
    for motif, remplacement in REGLES:
        texte = motif.sub(remplacement, texte)
    return texte
