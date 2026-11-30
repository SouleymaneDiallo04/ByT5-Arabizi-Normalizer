"""Fine-tuning de ByT5 pour la normalisation arabizi vers ecriture arabe.

L'entree est la colonne transliteration, la cible la colonne darija_norm, c'est
a dire la cible ramenee a la convention retenue. Le modele est selectionne sur
dev.csv par arret precoce, puis applique a test_real.csv. Les predictions sont
ecrites au format attendu par evaluate.py, de sorte que le modele et la baseline
soient mesures par la meme commande.

Ce script demande un GPU. Sur processeur seul, une epoque sur 186 861 paires
depasse la journee : le decodage est autoregressif et travaille a l'octet.

Les fichiers de paires sont lus dans le repertoire courant, et a defaut
telecharges depuis le depot Hugging Face du projet : sur Kaggle ou Colab il n'y
a donc rien a deposer a la main, mais le depot etant prive il faut y avoir
ouvert une session (huggingface-cli login, ou le secret HF_TOKEN).

Usage :
    python -m modele.train_byt5 2000    essai rapide, valide l'enchainement en minutes
    python -m modele.train_byt5         entrainement complet
"""

import os

# A regler avant que l'allocateur CUDA ne s'initialise. L'echec constate
# reservait 1,93 Go sans pouvoir les attribuer, pour une demande de 64 Mo :
# c'est de la fragmentation, et les segments extensibles la reduisent.
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

import random
import sys

import pandas as pd
import torch
from huggingface_hub import hf_hub_download
from torch.utils.data import Dataset, Sampler
from transformers import (AutoTokenizer, AutoModelForSeq2SeqLM,
                          DataCollatorForSeq2Seq, EarlyStoppingCallback,
                          Seq2SeqTrainer, Seq2SeqTrainingArguments,
                          set_seed)

MODELE = "google/byt5-small"
DEV, TEST = "dev.csv", "test_real.csv"
DEPOT = "sawti-nlp/darija-arabizi-corpus"

# Deux variables d'environnement, et deux seulement, pour rendre une experience
# comparable a la precedente sans toucher au code :
#
#   TRAIN_CSV  le fichier de paires, par exemple train_augmente.csv
#   MAX_PAS    un nombre de pas d'optimisation fixe, qui prime sur les epoques
#
# MAX_PAS existe pour comparer a budget de calcul constant. Trois epoques sur
# 186 861 paires font 8 760 pas ; relancer sur un corpus augmente avec le meme
# nombre de pas garantit que chaque phrase arabe est vue autant de fois, et que
# la seule variable qui change est le nombre de graphies par phrase. Comparer a
# nombre d'epoques egal melangerait l'effet de la variation et celui de la duree.
TRAIN = os.environ.get("TRAIN_CSV", "train.csv")
MAX_PAS = int(os.environ.get("MAX_PAS", 0))
SORTIE_MODELE = os.environ.get("SORTIE_MODELE", "byt5-arabizi")
SORTIE_PREDICTIONS = os.environ.get("SORTIE_PREDICTIONS", "byt5_predictions.csv")

# Grouper les lots par longueur. Le remplissage dynamique aligne chaque lot sur
# sa phrase la plus longue ; tirer au hasard dans un corpus qui melange nos
# phrases de 21 octets et celles de 91 de nilechat fait calculer l'essentiel du
# lot sur du remplissage. Le run du melange a tourne a 4,31 s par pas, contre
# 3,14 pour le corpus d'origine, et a frole la limite de session.
#
# Desactive par defaut pour que les runs anterieurs restent rejouables a
# l'identique : grouper change l'ordre de presentation des exemples, donc la
# trajectoire d'optimisation, meme si le modele voit exactement les memes.
GROUPER_LONGUEUR = os.environ.get("GROUPER_LONGUEUR", "0") == "1"

# Essai de vitesse : quelques pas, ni evaluation, ni sauvegarde, ni prediction,
# puis la duree par pas. Il sert a choisir une configuration avant d'engager
# dix heures de calcul. Avec GROUPER_LONGUEUR, transformers place le lot le plus
# long en tete : si le premier pas passe sans manque de memoire, le run complet
# passera aussi, et l'essai le prouve en quelques secondes.
ESSAI_VITESSE = int(os.environ.get("ESSAI_VITESSE", 0))

