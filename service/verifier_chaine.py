"""Verifie la chaine complete lancee par docker compose : service, base, application.

A lancer sur la machine qui heberge la pile, par exemple juste avant une
demonstration. Les controles passent par HTTP et par la commande docker, comme
le ferait un utilisateur :

  - le service : modele et revision attendus, une phrase, un lot, les refus,
    le determinisme, la question tapee, la documentation OpenAPI ;
  - l'application : essayer, la file a valider, confirmer, corriger, le tableau
    de bord, les ressources locales ;
  - le registre : l'export pour le reentrainement, sans les phrases du test ;
  - les images : aucun jeton, aucun conteneur lance en administrateur ;
  - la panne : registre arrete, le service refuse de rendre une prediction (503).

Chaque controle affiche OK ou ECHEC, puis la latence est mesuree. Le registre de
la pile recoit des predictions de verification : lancer ce script sur une pile
d'essai (docker compose -p byt5-essai), pas sur un registre de production.

Usage, depuis la racine du depot, la pile demarree :
    python -m service.verifier_chaine --projet byt5-essai
"""

import argparse
import csv
import json
import re
import statistics
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from service.config import MODELE, REVISION

ARABE = range(0x0600, 0x06FF + 1)
# Un jeton Hugging Face, pas le nom du secret de construction (hf_token).
JETON = re.compile(r"hf_[A-Za-z0-9]{20,}")
PHRASE_CORRIGEE = "hadi jomla dyal tajriba f lmachrou3"
# Ajoute a la sortie du modele : la correction differe toujours de la sortie.
AJOUT = "زوينة"


def requete(url, donnees=None, formulaire=None, delai=180):
    """Envoie une requete ; rend (code, texte, adresse de redirection).

    Les redirections ne sont pas suivies : leur adresse fait partie du controle.
    """
    class SansRedirection(urllib.request.HTTPRedirectHandler):
        """Garde la reponse 303 au lieu de la suivre."""

        def redirect_request(self, *args, **kwargs):
            """Ne suit aucune redirection."""
            return None

    corps, entetes = None, {}
    if donnees is not None:
        corps, entetes = json.dumps(donnees).encode(), {"Content-Type": "application/json"}
    elif formulaire is not None:
        corps = urllib.parse.urlencode(formulaire).encode()
        entetes = {"Content-Type": "application/x-www-form-urlencoded"}
    ouvreur = urllib.request.build_opener(SansRedirection)
    try:
        with ouvreur.open(urllib.request.Request(url, data=corps, headers=entetes),
                          timeout=delai) as r:
            return r.status, r.read().decode("utf-8", "replace"), r.headers.get("Location")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace"), e.headers.get("Location")


