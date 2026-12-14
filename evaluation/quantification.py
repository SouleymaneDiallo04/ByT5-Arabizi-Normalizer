"""Sensibilite du modele a la quantification, groupe de couches par groupe.

Le cadrage du projet demande un modele quantifie. Quantifier toutes les couches
lineaires en entier 8 bits multipliait pourtant le CER par 3,8 (cahier des
charges, ENF-02). Plutot que d'ecarter la quantification d'un bloc, on cherche
ou se loge la degradation. La famille T5 porte des activations extremes en
sortie de ses couches feed-forward (wo), au point que transformers garde ces
couches en pleine precision quand le reste du modele passe en fp16.

Deux etapes, qui ne se melangent pas :

  selection  chaque groupe de couches est quantifie seul, puis les groupes
             inoffensifs ensemble, sur les 172 phrases du jeu de reglage :
             choisir une configuration est un reglage, il ne se fait pas sur
             les phrases d'evaluation ;
  mesure     la configuration retenue est mesuree une seule fois sur les 678
             phrases d'evaluation, avec --final.

Processeur uniquement : c'est la que le service tourne, et la quantification
dynamique de torch n'existe que la.

Le mode --choix applique la regle du 7 decembre 2026 (evaluation/choix_int8.py) :
fp32, 116 et 129 couches sur le reglage, phrase par phrase, avec le test du signe
et les sorties coupees. --final accepte alors le nom de la configuration retenue.

Usage, depuis la racine du depot :
    python -m evaluation.quantification
    python -m evaluation.quantification --choix
    python -m evaluation.quantification --final 129
    python -m evaluation.quantification --final enc_attention,dec_attention
"""

import argparse
import time

import pandas as pd
import torch
from huggingface_hub import hf_hub_download
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM

from donnees.decouper_test import prelever
from evaluation.evaluate import mesurer, normaliser
from evaluation.mesures import DEPOT_DONNEES, latence, taille_mo
from evaluation.choix_int8 import CONFIGURATIONS, bilan, choisir
from modele.inference import decoder
from modele.quantification import GROUPES, couches, quantifier
from service.config import MODELE, REVISION

# Un groupe dont la quantification seule degrade le CER de moins de 2 % est
# juge inoffensif, et rejoint la combinaison finale. Les configurations sont
# comparees sur les memes phrases : l'ecart ne doit rien au tirage.
TOLERANCE = 0.02
PHRASES_LATENCE = 50


def charger_modele():
    """Le modele servi, a la revision figee du service, en pleine precision."""
    return AutoModelForSeq2SeqLM.from_pretrained(MODELE, revision=REVISION).eval()


def evaluer(nom, groupes, par_groupe, tok, donnees):
    """CER, exactitude, taille et latence d'une configuration."""
    modele = charger_modele()
    noms = [n for g in groupes for n in par_groupe[g]]
    if noms:
        modele = quantifier(modele, noms)
    debut = time.perf_counter()
    # En int8, une phrase a la fois, comme le service : decodee en lot, sa
    # sortie dependrait de ses voisines (modele/inference.py).
    pred, _, completes = decoder(modele, tok, donnees["transliteration"].astype(str).tolist(),
                                 "cpu", confiance=False, **({"taille_lot": 1} if noms else {}))
    duree = time.perf_counter() - debut
    m = mesurer(donnees["darija_norm"].map(normaliser), [normaliser(p) for p in pred])
    phrases = donnees["transliteration"].astype(str).tolist()[:PHRASES_LATENCE]
    lat = latence(modele, tok, phrases, "cpu", 1)
    return {"configuration": nom, "couches": len(noms), "taille_mo": taille_mo(modele),
            "cer": m["cer"], "wer": m["wer"], "exactitude": m["exactitude"],
            "latence_mediane": lat["mediane"], "latence_p90": lat["p90"],
            "duree_s": duree, "predictions": pred, "completes": completes}


def afficher(ligne, reference):
    """Affiche une configuration, son CER etant aussi rapporte a la reference."""
    print(f"{ligne['configuration'][:44]:44} {ligne['couches']:>4} "
          f"{ligne['taille_mo']:>6.0f} {ligne['cer']:>8.4f} "
          f"{ligne['cer'] / reference['cer']:>6.2f}x "
          f"{100 * ligne['wer']:>6.1f}% "
          f"{100 * ligne['exactitude']:>6.1f}% "
          f"{ligne['latence_mediane']:>7.3f}s {ligne['latence_p90']:>6.3f}s", flush=True)