# Continuer depuis les poids d'un modele deja affine (un dossier checkpoint-N
# ou un modele sauvegarde), avec un optimiseur neuf. MAX_PAS compte alors les
# seuls nouveaux pas.
#
# Pourquoi pas la reprise complete du Trainer, etat de l'optimiseur compris.
# Elle a ete essayee le 20 novembre sur le melange 3 : les poids se rechargeaient
# bien, mais Adam fusionne refusait le premier pas, ses moments n'ayant plus le
# type ou l'appareil des parametres, apres un rechargement qui signalait les
# plongements de l'encodeur et du decodeur manquants. Repartir des poids evite
# cette machinerie, et Adam reconstruit ses moments pendant l'echauffement.
#
# C'est un nouveau cycle de taux d'apprentissage et non un run plus long d'un
# seul tenant, et il faut le lire ainsi. Le taux par defaut, 1e-4, est le tiers
# du taux d'origine : celui auquel la reprise l'aurait fait remonter pour
# prolonger 15 000 pas jusqu'a 22 500.
CONTINUER = os.environ.get("CONTINUER")
TAUX_CONTINUATION = float(os.environ.get("TAUX", 1e-4))
ECHAUFFEMENT_CONTINUATION = 0.05
# Au-dela, les poids charges sont faux : le melange 3 finissait a 0,1155, et un
# modele aux plongements reinitialises depasse largement 1.
SEUIL_DEPART = 1.0

# Longueurs fixees sur la distribution reelle des octets du corpus : l'entree
# ne depasse jamais 178 octets, la cible 280. Ces valeurs couvrent donc 100 %
# des paires sans troncature, en gaspillant le moins de remplissage possible.
MAX_SOURCE = 192
MAX_CIBLE = 288

# 42 par defaut, la graine de tous les entrainements jusqu'au 30 novembre 2026.
# La changer mesure la variation d'un entrainement a l'autre : elle change
# l'ordre des exemples, et donc, quand MAX_PAS ne couvre qu'une partie du
# fichier, lesquels sont vus. Le contenu du fichier ne change pas.
GRAINE = int(os.environ.get("GRAINE", 42))
EPOQUES = 3
# Le lot par carte et l'accumulation sont reglables, le produit des deux fois
# le nombre de cartes devant rester constant pour que le protocole tienne : un
# lot effectif de 64 fait de 8 760 pas exactement 560 640 passages.
#
# Pourquoi ils le sont devenus. Un corpus de phrases longues sature la memoire
# la ou le corpus d'origine passait : nilechat fait 91 octets en mediane contre
# 21 pour doda_synthetic, et le remplissage dynamique aligne chaque lot sur sa
# phrase la plus longue. C'est la longueur qui sature, pas le volume. Diviser
# le lot par carte par deux et doubler l'accumulation halve les activations
# sans rien changer a ce que le modele voit.
TAILLE_LOT = int(os.environ.get("TAILLE_LOT", 16))
PAS_ACCUMULATION = int(os.environ.get("PAS_ACCUMULATION", 2))
TAUX_APPRENTISSAGE = 3e-4
PATIENCE = 2
# Decodage glouton : PO-06 doit etre arbitre sur mesure reelle, et la recherche
# en faisceau multiplie une latence deja contrainte par le decodage a l'octet.
FAISCEAUX = 1


class Corpus(Dataset):
    """Paires arabizi vers arabe, encodees en octets pour ByT5."""

    def __init__(self, donnees, tokenizer):
        """Garde les paires en texte ; chacune est convertie en jetons a la demande."""
        self.entrees = donnees["transliteration"].astype(str).tolist()
        self.cibles = donnees["darija_norm"].astype(str).tolist()
        self.tokenizer = tokenizer
        # ByT5 code un octet par jeton : la longueur en octets est la longueur
        # en jetons, et se calcule sans tokeniser 560 000 phrases au demarrage.
        self.longueurs = [min(len(a.encode()), MAX_SOURCE) + min(len(b.encode()), MAX_CIBLE)
                          for a, b in zip(self.entrees, self.cibles)]

    def __len__(self):
        """Nombre de paires."""
        return len(self.entrees)

    def __getitem__(self, i):
        """Jetons de l'entree et de la cible i, coupes aux longueurs maximales."""
        encode = self.tokenizer(self.entrees[i], max_length=MAX_SOURCE,
                                truncation=True)
        encode["labels"] = self.tokenizer(self.cibles[i], max_length=MAX_CIBLE,
                                          truncation=True)["input_ids"]
        return encode


