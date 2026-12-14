"""Dessine les figures de la documentation, en HTML et SVG, dans fragments/.

Les valeurs viennent de mesures.json (docs/figures/mesurer.py), sans aucune
recopie a la main. Chaque graphique porte un tableau de ses valeurs, une bulle
sur chaque marque, accessible au clavier, et des couleurs definies dans
docs/_static/css/theme.css pour les modes clair et sombre.

La bande d'octets montre deux phrases et les sorties du service, relevees le
30 novembre 2026 avec le melange 3 en int8 (revision 96a5860).

Usage, depuis la racine du depot :
    python -m docs.figures.tracer
"""

import json
from html import escape
from pathlib import Path

ICI = Path(__file__).parent
FRAGMENTS = ICI / "fragments"
LARGEUR = 760
NOMS_REGIONS = {"Generic": "Sans région", "Tetouan": "Tétouan", "Fes": "Fès"}
EXEMPLES = [
    {"entree": "labas 3lik a khouya", "sortie": "لاباس عليك أ خويا",
     "cle_entree": 6, "cle_sortie": 6, "lecture": "Ici, 3 est la lettre ع",
     "sens": "Ça va, mon frère ?"},
    {"entree": "chrit 3 tomobilat", "sortie": "شريت 3 طوموبيلات",
     "cle_entree": 6, "cle_sortie": 5, "lecture": "Ici, 3 reste un nombre",
     "sens": "J’ai acheté trois voitures."},
]


def fr(x, decimales):
    """Un nombre ecrit a la francaise."""
    return f"{x:.{decimales}f}".replace(".", ",").replace("-", "−")


def cer(x):
    """Un CER, sur quatre decimales."""
    return fr(x, 4)


def pourcent(x):
    """Une proportion en pourcentage, avec une espace insecable."""
    return f"{fr(100 * x, 1)}\u00a0%"


def avec_intervalle(m, ecrire):
    """Une valeur suivie de son intervalle."""
    return f"{ecrire(m['valeur'])} [{ecrire(m['bas'])}\u00a0; {ecrire(m['haut'])}]"


def texte(x, y, contenu, classe="t", ancre="start"):
    """Un texte SVG."""
    return (f'<text x="{x:.1f}" y="{y:.1f}" class="{classe}" '
            f'text-anchor="{ancre}">{escape(contenu)}</text>')


def marque(bulle, zone, dessin):
    """Une marque, sa bulle et une zone de survol plus large qu'elle."""
    x, y, l, h = zone
    return (f'<g class="marque" tabindex="0" role="img" aria-label="{escape(bulle)}" '
            f'data-bulle="{escape(bulle)}"><rect class="zone" x="{x:.1f}" y="{y:.1f}" '
            f'width="{l:.1f}" height="{h:.1f}"/>{dessin}</g>')


def point(x0, x1, x, y, serie):
    """Un point et son intervalle."""
    return (f'<line class="intervalle {serie}" x1="{x0:.1f}" x2="{x1:.1f}" '
            f'y1="{y:.1f}" y2="{y:.1f}"/>'
            f'<circle class="point {serie}" cx="{x:.1f}" cy="{y:.1f}" r="5"/>')


def svg(hauteur, titre, corps):
    """Le cadre d'un graphique."""
    return (f'<svg class="graphique" viewBox="0 0 {LARGEUR} {hauteur}" role="group" '
            f'aria-label="{escape(titre)}">{"".join(corps)}</svg>')


def legende(series):
    """La legende des series, en HTML."""
    return ('<p class="legende">' + "".join(
        f'<span><i class="puce {c}"></i>{escape(n)}</span>' for c, n in series) + "</p>")


def table(entetes, lignes):
    """Le tableau des valeurs, replie sous le graphique."""
    th = "".join(f'<th scope="col">{escape(e)}</th>' for e in entetes)
    tr = "".join("<tr>" + f'<th scope="row">{escape(x[0])}</th>'
                 + "".join(f"<td>{escape(v)}</td>" for v in x[1:]) + "</tr>" for x in lignes)
    return (f'<details class="valeurs"><summary>Afficher les valeurs</summary>'
            f"<table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></details>")


def cadre(*parties):
    """Un fragment complet, defilable sur un petit ecran."""
    return ('<div class="cadre-figure" tabindex="0">' + parties[0] + "</div>"
            + "".join(parties[1:]) + "\n")