def docker(*args, delai=600):
    """Lance une commande docker ; rend (code de sortie, sortie standard)."""
    r = subprocess.run(["docker", *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=delai)
    return r.returncode, (r.stdout + r.stderr).strip()


class Verification:
    """Les controles, leurs resultats et leur affichage."""

    def __init__(self, api, app, projet):
        """Adresses du service et de l'application, nom du projet docker compose."""
        self.api, self.app, self.projet = api.rstrip("/"), app.rstrip("/"), projet
        self.resultats = []

    def noter(self, nom, ok, detail=""):
        """Enregistre et affiche un controle."""
        self.resultats.append((nom, ok))
        print(f"{'OK    ' if ok else 'ECHEC '} {nom}{' : ' + detail if detail else ''}", flush=True)

    def normaliser(self, texte):
        """Une phrase au service : (code, reponse JSON ou texte)."""
        code, texte_rep, _ = requete(self.api + "/normaliser", {"texte": texte})
        try:
            return code, json.loads(texte_rep)
        except ValueError:
            return code, texte_rep

    def conteneur(self, service):
        """Nom du conteneur d'un service de la pile."""
        return f"{self.projet}-{service}-1"

    def attendre(self, delai=180):
        """Attend que le service reponde a /sante."""
        fin = time.monotonic() + delai
        while time.monotonic() < fin:
            try:
                if requete(self.api + "/sante", delai=5)[0] == 200:
                    return True
            except OSError:
                pass
            time.sleep(2)
        return False

    def service(self):
        """Controles du service du modele."""
        code, texte, _ = requete(self.api + "/sante")
        s = json.loads(texte) if code == 200 else {}
        self.noter("sante : modele, revision, int8, registre actif",
                   s.get("modele") == MODELE and s.get("revision") == REVISION
                   and s.get("variante") == "int8" and s.get("registre") is True,
                   f"{s.get('revision', '?')[:7]} {s.get('variante')} registre={s.get('registre')}")

        code, r = self.normaliser("chrit 3 tomobilat")
        ok = (code == 200 and isinstance(r.get("id"), int) and 0 <= r.get("confiance", -1) <= 1
              and any(ord(c) in ARABE for c in r.get("sortie", "")))
        self.noter("une phrase : sortie arabe, confiance dans [0,1], id du registre", ok,
                   f"{r.get('sortie')} ; confiance {r.get('confiance')} ; id {r.get('id')}" if ok else str(r)[:200])
        code2, r2 = self.normaliser("chrit 3 tomobilat")
        self.noter("determinisme : meme phrase, meme sortie",
                   code2 == 200 and r2.get("sortie") == r.get("sortie"))

        phrases = ["kanbghik bzaf", "chrit 3 tomobilat", "fin katskn?"]
        code, texte, _ = requete(self.api + "/normaliser/lot", {"textes": phrases})
        lot = json.loads(texte)["resultats"] if code == 200 else []
        self.noter("lot : un resultat par phrase, dans l'ordre",
                   [x["entree"] for x in lot] == phrases and all(isinstance(x["id"], int) for x in lot))
        seules = [self.normaliser(p)[1].get("sortie") for p in phrases]
        self.noter("lot : chaque sortie egale a celle de la phrase seule (int8 phrase par phrase)",
                   [x["sortie"] for x in lot] == seules)

        code, r = self.normaliser("wach nta labas?")
        self.noter("question tapee : le « ? » devient « ؟ »",
                   code == 200 and r.get("sortie", "").rstrip().endswith("؟"), r.get("sortie", ""))

        self.noter("refus d'une phrase vide (422)", self.normaliser("   ")[0] == 422)
        self.noter("refus d'une phrase de plus de 191 octets (422)",
                   self.normaliser("kanbghik bzaf " * 20)[0] == 422)
        self.noter("refus d'un lot de plus de 64 phrases (422)",
                   requete(self.api + "/normaliser/lot", {"textes": ["salam"] * 65})[0] == 422)
        code, texte, _ = requete(self.api + "/openapi.json")
        self.noter("documentation OpenAPI et Swagger",
                   code == 200 and "/normaliser/lot" in texte and requete(self.api + "/docs")[0] == 200)

    def application(self):
        """Controles de l'application web ; rend l'id de la phrase corrigee."""
        code, page, _ = requete(self.app + "/")
        self.noter("application : page d'essai, modele servi dans l'en-tete",
                   code == 200 and "Essayer" in page and REVISION[:7] in page)

        code, _, adresse = requete(self.app + "/essayer", formulaire={"texte": "kanbghik bzaf"})
        ident = int(adresse.split("=")[-1]) if code == 303 and adresse and "id=" in adresse else None
        page = requete(self.app + f"/?id={ident}")[1] if ident else ""
        self.noter("application : essayer une phrase, la transcription s'affiche",
                   ident is not None and "كنبغيك" in page, f"prediction {ident}")
        page = requete(self.app + f"/prediction/{ident}")[1] if ident else ""
        self.noter("application : la phrase essayee attend sa validation",
                   'class="pastille a_valider"' in page)

        sortie = json.loads(requete(self.api + "/normaliser", {"texte": "kanbghik bzaf"})[1])["sortie"]
        code, _, adresse = requete(self.app + f"/prediction/{ident}", formulaire={
            "decision": "confirmee", "texte": sortie, "validateur": "Verification", "depuis": "historique"})
        self.noter("application : confirmer une prediction",
                   code == 303 and f"/prediction/{ident}?depuis=historique" in requete(self.app + "/historique")[1])

        # Cette phrase n'est pas dans le jeu de test : l'export la retirerait sinon,
        # a juste titre. La correction ajoute un mot a la sortie du modele.
        code, r = self.normaliser(PHRASE_CORRIGEE)
        corrige = None
        if code == 200:
            code, _, _ = requete(self.app + f"/prediction/{r['id']}", formulaire={
                "decision": "corrigee", "texte": r["sortie"] + " " + AJOUT, "validateur": "Verification"})
            corrige = r["id"] if code == 303 else None
        page = requete(self.app + "/tableau-de-bord")[1]
        m = re.search(r'data-mesure="corrigee">(\d+)<', page)
        self.noter("application : corriger, puis compter au tableau de bord",
                   corrige is not None and m is not None and int(m.group(1)) >= 1,
                   f"{m.group(1) if m else '?'} corrigees au tableau de bord")
        code = requete(self.app + "/statique/polices/plex-arabic-400.woff2")[0]
        externes = [p for p in ("/", "/a-valider", "/historique", "/tableau-de-bord")
                    if "https://" in requete(self.app + p)[1]]
        self.noter("application : polices locales, aucune ressource externe",
                   code == 200 and not externes, ", ".join(externes))
        return corrige

    def export(self, corrige):
        """L'export pour le reentrainement : la correction y est, le test n'y est pas."""
        from huggingface_hub import hf_hub_download

        test = Path(hf_hub_download("sawti-nlp/darija-arabizi-corpus", "splits/test_real.csv",
                                    repo_type="dataset"))
        with open(test, encoding="utf-8-sig") as f:
            phrase_test = next(csv.DictReader(f))["transliteration"]
        code, r = self.normaliser(phrase_test)
        if code == 200:
            requete(self.app + f"/prediction/{r['id']}", formulaire={
                "decision": "corrigee", "texte": r["sortie"] + " ديال", "validateur": "Verification"})
        with tempfile.TemporaryDirectory() as dossier:
            (Path(dossier) / "test_real.csv").write_bytes(test.read_bytes())
            code_sortie, sortie = docker(
                "compose", "-p", self.projet, "run", "--rm", "--no-deps",
                "-v", f"{dossier}:/travail", "-w", "/travail", "validation",
                "python", "-m", "registre.exporter", "registre.csv", "--test", "test_real.csv")
            lignes = []
            if (Path(dossier) / "registre.csv").exists():
                with open(Path(dossier) / "registre.csv", encoding="utf-8-sig") as f:
                    lignes = list(csv.DictReader(f))
        textes = [x["transliteration"] for x in lignes]
        self.noter("export : la phrase corrigee est exportee",
                   code_sortie == 0 and PHRASE_CORRIGEE in textes, sortie[-200:] if code_sortie else "")
        self.noter("export : aucune phrase du jeu de test", phrase_test not in textes)

    def images(self):
        """Aucun jeton dans l'image du service, aucun conteneur en administrateur."""
        _, image = docker("inspect", "--format", "{{.Config.Image}}", self.conteneur("api"))
        _, env = docker("inspect", "--format", "{{json .Config.Env}}", image)
        _, historique = docker("history", "--no-trunc", "--format", "{{.CreatedBy}}", image)
        _, jetons = docker("run", "--rm", "--entrypoint", "sh", image, "-c",
                           "find / -xdev -path /proc -prune -o -name token -print 2>/dev/null")
        self.noter("image du service : aucun jeton (variables, historique, fichiers)",
                   "HF_TOKEN" not in env and not JETON.search(historique + env) and not jetons.strip(),
                   jetons.strip()[:200])
        noms = {s: docker("exec", self.conteneur(s), "whoami")[1] for s in ("api", "validation")}
        self.noter("conteneurs lances sans droits d'administrateur",
                   all(n and n != "root" for n in noms.values()), str(noms))

    def panne(self):
        """Registre arrete : le service refuse de rendre une prediction non enregistree."""
        docker("stop", self.conteneur("base"))
        code, _ = self.normaliser("salam")
        docker("start", self.conteneur("base"))
        time.sleep(8)
        repris = self.normaliser("salam")[0]
        self.noter("registre arrete : 503, puis reprise une fois la base redemarree",
                   code == 503 and repris == 200, f"{code} puis {repris}")

    def latence(self, n=20):
        """Latence d'une phrase a travers le service, en secondes."""
        phrases = ["wach nta labas", "kanbghik bzaf", "chrit 3 tomobilat", "fin katskn",
                   "mabghitch nmchi l lycee lyoum", "had lfilm zwin bzaf"]
        durees = []
        for i in range(n):
            debut = time.perf_counter()
            self.normaliser(phrases[i % len(phrases)] + ("" if i < len(phrases) else f" {i}"))
            durees.append(time.perf_counter() - debut)
        durees.sort()
        print(f"\nlatence sur {n} phrases, une a une : mediane {statistics.median(durees):.2f} s, "
              f"90e percentile {durees[int(0.9 * n) - 1]:.2f} s, max {durees[-1]:.2f} s")

    def bilan(self):
        """Affiche le bilan ; rend vrai si tout est passe."""
        echecs = [n for n, ok in self.resultats if not ok]
        print(f"\n{len(self.resultats) - len(echecs)} controles reussis sur {len(self.resultats)}")
        for n in echecs:
            print("  echec :", n)
        return not echecs


def main():
    """Lance tous les controles sur la pile demarree."""
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--projet", default="byt5-essai", help="nom du projet docker compose")
    p.add_argument("--api", default="http://127.0.0.1:8000")
    p.add_argument("--app", default="http://127.0.0.1:8001")
    a = p.parse_args()
    v = Verification(a.api, a.app, a.projet)
    if not v.attendre():
        raise SystemExit("le service ne repond pas sur /sante")
    v.service()
    corrige = v.application()
    v.export(corrige)
    v.images()
    v.panne()
    v.latence()
    raise SystemExit(0 if v.bilan() else 1)


if __name__ == "__main__":
    main()