class ParLongueur(Sampler):
    """Tire les exemples par lots de longueurs voisines.

    Ecrit ici plutot qu'emprunte a transformers : l'argument group_by_length a
    disparu de la version installee sur Kaggle, et deviner son remplacant
    aurait lie le protocole a une version. Ce tirage ne depend de rien.

    Le principe est celui de transformers. On melange, on decoupe en blocs de
    cinquante lots, on trie chaque bloc par longueur et on le recoupe en lots :
    chaque lot reunit des phrases semblables, ce qui supprime l'essentiel du
    remplissage, tandis que le melange initial garde de l'alea entre les blocs.
    L'ordre des lots est ensuite remelange.

    Le lot le plus long est place en tete. C'est le pire cas pour la memoire :
    s'il passe au premier pas, le run entier passera, et un manque de memoire se
    declare en secondes plutot qu'au bout de six heures.
    """

    BLOCS = 50

    def __init__(self, longueurs, taille_lot, graine):
        """Recoit la longueur de chaque paire, la taille des lots et la graine du tirage."""
        self.longueurs = longueurs
        self.taille_lot = taille_lot
        self.graine = graine
        self.passages = 0

    def __len__(self):
        """Nombre de paires tirees par passage."""
        return len(self.longueurs)

    def __iter__(self):
        """Rend les indices d'un passage, les paires de longueur proche dans le meme lot."""
        if self.passages == 0:
            print(f"tirage par longueur actif : lots de {self.taille_lot}")
        # Une graine par passage : chaque epoque tire un ordre different, mais
        # deux runs identiques tirent les memes, ce qu'exige ENF-04.
        alea = random.Random(self.graine + self.passages)
        self.passages += 1
        ordre = list(range(len(self.longueurs)))
        alea.shuffle(ordre)
        bloc = self.taille_lot * self.BLOCS
        lots = []
        for debut in range(0, len(ordre), bloc):
            trie = sorted(ordre[debut:debut + bloc], key=lambda i: -self.longueurs[i])
            lots.extend(trie[k:k + self.taille_lot]
                        for k in range(0, len(trie), self.taille_lot))
        pire = max(range(len(lots)), key=lambda b: self.longueurs[lots[b][0]])
        lots[0], lots[pire] = lots[pire], lots[0]
        suite = list(range(1, len(lots)))
        alea.shuffle(suite)
        for b in [0] + suite:
            yield from lots[b]


class Entraineur(Seq2SeqTrainer):
    """Seq2SeqTrainer qui accepte un tirage par longueur.

    La surcharge prend ses arguments en vrac parce que la signature de
    _get_train_sampler a change d'une version a l'autre de transformers. Si une
    version future ne l'appelait plus, le tirage par longueur serait ignore sans
    erreur : le message imprime au premier tirage est la pour le reveler.
    """

    def __init__(self, *args, longueurs=None, **kwargs):
        """Ajoute au Trainer les longueurs des paires ; None garde son tirage habituel."""
        super().__init__(*args, **kwargs)
        self._longueurs = longueurs

    def _get_train_sampler(self, *args, **kwargs):
        """Tirage par longueur si les longueurs sont connues, sinon celui du Trainer."""
        if self._longueurs is None:
            return super()._get_train_sampler(*args, **kwargs)
        return ParLongueur(self._longueurs, self.args.train_batch_size, self.args.seed)


def charger(chemin, echantillon=None):
    """Lit un fichier de paires, eventuellement reduit pour un essai rapide.

    Le fichier est cherche dans le repertoire courant, puis sur le depot Hugging
    Face du projet. Cela evite tout depot manuel sur une machine jetable comme
    Kaggle ou Colab.
    """
    try:
        d = pd.read_csv(chemin)
    except FileNotFoundError:
        d = pd.read_csv(hf_hub_download(DEPOT, f"splits/{chemin}",
                                        repo_type="dataset"))
    return d.head(echantillon) if echantillon else d