def systemes(m):
    """CER et exactitude de chaque systeme, un panneau par metrique."""
    haut, pas, gauche = 58, 42, 232
    panneaux = [("cer", "CER, plus bas = mieux", gauche, 225, (0.08, 0.19),
                 [0.08, 0.10, 0.12, 0.14, 0.16, 0.18], lambda v: fr(v, 2), cer),
                ("sa", "Exactitude de phrase, plus haut = mieux", gauche + 275, 235, (0.10, 0.40),
                 [0.10, 0.20, 0.30, 0.40], lambda v: f"{100 * v:.0f}\u00a0%", pourcent)]
    bas = haut + pas * len(m["systemes"])
    corps = []
    for i, s in enumerate(m["systemes"]):
        y = haut + pas * (i + 0.5)
        corps.append(texte(gauche - 18, y + 4.5, s["nom"],
                           "t fort" if s["cle"] == "questions" else "t", "end"))
    for cle, titre, x0, large, (a, b), reperes, ecrire, complet in panneaux:
        def x(v, x0=x0, large=large, a=a, b=b):
            """Abscisse d'une valeur dans ce panneau."""
            return x0 + (v - a) / (b - a) * large
        corps.append(texte(x0, 22, titre, "t titre"))
        for v in reperes:
            corps.append(f'<line class="grille" x1="{x(v):.1f}" x2="{x(v):.1f}" '
                         f'y1="{haut - 8}" y2="{bas}"/>')
            corps.append(texte(x(v), bas + 18, ecrire(v), "t axe", "middle"))
        for i, s in enumerate(m["systemes"]):
            y, v = haut + pas * (i + 0.5), s[cle]
            serie = "s-baseline" if s["cle"] == "baseline" else "s-modele"
            dessin = point(x(v["bas"]), x(v["haut"]), x(v["valeur"]), y, serie)
            if s["cle"] in ("baseline", "melange3", "questions"):
                dessin += texte(x(v["valeur"]), y - 11, complet(v["valeur"]), "t etiquette", "middle")
            corps.append(marque(f"{s['nom']} : {avec_intervalle(v, complet)}",
                                (x0 - 8, y - pas / 2, large + 16, pas), dessin))
    lignes = [(s["nom"], avec_intervalle(s["cer"], cer), avec_intervalle(s["wer"], pourcent),
               avec_intervalle(s["sa"], pourcent)) for s in m["systemes"]]
    return cadre(svg(bas + 30, "CER et exactitude de phrase de chaque système", corps),
                 legende([("s-baseline", "Baseline"), ("s-modele", "ByT5")]),
                 table(["Système", "CER", "WER", "Exactitude de phrase"], lignes))


def longueurs(m):
    """Exactitude de phrase selon le nombre de mots de la reference."""
    haut, bas, gauche, large, barre = 58, 286, 56, LARGEUR - 76, 24

    def y(v):
        """Ordonnee d'une proportion."""
        return bas - v / 0.8 * (bas - haut)

    corps = [texte(gauche, 16, "Exactitude de phrase", "t titre")]
    for v in (0, 0.2, 0.4, 0.6, 0.8):
        corps.append(f'<line class="grille" x1="{gauche}" x2="{gauche + large}" '
                     f'y1="{y(v):.1f}" y2="{y(v):.1f}"/>')
        corps.append(texte(gauche - 8, y(v) + 4, f"{100 * v:.0f}\u00a0%", "t axe", "end"))
    pas = large / len(m["longueurs"])
    for i, g in enumerate(m["longueurs"]):
        centre = gauche + pas * (i + 0.5)
        corps.append(texte(centre, bas + 20, g["nom"], "t", "middle"))
        corps.append(texte(centre, bas + 37, f"{g['phrases']} phrases", "t axe", "middle"))
        for cle, nom, dx in (("baseline", "Baseline", -barre - 1), ("melange3", "ByT5, mélange 3", 1)):
            v, x = g[cle], centre + dx
            serie = "s-baseline" if cle == "baseline" else "s-modele"
            h = bas - y(v["valeur"])
            r = min(4, h)
            dessin = ""
            if h > 0:
                dessin = (f'<path class="barre {serie}" d="M{x:.1f},{bas} v{-(h - r):.1f} '
                          f'q0,{-r:.1f} {r:.1f},{-r:.1f} h{barre - 2 * r:.1f} '
                          f'q{r:.1f},0 {r:.1f},{r:.1f} v{h - r:.1f} z"/>')
            m_x = x + barre / 2
            if v["haut"] > v["bas"]:
                dessin += (f'<line class="moustache" x1="{m_x:.1f}" x2="{m_x:.1f}" '
                           f'y1="{y(v["bas"]):.1f}" y2="{y(v["haut"]):.1f}"/>')
            dessin += texte(m_x, y(v["haut"]) - 6, f"{100 * v['valeur']:.0f}", "t etiquette", "middle")
            corps.append(marque(f"{nom}, {g['nom']} : {avec_intervalle(v, pourcent)}",
                                (x - 4, haut, barre + 8, bas - haut), dessin))
    lignes = [(g["nom"], str(g["phrases"]), avec_intervalle(g["baseline"], pourcent),
               avec_intervalle(g["melange3"], pourcent)) for g in m["longueurs"]]
    return cadre(svg(bas + 48, "Exactitude de phrase selon la longueur", corps),
                 legende([("s-baseline", "Baseline"), ("s-modele", "ByT5, mélange 3")]),
                 table(["Longueur de la référence", "Phrases", "Baseline", "ByT5, mélange 3"], lignes))