def main():
    """Mesure les groupes de couches sur le reglage, ou un choix avec --final."""
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--final", help="configuration (116 ou 129) ou groupes separes par des "
                                   "virgules, mesures une fois sur les 678 phrases d'evaluation")
    p.add_argument("--choix", action="store_true",
                   help="regle du 7 decembre : fp32, 116 et 129 couches sur le reglage")
    a = p.parse_args()

    print(f"modele : {MODELE}@{REVISION[:7]} | processeur, "
          f"{torch.get_num_threads()} fils | torch {torch.__version__}")
    tok = AutoTokenizer.from_pretrained(MODELE, revision=REVISION)
    par_groupe, hors_groupe = couches(charger_modele())
    for g, noms in par_groupe.items():
        print(f"  {g:15} {len(noms):3} couches")
    if hors_groupe:
        print(f"  hors groupe, jamais quantifiees : {hors_groupe}")

    test = pd.read_csv(hf_hub_download(DEPOT_DONNEES, "splits/test_real.csv",
                                       repo_type="dataset"))
    reglage, evaluation = prelever(test)

    if a.final:
        groupes = list(CONFIGURATIONS.get(a.final, a.final.split(",")))
        inconnus = sorted(set(groupes) - set(GROUPES))
        if inconnus:
            raise SystemExit(f"groupes inconnus : {inconnus} ; connus : {list(GROUPES)}")
        donnees, plan = evaluation, [("fp32", []), (a.final, groupes)]
        print(f"\nmesure finale, {len(evaluation)} phrases d'evaluation")
    elif a.choix:
        donnees = reglage
        plan = [("fp32", [])] + [(nom, list(g)) for nom, g in CONFIGURATIONS.items()]
        print(f"\nchoix des couches, {len(reglage)} phrases du jeu de reglage")
    else:
        donnees = reglage
        plan = [("fp32", [])] + [(g, [g]) for g in GROUPES]
        plan += [("tout", list(GROUPES)),
                 ("tout sauf ffn_sortie", [g for g in GROUPES if not g.endswith("ffn_sortie")])]
        print(f"\nselection, {len(reglage)} phrases du jeu de reglage")

    print(f"\n{'configuration':44} {'couch':>4} {'Mo':>6} {'CER':>8} {'/fp32':>7} "
          f"{'WER':>7} {'SA':>7} {'lat.med':>8} {'p90':>7}")
    lignes = []
    for nom, groupes in plan:
        lignes.append(evaluer(nom, groupes, par_groupe, tok, donnees))
        afficher(lignes[-1], lignes[0])

    if a.final or a.choix:
        ref = donnees["darija_norm"].tolist()
        bilans = {l["configuration"]: bilan(ref, lignes[0]["predictions"], l["predictions"],
                                            lignes[0]["completes"], l["completes"])
                  for l in lignes[1:]}
        for nom, b in bilans.items():
            print(f"{nom} contre fp32 : meilleures / pires {b['mieux']} / {b['pire']}, "
                  f"p = {b['p_phrases']:.3f} ; exactes gagnees / perdues {b['gagnees']} / "
                  f"{b['perdues']}, p = {b['p_exactes']:.3f} ; sorties coupees "
                  f"{b['coupees_fp32']} -> {b['coupees']}")
        if a.choix:
            choix, motifs = choisir(bilans)
            for nom, m in motifs.items():
                print(f"  {nom} : {'admise' if not m else 'exclue, ' + ' ; '.join(m)}")
            print(f"\n== configuration retenue : {choix}")
        phrases = pd.DataFrame([{"configuration": l["configuration"], "id": i,
                                 "prediction": pr, "complete": c}
                                for l in lignes for i, pr, c in
                                zip(donnees["id"], l["predictions"], l["completes"])])
        phrases.to_csv("quantification_phrases.csv", index=False, encoding="utf-8-sig")
    else:
        seuil = lignes[0]["cer"] * (1 + TOLERANCE)
        inoffensifs = [l["configuration"] for l in lignes[1:1 + len(GROUPES)]
                       if l["cer"] <= seuil]
        print(f"\ngroupes inoffensifs (CER a moins de {100 * TOLERANCE:.0f} % du fp32) : "
              f"{inoffensifs or 'aucun'}")
        if len(inoffensifs) > 1:
            lignes.append(evaluer("ensemble : " + "+".join(inoffensifs), inoffensifs,
                                  par_groupe, tok, donnees))
            afficher(lignes[-1], lignes[0])

    sortie = ("quantification_final.csv" if a.final else
              "quantification_choix.csv" if a.choix else "quantification_reglage.csv")
    pd.DataFrame(lignes).drop(columns=["predictions", "completes"]).to_csv(sortie, index=False)
    print(f"\nresultats dans {sortie}")


if __name__ == "__main__":
    main()