if __name__ == "__main__":
    echantillon = int(sys.argv[1]) if len(sys.argv) > 1 else None
    if torch.cuda.is_available():
        # torch.cuda.is_bf16_supported() accepte l'emulation par defaut et
        # repond True sur un T4, qui n'a pourtant aucune unite bf16 : le calcul
        # retombe alors sur des chemins lents. La capacite de calcul tranche
        # sans ambiguite, bf16 n'arrivant qu'avec Ampere (8.0).
        majeure, mineure = torch.cuda.get_device_capability()
        PRECISION = "bf16" if majeure >= 8 else "fp16"
        print(f"GPU : {torch.cuda.get_device_name(0)} "
              f"(capacite {majeure}.{mineure}), precision {PRECISION}")
    else:
        PRECISION = "non"
        print("ATTENTION : aucun GPU detecte, l'entrainement sera inexploitable.")

    set_seed(GRAINE)
    tokenizer = AutoTokenizer.from_pretrained(MODELE)
    if CONTINUER:
        if not MAX_PAS:
            raise SystemExit("CONTINUER demande MAX_PAS, le nombre de nouveaux pas.")
        print(f"continuation depuis {CONTINUER} : {MAX_PAS} nouveaux pas, taux "
              f"{TAUX_CONTINUATION:g}, echauffement {ECHAUFFEMENT_CONTINUATION:.0%}")
        # Le modele est construit depuis son propre dossier, avec sa propre
        # configuration. Partir de google/byt5-small appliquerait la sienne,
        # tie_word_embeddings=False, sous laquelle transformers 5 ne relie plus
        # les plongements de l'encodeur et du decodeur a la matrice partagee :
        # ils seraient reinitialises au hasard (journal, 15 novembre).
        modele = AutoModelForSeq2SeqLM.from_pretrained(CONTINUER)
    else:
        modele = AutoModelForSeq2SeqLM.from_pretrained(MODELE)

    train = charger(TRAIN, echantillon)
    dev = charger(DEV, echantillon and max(echantillon // 10, 1))
    test = charger(TEST)
    print(f"{TRAIN} : {len(train)} paires d'entrainement, {len(dev)} de "
          f"validation, {len(test)} de test")

    # A pas fixe, le rythme d'evaluation est cale sur le tiers du parcours, pour
    # rendre trois points de controle comme le font trois epoques : l'arret
    # precoce et la selection du meilleur modele restent alors comparables.
    # Le lot effectif est ce qui rend deux experiences comparables, et il doit
    # donc etre lisible dans le journal et non deduit des constantes.
    cartes = max(torch.cuda.device_count(), 1)
    effectif = TAILLE_LOT * PAS_ACCUMULATION * cartes
    print(f"lot effectif : {TAILLE_LOT} par carte x {PAS_ACCUMULATION} "
          f"d'accumulation x {cartes} carte(s) = {effectif}")
    if MAX_PAS:
        print(f"soit {MAX_PAS * effectif} passages pour {MAX_PAS} pas")
    print(f"lots groupes par longueur : {'oui' if GROUPER_LONGUEUR else 'non'}")
    print(f"graine : {GRAINE + 1 if CONTINUER else GRAINE}")

    RYTHME = "steps" if MAX_PAS else "epoch"
    if ESSAI_VITESSE:
        RYTHME = "no"
        cadence = dict(max_steps=ESSAI_VITESSE, save_strategy="no")
        print(f"ESSAI DE VITESSE : {ESSAI_VITESSE} pas, sans evaluation ni "
              f"sauvegarde")
    elif MAX_PAS:
        controle = max(MAX_PAS // 3, 1)
        cadence = dict(max_steps=MAX_PAS, save_strategy="steps",
                       save_steps=controle, eval_steps=controle)
        print(f"budget fixe a {MAX_PAS} pas, controle tous les {controle}")
    else:
        cadence = dict(num_train_epochs=EPOQUES, save_strategy="epoch")

    reglages = dict(
        output_dir=SORTIE_MODELE,
        # En continuation, une graine decalee : la meme rejouerait les lots dans
        # l'ordre exact du premier passage sur le meme fichier.
        seed=GRAINE + 1 if CONTINUER else GRAINE,
        data_seed=GRAINE + 1 if CONTINUER else GRAINE,
        per_device_train_batch_size=TAILLE_LOT,
        per_device_eval_batch_size=TAILLE_LOT,
        gradient_accumulation_steps=PAS_ACCUMULATION,
        learning_rate=TAUX_CONTINUATION if CONTINUER else TAUX_APPRENTISSAGE,
        warmup_steps=int(MAX_PAS * ECHAUFFEMENT_CONTINUATION) if CONTINUER else 0,
        load_best_model_at_end=not ESSAI_VITESSE,
        **cadence,
        metric_for_best_model="eval_loss",
        greater_is_better=False,
        save_total_limit=2,
        logging_steps=200,
        # Le T4 de Colab et de Kaggle est en architecture Turing : il ne gere
        # pas bf16, seulement fp16. Choisir selon la carte et non en aveugle.
        bf16=PRECISION == "bf16",
        fp16=PRECISION == "fp16",
        report_to=[],
    )
    # transformers a renomme evaluation_strategy en eval_strategy ; accepter les
    # deux evite un echec de lancement sur une version plus ancienne.
    try:
        arguments = Seq2SeqTrainingArguments(eval_strategy=RYTHME, **reglages)
    except TypeError as erreur:
        # Seul le renommage d'evaluation_strategy justifie un second essai.
        # Toute autre erreur doit remonter telle quelle : la rattraper ici l'a
        # deja masquee une fois, en remplacant un argument inconnu par un
        # message trompeur sur un autre.
        if "eval_strategy" not in str(erreur):
            raise
        arguments = Seq2SeqTrainingArguments(evaluation_strategy=RYTHME, **reglages)

    corpus_train = Corpus(train, tokenizer)
    entraineur = Entraineur(
        longueurs=corpus_train.longueurs if GROUPER_LONGUEUR else None,
        model=modele,
        args=arguments,
        train_dataset=corpus_train,
        eval_dataset=Corpus(dev, tokenizer),
        data_collator=DataCollatorForSeq2Seq(tokenizer, model=modele),
        # L'arret precoce exige une evaluation, que l'essai de vitesse supprime.
        callbacks=([] if ESSAI_VITESSE else
                   [EarlyStoppingCallback(early_stopping_patience=PATIENCE)]),
    )
    if CONTINUER:
        # Verifier les poids avant d'engager des heures de calcul : une perte de
        # validation retrouvee prouve que le modele charge est bien celui qu'on
        # croit, et pas un modele aux plongements reinitialises.
        perte = entraineur.evaluate()["eval_loss"]
        print(f"perte de validation au depart : {perte:.4f}")
        if perte > SEUIL_DEPART:
            raise SystemExit(f"Perte {perte:.4f} au-dela de {SEUIL_DEPART} : les "
                             f"poids charges sont faux. Rien n'est entraine.")
    resultat = entraineur.train()
    if ESSAI_VITESSE:
        # La moyenne inclut la mise en route des premiers pas, plus lents. Elle
        # surestime donc un peu le regime de croisiere, ce qui est le bon sens
        # pour planifier : on prevoit large plutot que de manquer la limite.
        total = resultat.metrics["train_runtime"]
        par_pas = total / ESSAI_VITESSE
        print(f"\n{ESSAI_VITESSE} pas en {total:.0f} s, soit {par_pas:.2f} s par pas "
              f"en moyenne, mise en route comprise")
        for pas in (8760, 11680, 13140, 17520):
            print(f"  {pas:>6} pas  ->  {pas * par_pas / 3600:5.1f} h")
        print("Rien n'a ete sauvegarde.")
        raise SystemExit
    entraineur.save_model(SORTIE_MODELE)
    tokenizer.save_pretrained(SORTIE_MODELE)

    # Predictions sur le jeu de test, au format attendu par evaluate.py
    modele.eval()
    appareil = modele.device
    predictions = []
    for depart in range(0, len(test), TAILLE_LOT):
        lot = test["transliteration"].astype(str).iloc[depart:depart + TAILLE_LOT].tolist()
        entrees = tokenizer(lot, return_tensors="pt", padding=True,
                            truncation=True, max_length=MAX_SOURCE).to(appareil)
        with torch.no_grad():
            sorties = modele.generate(**entrees, max_length=MAX_CIBLE,
                                      num_beams=FAISCEAUX)
        predictions.extend(tokenizer.batch_decode(sorties, skip_special_tokens=True))

    resultat = test[["id", "transliteration", "darija", "darija_norm",
                     "topic", "annotator_dialect", "mot_isole"]].copy()
    resultat["prediction"] = predictions
    resultat.to_csv(SORTIE_PREDICTIONS, index=False, encoding="utf-8-sig")
    print(f"{len(resultat)} predictions enregistrees dans {SORTIE_PREDICTIONS}")
    print(f"mesurer avec : python -m evaluation.evaluate {SORTIE_PREDICTIONS}")
