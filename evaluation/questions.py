"""Un gain vient-il de ؟ justes que le modele n'ecrit plus ?

Les references de TerjamaBench n'ecrivent pas toujours le ؟ d'une question. Un
modele qui en retire un juste peut donc gagner une phrase exacte et un mot juste,
alors que sa sortie est moins bonne (journal des 30 novembre et 1er decembre).
Ce script compare deux modeles, avec les regles de sortie :

  - CER, WER et SA avec les ؟, puis sans aucun ؟ des deux cotes ;
  - les ؟ finals retires et ajoutes, parmi les questions probables.

Une question probable se reconnait a sa traduction anglaise dans TerjamaBench :
elle finit par « ? », ou commence par un mot interrogatif ou un auxiliaire. C'est
un indice, pas une verite, mais il ne depend ni de la reference arabe ni des
modeles. Aucune phrase n'est affichee : l'evaluation ne sert qu'a compter.

Garde-fou a deux conditions, qui s'ajoute aux regles et ne les remplace pas :
  1. parmi les questions probables, les ؟ retires ne depassent pas
     significativement les ؟ ajoutes (test du signe, p < 0,05) ;
  2. l'ecart de SA calcule sans les ؟ est positif.

Usage, depuis la racine du depot :
    python -m evaluation.questions apres.csv avant.csv
"""

import argparse

import pandas as pd
from huggingface_hub import hf_hub_download

from donnees.decouper_test import prelever
from donnees.harmoniser import harmoniser
from evaluation.apparier import comparer, intervalles, signe
from evaluation.evaluate import normaliser

DEPOT = "sawti-nlp/darija-arabizi-corpus"
TERJAMA = "test_candidates/terjamabench/data/test-00000-of-00001.parquet"
DEBUTS = {"what", "what's", "who", "whose", "how", "where", "when", "why", "which",
          "is", "are", "am", "was", "were", "do", "does", "did", "can", "could",
          "will", "would", "should", "have", "has", "may"}


def question_probable(anglais):
    """Vrai si la traduction anglaise a la forme d'une question."""
    mots = str(anglais).strip().lower().split()
    return bool(mots) and (mots[-1].endswith("?") or mots[0] in DEBUTS)


def retirer(texte):
    """Le texte sans aucun ؟, ses espaces ramenes a un seul."""
    return " ".join(texte.replace("؟", " ").split())


def suivre(d):
    """Compte les ؟ finals des deux modeles parmi les questions probables.

    Le cadre porte les colonnes avant, apres et question.
    """
    q = d[d["question"]]
    avant, apres = (q[c].str.endswith("؟") for c in ("avant", "apres"))
    retires, ajoutes = int((avant & ~apres).sum()), int((~avant & apres).sum())
    return {"questions": len(q), "avant": int(avant.sum()), "apres": int(apres.sum()),
            "retires": retires, "ajoutes": ajoutes, "p": signe(retires, ajoutes)}


def garde_fou(suivi, sans):
    """Les deux conditions : questions gardees, et gain de SA sans les ؟."""
    perte = suivi["retires"] > suivi["ajoutes"] and suivi["p"] < 0.05
    return not perte, sans["sa"][0] > 0


def preparer(apres, avant):
    """Reunit les deux modeles, les regles de sortie et les questions probables.

    Raises:
        SystemExit: phrases differentes, ou TerjamaBench dans un autre ordre.
    """
    if apres["id"].tolist() != avant["id"].tolist():
        raise SystemExit("les deux fichiers ne portent pas les memes phrases")
    terjama = pd.read_parquet(hf_hub_download(DEPOT, TERJAMA, repo_type="dataset"))
    arabizi = terjama["Arabizi"].astype(str).str.split().str.join(" ")
    if arabizi.tolist() != apres["transliteration"].astype(str).tolist():
        raise SystemExit("TerjamaBench n'est pas dans l'ordre du fichier de predictions")
    d = pd.DataFrame({c: apres[c] for c in ("id", "darija_norm", "topic", "annotator_dialect")})
    d["apres"], d["avant"] = apres["prediction"], avant["prediction"]
    for colonne in ("apres", "avant"):
        d[colonne] = d[colonne].map(lambda t: harmoniser(normaliser(str(t))))
    d["darija_norm"] = d["darija_norm"].map(lambda t: normaliser(str(t)))
    d["question"] = [question_probable(x) for x in terjama["English"]]
    return d


def afficher(nom, c, ic):
    """Affiche les metriques, leurs intervalles et les tests du signe."""
    print(f"-- {nom}")
    for m, f, u in (("cer", 1, ""), ("wer", 100, " points"), ("sa", 100, " points")):
        e, bas, haut = (f * x for x in ic[m])
        n = 4 if f == 1 else 1
        etabli = "etabli" if bas > 0 or haut < 0 else "non etabli"
        print(f"   {m.upper():3} {f * c[m][0]:.{n}f} -> {f * c[m][1]:.{n}f} : "
              f"{e:+.{n}f}{u} [{bas:+.{n}f} ; {haut:+.{n}f}], {etabli}")
    print(f"   phrases meilleures / pires {c['mieux']} / {c['pire']}, p = {c['p_phrases']:.3f} ; "
          f"exactes gagnees / perdues {c['gagnees']} / {c['perdues']}, p = {c['p_exactes']:.3f}")


def main():
    """Compare deux fichiers de predictions avec et sans les ؟, puis les questions."""
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("apres", help="predictions du modele a juger")
    p.add_argument("avant", help="predictions de son temoin")
    a = p.parse_args()

    d = preparer(pd.read_csv(a.apres), pd.read_csv(a.avant))
    for nom, x in zip(("reglage", "evaluation"), prelever(d)):
        print(f"\n== {nom}, {len(x)} phrases, regles de sortie sur les deux modeles")
        afficher("avec les ؟", comparer(x), intervalles(x))
        y = x.assign(**{c: x[c].map(retirer) for c in ("darija_norm", "avant", "apres")})
        sans = intervalles(y)
        afficher("sans les ؟", comparer(y), sans)
        s = suivre(x)
        print(f"-- ؟ final parmi {s['questions']} questions probables : {s['avant']} -> "
              f"{s['apres']} ; {s['retires']} retires, {s['ajoutes']} ajoutes, p = {s['p']:.3f}")
        if nom == "evaluation":
            gardees, gain = garde_fou(s, sans)
            print(f"-- garde-fou : questions gardees {'oui' if gardees else 'NON'} ; "
                  f"SA en hausse sans les ؟ {'oui' if gain else 'NON'}")


if __name__ == "__main__":
    main()
