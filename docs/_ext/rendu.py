"""Extensions de la documentation : figures HTML numerotees, bibliographie et
typographie francaises.

    ```{graphique} /figures/fragments/systemes.html
    :name: fig-systemes

    Legende de la figure.
    ```

Le fragment est insere tel quel, pour garder les bulles et les couleurs des modes
clair et sombre. Avec un nom, la figure est numerotee et citable par {numref}.
"""

from pathlib import Path

from docutils import nodes
from docutils.parsers.rst import directives
from pybtex.plugin import register_plugin
from pybtex.richtext import Text
from pybtex.style.formatting.unsrt import Style as StyleNumerique
from pybtex.style.template import (field, first_of, href, join, names, optional,
                                   sentence, tag, words)
from sphinx.transforms.post_transforms import SphinxPostTransform
from sphinx.util.docutils import SphinxDirective
from typographie import typographier


class Graphique(SphinxDirective):
    """Une figure numerotee dont le contenu est un fragment HTML."""

    required_arguments = 1
    final_argument_whitespace = True
    has_content = True
    option_spec = {"name": directives.unchanged_required}

    def run(self):
        """Construit la figure, sa legende et sa cible de renvoi."""
        relatif, chemin = self.env.relfn2path(self.arguments[0])
        self.env.note_dependency(relatif)
        # Sphinx numerote toute figure legendee. Sans nom, l'illustration n'est pas
        # une figure : celles de l'article restent numerotees a partir de 1.
        numerotee = "name" in self.options
        figure = (nodes.figure if numerotee else nodes.container)(
            classes=["figure-donnees"])
        figure += nodes.raw("", Path(chemin).read_text(encoding="utf-8"), format="html")
        contenu = nodes.Element()
        self.state.nested_parse(self.content, self.content_offset, contenu)
        if len(contenu) != 1 or not isinstance(contenu[0], nodes.paragraph):
            raise self.error("une figure demande une legende d'un seul paragraphe")
        figure += (nodes.caption("", "", *contenu[0].children) if numerotee
                   else nodes.paragraph("", "", *contenu[0].children,
                                        classes=["legende-libre"]))
        self.set_source_info(figure)
        self.add_name(figure)
        return [figure]


class StyleFrancais(StyleNumerique):
    """Bibliographie numerotee dans l'ordre des citations, ecrite en francais."""

    def format_names(self, role, as_sentence=True):
        """Les auteurs, le dernier introduit par « et »."""
        auteurs = names(role, sep=", ", sep2=" et ", last_sep=" et ")
        return sentence[auteurs] if as_sentence else auteurs

    def __init__(self, *args, **kwargs):
        """Ecrit « al. » pour « others », qui abrege une liste d'auteurs dans le .bib."""
        super().__init__(*args, **kwargs)
        # pybtex pose cette fonction sur l'instance : une methode serait ignoree.
        ecrire = self.format_name
        self.format_name = lambda personne, abreger=False: (
            Text("al.") if str(personne) == "others" else ecrire(personne, abreger))

    def _gabarit(self, e):
        """Auteurs. Titre. Revue ou actes, pages, annee. Lien. Note."""
        return join(sep=" ")[
            optional[self.format_names("author")],
            sentence[tag("em")[field("title", raw=True)]],
            sentence(sep=", ")[
                optional[first_of[optional[field("journal")], optional[field("booktitle")],
                                  optional[field("howpublished")]]],
                optional[words["vol.", field("volume")]],
                optional[words["p.", field("pages")]],
                field("year"),
            ],
            first_of[
                optional[sentence[href[join["https://doi.org/", field("doi", raw=True)],
                                       join["doi:", field("doi", raw=True)]]]],
                optional[sentence[href[field("url", raw=True), field("url", raw=True)]]],
                "",
            ],
            optional[sentence[field("note")]],
        ]

    get_article_template = get_inproceedings_template = _gabarit
    get_misc_template = get_techreport_template = _gabarit


class Typographie(SphinxPostTransform):
    """Applique la typographie au texte, jamais au code ni aux formules."""

    default_priority = 900
    IGNORES = (nodes.literal, nodes.literal_block, nodes.raw, nodes.math,
               nodes.math_block, nodes.comment)

    def run(self, **kwargs):
        """Remplace chaque texte hors code, formule et contenu brut."""
        for texte in list(self.document.findall(nodes.Text)):
            parent = texte.parent
            while parent is not None and not isinstance(parent, self.IGNORES):
                parent = parent.parent
            if parent is None and (nouveau := typographier(str(texte))) != str(texte):
                texte.parent.replace(texte, nodes.Text(nouveau))


register_plugin("pybtex.style.formatting", "francais", StyleFrancais)


def setup(app):
    """Declare la directive et la typographie."""
    app.add_directive("graphique", Graphique)
    app.add_post_transform(Typographie)
    return {"parallel_read_safe": True, "parallel_write_safe": True}