def regions(m):
    """CER par variete regionale, baseline et modele servi."""
    haut, pas, gauche, large = 34, 40, 170, LARGEUR - 200
    bas = haut + pas * len(m["regions"])

    def x(v):
        """Abscisse d'un CER."""
        return gauche + v / 0.30 * large

    corps = [texte(gauche, 16, "CER, plus bas = mieux", "t titre")]
    for v in (0, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30):
        corps.append(f'<line class="grille" x1="{x(v):.1f}" x2="{x(v):.1f}" '
                     f'y1="{haut - 6}" y2="{bas}"/>')
        corps.append(texte(x(v), bas + 18, fr(v, 2), "t axe", "middle"))
    for i, g in enumerate(m["regions"]):
        centre, nom = haut + pas * (i + 0.5), NOMS_REGIONS.get(g["nom"], g["nom"])
        corps.append(texte(gauche - 50, centre + 4.5, nom, "t", "end"))
        corps.append(texte(gauche - 14, centre + 4.5, str(g["phrases"]), "t axe", "end"))
        for cle, libelle, dy in (("baseline", "Baseline", -8), ("melange3", "ByT5, mélange 3", 8)):
            v, yy = g[cle], centre + dy
            serie = "s-baseline" if cle == "baseline" else "s-modele"
            corps.append(marque(f"{nom}, {libelle} : {avec_intervalle(v, cer)}",
                                (gauche - 6, yy - 8, large + 12, 16),
                                point(x(v["bas"]), x(v["haut"]), x(v["valeur"]), yy, serie)))
    lignes = [(NOMS_REGIONS.get(g["nom"], g["nom"]), str(g["phrases"]),
               avec_intervalle(g["baseline"], cer), avec_intervalle(g["melange3"], cer))
              for g in m["regions"]]
    return cadre(svg(bas + 30, "CER selon la variété régionale", corps),
                 legende([("s-baseline", "Baseline"), ("s-modele", "ByT5, mélange 3")]),
                 table(["Variété", "Phrases", "Baseline", "ByT5, mélange 3"], lignes))


def cellules(chaine, cle):
    """Chaque caractere au-dessus de ses octets UTF-8, en hexadecimal."""
    sortie = []
    for i, c in enumerate(chaine):
        octets = "".join(f"<b>{o:02X}</b>" for o in c.encode("utf-8"))
        classe = "cellule cle" if i == cle else "cellule"
        visible = "␣" if c == " " else escape(c)
        sortie.append(f'<span class="{classe}"><i>{visible}</i>{octets}</span>')
    return "".join(sortie)


def octets(_=None):
    """La bande d'octets : ce que le modele lit, et ce qu'il ecrit."""
    blocs = []
    for e in EXEMPLES:
        assert e["entree"][e["cle_entree"]] == "3"
        assert e["sortie"][e["cle_sortie"]] in "ع3"
        blocs.append(
            '<div class="paire">'
            f'<p class="lecture"><strong>{escape(e["lecture"])}</strong>'
            f'<span>« {escape(e["sens"])} »</span></p>'
            f'<p class="phrase latin" lang="ary-Latn">{escape(e["entree"])}</p>'
            f'<div class="bande" dir="ltr" tabindex="0" role="group" '
            f'aria-label="Octets lus : {escape(e["entree"])}">'
            f'<div class="rang">{cellules(e["entree"], e["cle_entree"])}</div></div>'
            f'<p class="phrase arabe" dir="rtl" lang="ary-Arab">{escape(e["sortie"])}</p>'
            f'<div class="bande" dir="rtl" tabindex="0" role="group" '
            f'aria-label="Octets écrits : {escape(e["sortie"])}">'
            f'<div class="rang">{cellules(e["sortie"], e["cle_sortie"])}</div></div>'
            "</div>")
    return '<div class="octets">' + "".join(blocs) + "</div>\n"


def dessiner():
    """Tous les fragments, par nom de fichier."""
    m = json.loads((ICI / "mesures.json").read_text(encoding="utf-8"))
    return {"systemes.html": systemes(m), "longueurs.html": longueurs(m),
            "regions.html": regions(m), "octets.html": octets()}


def main():
    """Ecrit les fragments."""
    FRAGMENTS.mkdir(exist_ok=True)
    for nom, contenu in dessiner().items():
        (FRAGMENTS / nom).write_text(contenu, encoding="utf-8", newline="\n")
        print("ecrit :", nom)


if __name__ == "__main__":
    main()
