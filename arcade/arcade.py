#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Musse-Zik Arcade : lecteur de musique façon jeu d'arcade, pour la borne RetroPie.
# Écran coupé verticalement : piste A (joueur A, manette 1) à gauche, piste B (joueur B, manette 2) à droite.
# Solo : on choisit un morceau, puis le suivant pendant le décompte.
# À deux (« relais ») : celui qui n'a pas mis le morceau en cours doit préparer le suivant.
# Pas de suivant à la fin du morceau : silence, GAME OVER.
# Compatible Python 3.7 / pygame 1.9 (Raspbian 10 de la borne) et pygame 2 (PC de développement).
import argparse
import atexit
import hashlib
import json
import os
import random
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame  # noqa: E402

VERSION = "1.4.0"
ICI = os.path.dirname(os.path.abspath(__file__))

# Surface de travail : la résolution de la borne (5:4). Ailleurs, l'image est mise à l'échelle.
L, H = 1280, 1024
LARG_PANNEAU = L // 2
HAUT_BANDEAU = 210
HAUT_ENTETE = 60
COLONNES = 3
CELLULE_H = 232
LARG_ALPHABET = 34
LETTRES = "#ABCDEFGHIJKLMNOPQRSTUVWXYZ"
TAILLE_VIGNETTE = 180
HAUT_LIGNE = 52
REPETITION_DELAI, REPETITION_PAS = 0.35, 0.09
PAS_VOLUME = 5
ENSEMBLE = 0.5                  # écart maximal entre les deux boutons latéraux, en secondes

EXT_AUDIO = (".mp3", ".flac", ".ogg", ".oga", ".m4a", ".aac", ".wav", ".opus", ".wma", ".aif", ".aiff")
EXT_IMAGE = (".jpg", ".jpeg", ".png")
NOMS_POCHETTE = ("cover", "folder", "front", "album", "pochette")

COUL = {
    "fond": (16, 16, 20), "panneau": (28, 28, 34), "champ": (44, 44, 54), "texte": (236, 236, 240),
    "doux": (140, 140, 155), "alerte": (235, 75, 80), "A": (45, 125, 255), "B": (230, 40, 55),
}
POLICES = {
    False: ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"],
    True: ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
}

CONFIG_DEFAUT = {
    "musique": os.path.expanduser("~/RetroPie/musique"),
    "plein_ecran": False,
    "cache": os.path.expanduser("~/.cache/musse-zik-arcade"),
    # Numéro de manette (ordre de détection) de chaque joueur.
    "manettes": {"A": 0, "B": 1},
    "telecommande": 8080,       # port ouvert à la télécommande de la tablette (0 : aucun)
    # Numéros des boutons (Xin-Mo de la borne : rangée du haut 0 1 2, rangée du bas 3 4 5).
    "boutons": {"choisir": 0, "ouvrir": 3, "remonter": 5, "select": 8, "start": 9,
                "precedent": 1, "suivant": 2, "pause": 4},      # ces trois-là : mode Solo seulement
}

# Pupitre de la borne, relevé sur photo : centre de chaque bouton (par numéro) par rapport au joystick.
PLAN_BOUTONS = {0: (205, -56), 1: (300, -99), 2: (400, -77), 3: (216, 50), 4: (311, 5), 5: (414, 15)}
PUPITRE, PETIT_PUPITRE = (420, 217), (275, 142)      # schéma des commandes : écrans d'accueil, bandeau
LIBELLES = {"choisir": "Choisir", "ouvrir": "Ouvrir", "remonter": "Remonter"}

DIRECTIONS = {"haut": (0, -1), "bas": (0, 1), "gauche": (-1, 0), "droite": (1, 0)}


def autre(joueur):
    return "B" if joueur == "A" else "A"


def lire_config(fichier=None):
    c = json.loads(json.dumps(CONFIG_DEFAUT))
    f = fichier or os.environ.get("MZA_CONFIG") or os.path.join(ICI, "arcade.json")
    if os.path.exists(f):
        with open(f, encoding="utf-8") as fh:
            perso = json.load(fh)
        for k, v in perso.items():
            if isinstance(v, dict) and isinstance(c.get(k), dict):
                c[k].update(v)
            else:
                c[k] = v
    for k in ("musique", "cache"):
        c[k] = os.path.expanduser(c[k])
    return c


def cle_tri(nom):
    """Ordre alphabétique : majuscules, accents et articles ignorés."""
    n = unicodedata.normalize("NFD", nom.lower().replace("œ", "oe").replace("æ", "ae"))
    n = "".join(c for c in n if not unicodedata.combining(c))
    for article in ("the ", "les ", "le ", "la ", "l'", "l’"):
        if n.startswith(article):
            return n[len(article):]
    return n


def duree_texte(s):
    s = max(0, int(s + 0.5))
    return "%d:%02d" % (s // 60, s % 60)


# ---------------------------------------------------------------- Bibliothèque (dossiers de musique)
def lettre_de(nom):
    """Lettre de l'alphabet sous laquelle un dossier est rangé (« # » : chiffres et autres signes)."""
    c = cle_tri(nom)[:1].upper()
    return c if c and c in LETTRES else "#"


class Bibliotheque:
    """Liste les dossiers (gardés en mémoire : le partage du NAS est lent)."""

    def __init__(self, racine):
        self.racine = racine.rstrip("/") or "/"
        self.cache = {}
        self.verrou = threading.Lock()

    def lister(self, chemin):
        with self.verrou:
            r = self.cache.get(chemin)
        if r is not None:
            return r
        dossiers, morceaux, images = [], [], []
        for e in os.scandir(chemin):
            n = e.name
            if n.startswith((".", "@", "#")):
                continue
            try:
                est_dossier = e.is_dir()
            except OSError:
                continue
            if est_dossier:
                dossiers.append(n)
            else:
                ext = os.path.splitext(n)[1].lower()
                if ext in EXT_AUDIO:
                    morceaux.append(n)
                elif ext in EXT_IMAGE:
                    images.append(n)
        dossiers.sort(key=cle_tri)
        morceaux.sort(key=str.lower)
        images.sort(key=str.lower)
        r = {"d": dossiers, "m": morceaux, "i": images}
        with self.verrou:
            self.cache[chemin] = r
        return r


# ---------------------------------------------------------------- Vignettes (pochettes réduites, gardées sur disque)
def recadrer(img, taille):
    w, h = img.get_size()
    c = min(w, h)
    img = img.subsurface(((w - c) // 2, (h - c) // 2, c, c))
    try:
        return pygame.transform.smoothscale(img, (taille, taille))
    except ValueError:      # image 8 bits : pas de lissage possible
        return pygame.transform.scale(img, (taille, taille))


class Vignettes:
    """Fabrique les vignettes en arrière-plan (2 à la fois, les plus récentes demandes d'abord)."""

    def __init__(self, biblio, dossier_cache):
        self.biblio = biblio
        self.dossier = os.path.join(dossier_cache, "vignettes")
        os.makedirs(self.dossier, exist_ok=True)
        self.brutes = {}        # chemin -> Surface non convertie, ou False si aucune image
        self.pretes = {}        # chemin -> Surface convertie pour l'écran
        self.demandes = []
        self.en_attente = set()
        self.cond = threading.Condition()
        for _ in range(2):
            threading.Thread(target=self._travail, daemon=True).start()

    def obtenir(self, chemin):
        s = self.pretes.get(chemin)
        if s is not None:
            return s
        b = self.brutes.get(chemin)
        if b is False:
            return None
        if b is not None:
            s = b.convert()
            self.pretes[chemin] = s
            return s
        self.demander(chemin)
        return None

    def demander(self, chemin):
        with self.cond:
            if chemin in self.en_attente or chemin in self.brutes:
                return
            self.en_attente.add(chemin)
            self.demandes.append(chemin)
            if len(self.demandes) > 60:          # demandes trop anciennes (on a défilé plus loin)
                self.en_attente.discard(self.demandes.pop(0))
            self.cond.notify()

    def _travail(self):
        while True:
            with self.cond:
                while not self.demandes:
                    self.cond.wait()
                chemin = self.demandes.pop()
            try:
                s = self._fabriquer(chemin)
            except Exception:
                s = None
            self.brutes[chemin] = s if s is not None else False
            with self.cond:
                self.en_attente.discard(chemin)

    def _cle(self, chemin):
        # Clé = chemin relatif à la musique : les vignettes faites sur un autre ordinateur restent valables.
        rel = os.path.relpath(chemin, self.biblio.racine)
        return os.path.join(self.dossier, hashlib.md5(rel.encode("utf-8", "surrogateescape")).hexdigest())

    def _fabriquer(self, chemin):
        cle = self._cle(chemin)
        if os.path.exists(cle + ".jpg"):
            return pygame.image.load(cle + ".jpg")
        if os.path.exists(cle + ".aucune"):
            return None
        source = self._trouver_image(chemin)
        if not source:
            open(cle + ".aucune", "w").close()
            return None
        s = recadrer(pygame.image.load(source), TAILLE_VIGNETTE)
        pygame.image.save(s, cle + ".jpg")
        return s

    def _trouver_image(self, chemin, profondeur=0):
        l = self.biblio.lister(chemin)
        if l["i"]:
            for n in l["i"]:
                if os.path.splitext(n)[0].lower() in NOMS_POCHETTE:
                    return os.path.join(chemin, n)
            return os.path.join(chemin, l["i"][0])
        if profondeur < 1:
            for d in l["d"][:3]:
                r = self._trouver_image(os.path.join(chemin, d), profondeur + 1)
                if r:
                    return r
        return None


# ---------------------------------------------------------------- Lecture du son
class Morceau:
    def __init__(self, chemin, joueur):
        self.chemin = chemin
        self.joueur = joueur            # "A" ou "B"
        self.titre = os.path.splitext(os.path.basename(chemin))[0]
        self.dossier = os.path.basename(os.path.dirname(chemin))
        self.duree = None
        threading.Thread(target=self._sonder, daemon=True).start()

    def _sonder(self):
        if not shutil.which("ffprobe"):
            return
        try:
            r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                self.chemin], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=60)
            self.duree = float(r.stdout.strip())
        except (ValueError, OSError, subprocess.SubprocessError):
            pass


class Lecteur:
    """Joue un fichier avec mpv (ou ffplay à défaut) dans un processus à part."""

    def __init__(self):
        if shutil.which("mpv"):
            self.commande = ["mpv", "--no-video", "--really-quiet", "--no-terminal"]
        elif shutil.which("ffplay"):
            self.commande = ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"]
        else:
            self.commande = None
        self.proc = None
        self.debut = 0.0
        self.volume, self.muet = 100, False
        self.a_regler = False           # volume pas encore transmis à mpv (il vient de démarrer)
        dossier = tempfile.mkdtemp(prefix="musse-zik-")
        atexit.register(shutil.rmtree, dossier, True)
        self.adresse = os.path.join(dossier, "mpv")

    def jouer(self, chemin):
        self.arreter()
        if not self.commande:
            return False
        if self.commande[0] == "mpv":
            son = ["--input-ipc-server=" + self.adresse, "--volume=%d" % self.volume]
        else:
            son = ["-volume", str(self.volume)]     # ffplay : pas de réglage en cours de lecture
        self.a_regler = False
        self.proc = subprocess.Popen(self.commande + son + [chemin], stdin=subprocess.DEVNULL,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.debut = time.monotonic()
        return True

    def regler_son(self, volume, muet=False):
        self.volume, self.muet = volume, muet
        self.a_regler = bool(self.commande and self.commande[0] == "mpv")
        self.transmettre()

    def transmettre(self):
        """Envoie le volume au mpv en cours ; réessayé à l'image suivante s'il n'écoute pas encore."""
        if not self.a_regler or not self.proc:
            return
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            s.settimeout(0.05)
            s.connect(self.adresse)
            s.sendall((json.dumps({"command": ["set_property", "volume", self.volume]}) + "\n").encode("ascii"))
            self.a_regler = False
        except OSError:
            pass
        finally:
            s.close()

    def fini(self):
        return self.proc is not None and self.proc.poll() is not None

    def ecoule(self):
        return time.monotonic() - self.debut if self.proc else 0.0

    def arreter(self):
        p, self.proc = self.proc, None
        if p and p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=2)
            except subprocess.TimeoutExpired:
                p.kill()


# ---------------------------------------------------------------- Panneau d'un joueur (moitié d'écran)
class Entree:
    __slots__ = ("type", "nom", "chemin")

    def __init__(self, type_, nom, chemin):
        self.type, self.nom, self.chemin = type_, nom, chemin


class Panneau:
    colonnes = COLONNES

    def __init__(self, app, cote):
        self.app = app
        self.cote = cote
        self.x = 0 if cote == "A" else LARG_PANNEAU
        self.pile = []
        self.chemin = None
        self.entrees = []
        self.sel = 0
        self.defil = 0
        self.mode = "grille"
        self.lettres = set()            # lettres présentes ; vide : dossier trop court pour l'alphabet
        self.chargement = False
        self.erreur = None
        self.numero = 0

    def aller(self, chemin, sel=0):
        self.chemin = chemin
        self.entrees = []
        self.sel = sel
        self.defil = 0
        self.chargement = True
        self.erreur = None
        self.numero += 1
        numero = self.numero

        def charger():
            try:
                l = self.app.biblio.lister(chemin)
                entrees = self.entrees_de(chemin, l)
                mode, erreur = ("liste" if l["m"] else "grille"), None
            except OSError as e:
                entrees, mode, erreur = [], "liste", "Dossier illisible : %s" % (e.strerror or e)
            if numero != self.numero:
                return
            dossiers = [e.nom for e in entrees if e.type == "d"]
            self.lettres = set(map(lettre_de, dossiers)) if mode == "grille" and len(dossiers) >= 15 else set()
            self.entrees, self.mode, self.erreur = entrees, mode, erreur
            self.sel = min(self.sel, max(0, len(entrees) - 1))
            self.chargement = False

        threading.Thread(target=charger, daemon=True).start()

    def entrees_de(self, chemin, l):
        return ([Entree("d", n, os.path.join(chemin, n)) for n in l["d"]] +
                [Entree("m", n, os.path.join(chemin, n)) for n in l["m"]])

    def courante(self):
        return self.entrees[self.sel] if 0 <= self.sel < len(self.entrees) else None

    def deplacer(self, dx, dy):
        n = len(self.entrees)
        if not n:
            if dx < 0:
                self.remonter()
            return
        if self.mode == "grille":
            self.sel = max(0, min(n - 1, self.sel + dx + dy * self.colonnes))
        elif dy:
            self.sel = max(0, min(n - 1, self.sel + dy))
        elif dx < 0:
            self.remonter()
        else:
            self.ouvrir()

    def ouvrir(self):
        e = self.courante()
        if e and e.type == "d":
            self.pile.append((self.chemin, self.sel))
            self.aller(e.chemin)

    def remonter(self):
        if self.pile:
            chemin, sel = self.pile.pop()
            self.aller(chemin, sel)

    def choisir(self):
        e = self.courante()
        if not e:
            return
        if e.type == "d":
            self.ouvrir()
        else:
            self.app.choisir(self.cote, e.chemin)


# ---------------------------------------------------------------- Application
TOUCHES = {
    "A": {"z": "haut", "s": "bas", "q": "gauche", "d": "droite", "e": "choisir", "x": "ouvrir", "c": "remonter",
          "f1": "start", "tab": "select"},
    "B": {"up": "haut", "down": "bas", "left": "gauche", "right": "droite", "return": "choisir",
          "right shift": "ouvrir", "backspace": "remonter", "f2": "start", "end": "select"},
}
AIDE_CLAVIER = ("Clavier — A : Z Q S D, E choisir, X ouvrir, C remonter, F1 start · "
                "B : flèches, Entrée choisir, Maj droite ouvrir, Retour arrière remonter, F2 start · Échap : quitter")


class App:
    sous_titre = "ARCADE"
    aide_titre = "1 ou 2 joueurs  ·  Start + bouton latéral : quitter"
    aide_clavier = AIDE_CLAVIER
    touches = TOUCHES
    libelles = LIBELLES

    def __init__(self, config):
        self.config = config
        pygame.display.init()
        pygame.font.init()
        pygame.joystick.init()
        self.plein_ecran = bool(config["plein_ecran"])
        if self.plein_ecran:
            self.fenetre = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            pygame.mouse.set_visible(False)
        else:
            info = pygame.display.Info()
            h = min(H, int(info.current_h * 0.9)) if info.current_h and info.current_h > 0 else H
            self.fenetre = pygame.display.set_mode((int(L * h / H), h))
        pygame.display.set_caption("Musse-Zik Arcade")
        self.ecran = self.fenetre if self.fenetre.get_size() == (L, H) else pygame.Surface((L, H))
        self.cadre = None
        self.bas = H - (0 if self.plein_ecran else 26)

        self.polices = {}
        self.textes = {}
        self.logo = None
        try:
            # Logo : l'icône de Musse-Zik (à la racine du dépôt), ou logo.png à côté du programme.
            logo = os.path.join(ICI, "logo.png")
            if not os.path.exists(logo):
                logo = os.path.join(ICI, "..", "icone.png")
            img = pygame.image.load(logo).convert_alpha()
            self.logo = pygame.transform.smoothscale(img, (330, 330))
        except (pygame.error, FileNotFoundError):
            pass

        self.biblio = Bibliotheque(config["musique"])
        self.vignettes = Vignettes(self.biblio, config["cache"])
        self.lecteur = Lecteur()
        self.panneaux = {"A": Panneau(self, "A"), "B": Panneau(self, "B")}
        self.musique_ok = os.path.isdir(self.biblio.racine)
        if self.musique_ok:
            for p in self.panneaux.values():
                p.aller(self.biblio.racine)

        # Manettes
        self.joy_joueur = {}
        self.manettes = []
        par_numero = {v: k for k, v in config["manettes"].items()}
        for i in range(pygame.joystick.get_count()):
            j = pygame.joystick.Joystick(i)
            j.init()
            self.manettes.append(j)
            if i in par_numero:
                iid = j.get_instance_id() if hasattr(j, "get_instance_id") else i
                self.joy_joueur[iid] = par_numero[i]
        self.bouton_action = {v: k for k, v in config["boutons"].items()}
        self.pupitres = {}              # schéma des commandes, par joueur (dessiné une seule fois)
        self.axes = {}
        self.tenu = {}                  # joueur -> [direction, prochaine répétition]
        self.boutons_tenus = {"A": set(), "B": set()}
        self.lateral = {"A": 0.0, "B": 0.0}     # heure du dernier appui sur chaque bouton latéral

        self.etat = "titre"
        self.t0 = time.monotonic()
        self.actifs = []
        self.elimines = set()           # joueurs en GAME OVER personnel (duo), qui peuvent revenir
        self.en_cours = None
        self.suivant = None
        self.tour = None
        self.enchaines = 0              # morceaux enchaînés sans silence (le score)
        self.fin = None                 # (raison, couleur, score, heure) de la dernière partie
        self.pochettes = {}             # pochettes du bandeau (vignettes agrandies)
        self.flash = None
        self.capuchons = {}             # bouton du curseur de volume, par hauteur
        self.volume_visible = 0.0       # heure de fin du grand affichage du volume
        self.en_marche = True

    def ouvrir_serveur(self):
        """Mode spectateur de la tablette (le Solo ouvre le sien, avec les commandes)."""
        port = self.config.get("telecommande")
        if port:
            import telecommande
            self.serveur = telecommande.demarrer(self, port, telecommande.Spectateur)

    # ---------------------------------------------------------------- Règles du jeu
    def demarrer(self, joueur):
        if not self.musique_ok:
            return
        self.etat = "partie"
        self.actifs = [joueur]
        self.elimines = set()
        self.tour = joueur
        self.en_cours = self.suivant = None
        self.enchaines = 0

    def rejoindre(self, joueur):
        self.actifs.append(joueur)
        if joueur in self.elimines:
            # Retour après un GAME OVER : le morceau en attente est annulé, c'est à lui de préparer le suivant.
            self.elimines.discard(joueur)
            self.tour = joueur
            if self.suivant:
                self.suivant = None
                self.annoncer("Joueur %s revient : morceau en attente annulé, à lui le suivant !" % joueur,
                              COUL[joueur])
            else:
                self.annoncer("Joueur %s revient dans la partie !" % joueur, COUL[joueur])
            return
        # Le nouveau venu prépare le suivant (sauf si l'autre l'a déjà choisi).
        if self.en_cours is None or self.en_cours.joueur != joueur:
            self.tour = joueur
        self.annoncer("Joueur %s rejoint la partie : mode relais !" % joueur, COUL[joueur])

    def duo(self):
        return len(self.actifs) == 2

    def choisir(self, cote, chemin):
        if self.etat != "partie" or cote not in self.actifs:
            return
        if self.en_cours is None:
            self.lancer(Morceau(chemin, cote))
            return
        if self.duo() and cote != self.tour:
            self.annoncer("Pas votre tour : le joueur %s prépare le suivant" % self.tour, COUL["doux"])
            return
        if self.suivant and self.suivant.joueur != cote:
            self.annoncer("Le morceau suivant est déjà choisi", COUL["doux"])
            return
        if chemin == self.en_cours.chemin:
            self.annoncer("Ce morceau est déjà en cours", COUL["doux"])
            return
        self.suivant = Morceau(chemin, cote)
        self.annoncer("Suivant : " + self.suivant.titre, COUL[cote])

    def lancer(self, m):
        if not self.lecteur.jouer(m.chemin):
            self.annoncer("Aucun lecteur audio trouvé (mpv ou ffplay)", COUL["alerte"])
            self.en_cours = None
            return
        self.en_cours = m
        self.tour = autre(m.joueur) if self.duo() else m.joueur

    def passer(self):
        m, self.suivant = self.suivant, None
        if m:
            self.enchaines += 1
            self.lancer(m)
            return
        # Silence.
        self.lecteur.arreter()
        fini = self.en_cours
        self.en_cours = None
        perdant = self.tour if self.duo() else self.actifs[0]
        if self.duo():
            # GAME OVER pour ce joueur seulement : l'autre continue seul et relance la musique.
            self.actifs.remove(perdant)
            self.elimines.add(perdant)
            self.tenu.pop(perdant, None)
            self.tour = self.actifs[0]
            self.annoncer("GAME OVER joueur %s ! Joueur %s : relancez la musique" % (perdant, self.tour),
                          COUL[perdant])
            return
        # Plus personne en jeu : la partie est perdue.
        raison, coul = "Le joueur %s n'a pas choisi à temps" % perdant, COUL[perdant]
        self.fin = (raison, coul, self.enchaines, time.monotonic(), fini)
        self.etat = "fin"
        self.actifs = []
        self.elimines = set()
        self.tenu.clear()

    def passer_au_suivant(self):
        """Les deux boutons latéraux ensemble : le morceau préparé démarre sans attendre la fin de l'autre."""
        if self.suivant:
            self.passer()
            self.volume_visible = 0.0
            self.annoncer("Morceau suivant : " + self.en_cours.titre if self.en_cours else "Lecture impossible",
                          COUL[self.en_cours.joueur] if self.en_cours else COUL["alerte"])
        elif self.en_cours:
            self.annoncer("Aucun morceau suivant n'est encore préparé", COUL["doux"])

    def annoncer(self, texte, couleur):
        self.flash = (texte, couleur, time.monotonic() + 2.5)

    def restant(self):
        m = self.en_cours
        if not m:
            return None
        if m.duree:
            return m.duree - self.lecteur.ecoule()
        return None

    # ---------------------------------------------------------------- Commandes
    def action(self, joueur, action):
        """Appui sur une commande (manette ou clavier)."""
        tenus = self.boutons_tenus[joueur]
        if action in ("start", "select"):
            tenus.add(action)
            if {"start", "select"} <= tenus:
                self.en_marche = False
                return
            if action == "start":
                if self.etat == "titre":
                    self.demarrer(joueur)
                elif self.etat == "fin":
                    if time.monotonic() - self.fin[3] > 1.5:
                        self.demarrer(joueur)
                elif joueur not in self.actifs:
                    self.rejoindre(joueur)
            else:
                self.lateral[joueur] = time.monotonic()
                # Pressés l'un puis l'autre, ou pendant un réglage du son, ils ne font rien de plus.
                if (self.etat == "partie" and "select" in self.boutons_tenus[autre(joueur)]
                        and self.lateral[joueur] - self.lateral[autre(joueur)] <= ENSEMBLE
                        and not any(t[2] for t in self.tenu.values())):
                    self.passer_au_suivant()
            return
        # Bouton latéral (« select ») tenu : le joystick du même côté règle le son, même sans jouer.
        son = "select" in tenus and action in DIRECTIONS
        if self.etat != "partie" or (joueur not in self.actifs and not son):
            return
        p = self.panneaux[joueur]
        if action in DIRECTIONS:
            self.diriger(joueur, action, son)
            self.tenu[joueur] = [action, time.monotonic() + REPETITION_DELAI, son]
        elif action == "choisir":
            p.choisir()
        elif action == "ouvrir":
            p.ouvrir()
        elif action == "remonter":
            p.remonter()

    def diriger(self, joueur, action, son):
        """Joystick : déplace la sélection, ou règle le son (bouton latéral tenu, haut et bas)."""
        if not son:
            self.panneaux[joueur].deplacer(*DIRECTIONS[action])
        elif action in ("haut", "bas"):
            v = self.lecteur.volume // PAS_VOLUME * PAS_VOLUME
            if action == "haut":
                v += PAS_VOLUME
            elif v == self.lecteur.volume:
                v -= PAS_VOLUME
            self.lecteur.regler_son(volume=max(0, min(100, v)), muet=False)
            self.volume_visible = time.monotonic() + 1.5

    def relacher(self, joueur, action):
        self.boutons_tenus[joueur].discard(action)
        t = self.tenu.get(joueur)
        if t and t[0] == action:
            del self.tenu[joueur]

    def joueur_de(self, ev):
        iid = getattr(ev, "instance_id", None)
        if iid is None:
            iid = ev.joy
        return self.joy_joueur.get(iid)

    def evenements(self):
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                self.en_marche = False
            elif ev.type in (pygame.KEYDOWN, pygame.KEYUP):
                if ev.key == pygame.K_ESCAPE:
                    self.en_marche = False
                    continue
                nom = pygame.key.name(ev.key)
                for joueur, touches in self.touches.items():
                    if nom in touches:
                        if ev.type == pygame.KEYDOWN:
                            self.action(joueur, touches[nom])
                        else:
                            self.relacher(joueur, touches[nom])
            elif ev.type in (pygame.JOYBUTTONDOWN, pygame.JOYBUTTONUP):
                joueur, action = self.joueur_de(ev), self.bouton_action.get(ev.button)
                if joueur and action:
                    if ev.type == pygame.JOYBUTTONDOWN:
                        self.action(joueur, action)
                    else:
                        self.relacher(joueur, action)
            elif ev.type == pygame.JOYAXISMOTION and ev.axis in (0, 1):
                joueur = self.joueur_de(ev)
                if joueur:
                    v = -1 if ev.value < -0.5 else (1 if ev.value > 0.5 else 0)
                    self.axe(joueur, ev.axis, v)
            elif ev.type == pygame.JOYHATMOTION:
                joueur = self.joueur_de(ev)
                if joueur:
                    x, y = ev.value
                    self.axe(joueur, 0, x)
                    self.axe(joueur, 1, -y)

    def axe(self, joueur, axe, v):
        cle = (joueur, axe)
        avant = self.axes.get(cle, 0)
        if v == avant:
            return
        self.axes[cle] = v
        noms = ("gauche", "droite") if axe == 0 else ("haut", "bas")
        if avant:
            self.relacher(joueur, noms[0] if avant < 0 else noms[1])
        if v:
            self.action(joueur, noms[0] if v < 0 else noms[1])

    def mettre_a_jour(self):
        maintenant = time.monotonic()
        for joueur, t in list(self.tenu.items()):
            if maintenant >= t[1] and (joueur in self.actifs or t[2]):
                self.diriger(joueur, t[0], t[2])
                t[1] = maintenant + REPETITION_PAS
        self.lecteur.transmettre()
        if self.etat == "partie" and self.en_cours and self.lecteur.fini():
            self.passer()
        if self.flash and maintenant > self.flash[2]:
            self.flash = None

    # ---------------------------------------------------------------- Dessin
    def police(self, taille, gras=False):
        cle = (taille, gras)
        f = self.polices.get(cle)
        if f is None:
            for chemin in POLICES[gras]:
                if os.path.exists(chemin):
                    f = pygame.font.Font(chemin, taille)
                    break
            else:
                f = pygame.font.Font(None, int(taille * 1.35))
                f.set_bold(gras)
            self.polices[cle] = f
        return f

    def rendu(self, s, taille, coul, gras=False, largeur=None):
        cle = (s, taille, coul, gras, largeur)
        img = self.textes.get(cle)
        if img is None:
            f = self.police(taille, gras)
            if largeur and f.size(s)[0] > largeur:
                while s and f.size(s + "…")[0] > largeur:
                    s = s[:-1]
                s += "…"
            img = f.render(s, True, coul)
            if len(self.textes) > 800:
                self.textes.clear()
            self.textes[cle] = img
        return img

    def texte(self, s, taille, coul, pos, ancre="topleft", gras=False, largeur=None):
        img = self.rendu(s, taille, coul, gras, largeur)
        r = img.get_rect(**{ancre: pos})
        self.ecran.blit(img, r)
        return r

    def voile(self, rect, couleur, alpha):
        s = pygame.Surface(rect.size, pygame.SRCALPHA)
        s.fill(couleur + (alpha,))
        self.ecran.blit(s, rect.topleft)

    def clignote(self, periode=1.0):
        return int(time.monotonic() * 2 / periode) % 2 == 0

    def dessiner(self):
        self.ecran.fill(COUL["fond"])
        if self.etat == "titre":
            self.dessiner_titre()
        elif self.etat == "fin":
            self.dessiner_fin()
        else:
            self.dessiner_bandeau()
            for p in self.panneaux.values():
                self.dessiner_panneau(p)
            self.dessiner_liserets()
            if time.monotonic() < self.volume_visible:
                self.dessiner_grand_volume(HAUT_BANDEAU + 85)
            elif self.flash:
                texte, coul, _ = self.flash
                img = self.rendu(texte, 26, COUL["fond"], True, L - 200)
                r = img.get_rect(center=(L // 2, HAUT_BANDEAU + 30))
                pygame.draw.rect(self.ecran, coul, r.inflate(40, 20))
                self.ecran.blit(img, r)
        if not self.plein_ecran:
            pygame.draw.rect(self.ecran, COUL["panneau"], (0, self.bas, L, H - self.bas))
            self.texte(self.aide_clavier, 14, COUL["doux"], (L // 2, self.bas + 13), "center")

    def capuchon(self, haut):
        """Bouton de fader de la télécommande : dégradé gris, trait blanc au milieu (28 × 52, à l'échelle)."""
        img = self.capuchons.get(haut)
        if img is None:
            k = 4                           # dessiné en grand puis réduit : bords lissés
            l, h, r = 28 * k, 52 * k, 5 * k
            grand = pygame.Surface((l, h), pygame.SRCALPHA)
            paliers = ((0.0, 0x8a), (0.45, 0x4a), (0.55, 0x3a), (1.0, 0x6a))
            for y in range(h):
                t = y / (h - 1)
                for (t0, g0), (t1, g1) in zip(paliers, paliers[1:]):
                    if t <= t1:
                        g = int(g0 + (g1 - g0) * (t - t0) / (t1 - t0))
                        break
                pygame.draw.line(grand, (g, g, g, 255), (0, y), (l, y))
            pygame.draw.rect(grand, (255, 255, 255, 255), (12 * k + k // 2, 0, 3 * k, h))
            # Bord gris clair et coins arrondis
            for retrait, coul in ((0, (0x77, 0x77, 0x77, 255)), (k, None)):
                forme = pygame.Surface((l, h), pygame.SRCALPHA)
                a, b, c = retrait, l - retrait, h - retrait
                blanc = (255, 255, 255, 255)
                pygame.draw.rect(forme, blanc, (r, a, l - 2 * r, c - a))
                pygame.draw.rect(forme, blanc, (a, r, b - a, h - 2 * r))
                for x in (r, l - r):
                    for y in (r, h - r):
                        pygame.draw.circle(forme, blanc, (x, y), r - retrait)
                if coul:
                    fond = forme
                    fond.fill(coul, None, pygame.BLEND_RGBA_MULT)
                else:
                    grand.blit(forme, (0, 0), None, pygame.BLEND_RGBA_MULT)
                    fond.blit(grand, (0, 0))
            img = self.capuchons[haut] = pygame.transform.smoothscale(fond, (haut * 28 // 52, haut)).convert_alpha()
        return img

    def curseur_volume(self, rail, haut, corps):
        """Niveau du son, suivi de sa valeur ; gris quand le son est coupé depuis la tablette."""
        lec = self.lecteur
        v, coul = lec.volume, COUL["doux"] if lec.muet else COUL["A"]
        bouton = self.capuchon(haut)
        demi = bouton.get_width() // 2
        x = rail.x + demi + int((rail.width - 2 * demi) * v / 100)      # le bouton ne dépasse pas du rail
        pygame.draw.rect(self.ecran, (0x33, 0x33, 0x33), rail.inflate(2, 2))
        pygame.draw.rect(self.ecran, (5, 5, 5), rail)
        pygame.draw.rect(self.ecran, coul, (rail.x, rail.y, x - rail.x, rail.height))
        self.ecran.blit(bouton, bouton.get_rect(center=(x, rail.centery)))
        self.texte("Muet" if lec.muet else str(v), corps, COUL["texte"], (rail.right + 16, rail.centery),
                   "midleft", True)

    def dessiner_grand_volume(self, y):
        cadre = pygame.Rect(0, 0, 700, 110)
        cadre.center = (L // 2, y)
        pygame.draw.rect(self.ecran, COUL["panneau"], cadre)
        pygame.draw.rect(self.ecran, COUL["A"], cadre, 3)
        self.texte("SON", 34, COUL["texte"], (cadre.x + 28, cadre.centery), "midleft", True)
        self.curseur_volume(pygame.Rect(cadre.x + 140, cadre.centery - 10, 400, 16), 84, 40)

    def dessiner_liserets(self):
        """Liseret aux couleurs de chaque joueur, séparés au milieu par un espace sombre."""
        ecart = 4
        haut = self.bas - HAUT_BANDEAU
        pygame.draw.rect(self.ecran, COUL["fond"], (LARG_PANNEAU - ecart, HAUT_BANDEAU, 2 * ecart, haut))
        for p in self.panneaux.values():
            if p.x == 0:
                r = pygame.Rect(0, HAUT_BANDEAU, LARG_PANNEAU - ecart, haut)
            else:
                r = pygame.Rect(LARG_PANNEAU + ecart, HAUT_BANDEAU, L - LARG_PANNEAU - ecart, haut)
            pygame.draw.rect(self.ecran, COUL[p.cote], r, 2)
            # Relais : cadre épais autour du joueur qui doit choisir le suivant
            if self.duo() and self.tour == p.cote and not self.suivant and self.en_cours:
                pygame.draw.rect(self.ecran, COUL[p.cote], r.inflate(-4, -4), 4)

    def dessiner_titre(self):
        t = time.monotonic() - self.t0
        if self.logo:
            logo = self.logo
            if t < 1.2:
                logo = self.logo.copy()
                logo.fill((255, 255, 255, int(255 * t / 1.2)), None, pygame.BLEND_RGBA_MULT)
            self.ecran.blit(logo, logo.get_rect(center=(L // 2, 180)))
        self.texte("MUSSE-ZIK", 76, COUL["texte"], (L // 2, 400), "center", True)
        self.texte(self.sous_titre, 38, COUL["A"], (L // 2, 468), "center", True)
        if not self.musique_ok:
            self.texte("Dossier de musique introuvable :", 26, COUL["alerte"], (L // 2, 820), "center", True)
            self.texte(self.biblio.racine, 22, COUL["alerte"], (L // 2, 860), "center", largeur=L - 80)
        elif t > 1.2 and self.clignote():
            self.texte("PUSH START", 62, COUL["texte"], (L // 2, 840), "center", True)
        self.dessiner_pupitre("A", (L // 2, 640))
        self.texte(self.aide_titre, 22, COUL["doux"], (L // 2, 960), "center")
        self.texte("v" + VERSION, 16, COUL["doux"], (L - 16, self.bas - 10), "bottomright")

    def dessiner_pupitre(self, joueur, pos, taille=PUPITRE, ancre="center"):
        """Schéma aux couleurs du joueur, ou neutre (joueur = "texte")."""
        cle = (joueur, taille)
        img = self.pupitres.get(cle)
        if img is None:
            img = self.pupitres[cle] = self.fabriquer_pupitre(COUL[joueur], taille)
        self.ecran.blit(img, img.get_rect(**{ancre: pos}))

    def fabriquer_pupitre(self, coul, taille):
        """Schéma des commandes d'un joueur sur la borne (dessiné en grand puis réduit : bords lissés)."""
        k, larg, haut = 2, 600, 310
        orange, encre = (242, 135, 30), (35, 18, 5)
        img = pygame.Surface((larg * k, haut * k), pygame.SRCALPHA)
        img.fill(orange)

        def rond(c, x, y, rayon):
            pygame.draw.circle(img, c, (x * k, y * k), rayon * k)

        def ecrire(s, taille, x, y, ancre="center"):
            t = self.police(taille * k, True).render(s, True, encre)
            img.blit(t, t.get_rect(**{ancre: (x * k, y * k)}))

        petit = taille == PETIT_PUPITRE
        corps = 31 if petit else 24         # en petit : libellés plus gros, sans titre
        if not petit:
            ecrire("COMMANDES", 24, 20, 28, "midleft")
        # Joystick et ses quatre directions
        jx, jy = 92, 175
        rond((25, 25, 28), jx, jy, 48)
        rond(coul, jx, jy, 34)
        for dx, dy in DIRECTIONS.values():
            bx, by = jx + dx * 57, jy + dy * 57
            pygame.draw.polygon(img, encre, [(x * k, y * k) for x, y in (
                (jx + dx * 72, jy + dy * 72), (bx + dy * 11, by + dx * 11), (bx - dy * 11, by - dx * 11))])
        ecrire("Bouger" if petit else "Se déplacer", corps, jx, jy + 98)
        for numero, (dx, dy) in PLAN_BOUTONS.items():
            x, y = jx + dx, jy + dy
            if petit:                       # boutons écartés, pour que les libellés ne se touchent pas
                x = int(235 + (dx - 205) * 1.3)
            action = self.libelles.get(self.bouton_action.get(numero))
            rond((120, 60, 10), x + 3, y + 5, 38)
            rond((225, 225, 230), x, y, 38)
            rond((70, 70, 75), x, y, 31)
            rond(coul if action else tuple(c // 3 for c in coul), x, y, 29)
            if action:
                ecrire(action, corps, x, y + (-55 if numero < 3 else 56))
        return pygame.transform.smoothscale(img, taille).convert_alpha()

    def dessiner_fin(self):
        raison, coul, score, heure, dernier = self.fin
        t = time.monotonic() - heure
        self.texte("GAME OVER", 120, COUL["alerte"], (L // 2, 130), "center", True)
        self.texte(raison, 34, coul, (L // 2, 240), "center", True, largeur=L - 80)
        if dernier:
            self.texte("Dernier morceau : " + dernier.titre, 24, COUL["doux"], (L // 2, 295), "center",
                       largeur=L - 120)
        self.texte("Morceaux enchaînés", 28, COUL["doux"], (L // 2, 375), "center")
        self.texte(str(score), 110, COUL["texte"], (L // 2, 465), "center", True)
        self.dessiner_pupitre("A", (L // 2, 660))
        if t > 1.5 and self.clignote():
            self.texte("PUSH START", 62, COUL["texte"], (L // 2, 840), "center", True)
        self.texte("Start + bouton latéral : quitter", 22, COUL["doux"], (L // 2, 960), "center")

    def pochette(self, m, taille):
        """Pochette du dossier d'un morceau, agrandie pour le bandeau (None tant qu'elle n'est pas prête)."""
        dossier = os.path.dirname(m.chemin)
        cle = (dossier, taille)
        s = self.pochettes.get(cle)
        if s is None:
            img = self.vignettes.obtenir(dossier)
            if img is None:
                return None
            s = pygame.transform.smoothscale(img, (taille, taille))
            if len(self.pochettes) > 20:
                self.pochettes.clear()
            self.pochettes[cle] = s
        return s

    def dessiner_bandeau(self):
        pygame.draw.rect(self.ecran, COUL["panneau"], (0, 0, L, HAUT_BANDEAU))
        pygame.draw.line(self.ecran, COUL["champ"], (0, HAUT_BANDEAU - 1), (L, HAUT_BANDEAU - 1), 2)
        self.dessiner_pupitre("texte" if self.duo() else self.actifs[0], (L - 12, 8), PETIT_PUPITRE, "topright")
        droite = L - 12 - PETIT_PUPITRE[0] - 20         # place restante, à gauche du schéma
        self.texte("Latéral + ↕ : son", 16, COUL["doux"], (885, 173), "topright")
        self.curseur_volume(pygame.Rect(905, 178, 130, 10), 42, 20)
        m = self.en_cours
        if not m:
            if self.elimines and not self.duo():
                msg = "Joueur %s : relancez la musique !" % self.actifs[0]
            elif not self.duo():
                msg = "Choisissez un morceau pour commencer"
            else:
                msg = "Le premier qui choisit un morceau lance la partie"
            self.texte(msg, 34, COUL["texte"], (droite // 2, 80), "center", True, largeur=droite - 30)
            if self.clignote():
                self.texte("▶", 40, COUL[self.actifs[0]] if not self.duo() else COUL["texte"],
                           (droite // 2, 150), "center", True)
            return
        coul = COUL[m.joueur]
        case = pygame.Rect(16, 12, 132, 132)
        img = self.pochette(m, case.width)
        if img:
            self.ecran.blit(img, case)
        else:
            pygame.draw.rect(self.ecran, COUL["champ"], case)
            self.texte("♪", 64, COUL["doux"], case.center, "center", True)
        pygame.draw.rect(self.ecran, coul, case.inflate(6, 6), 3)
        x = case.right + 22
        self.texte("EN COURS · joueur %s" % m.joueur, 18, coul, (x, 14), gras=True)
        self.texte(m.titre, 32, COUL["texte"], (x, 42), gras=True, largeur=droite - x - 240)
        self.texte(m.dossier, 22, COUL["doux"], (x, 88), largeur=droite - x - 240)

        restant = self.restant()
        urgent = restant is not None and restant < 30 and not self.suivant
        if restant is not None:
            chrono = duree_texte(restant)
        else:
            chrono = duree_texte(self.lecteur.ecoule())
        coul_chrono = COUL["alerte"] if urgent and self.clignote(0.5) else COUL["texte"]
        self.texte(chrono, 76, coul_chrono, (droite, 14), "topright", True)
        if restant is None:
            self.texte("durée inconnue", 16, COUL["doux"], (droite - 4, 106), "topright")

        pygame.draw.rect(self.ecran, COUL["champ"], (x, 132, droite - x, 8))
        if m.duree:
            avance = min(1.0, self.lecteur.ecoule() / m.duree)
            pygame.draw.rect(self.ecran, coul, (x, 132, int((droite - x) * avance), 8))

        y = 162
        if self.suivant:
            s = self.suivant
            self.texte("SUIVANT · joueur %s" % s.joueur, 18, COUL[s.joueur], (24, y + 6), gras=True)
            self.texte("2 boutons latéraux : passer", 13, COUL["doux"], (24, y + 29))
            self.texte(s.titre, 26, COUL["texte"], (250, y), largeur=480)
        else:
            if self.duo():
                msg, c = "Joueur %s : choisissez le morceau suivant !" % self.tour, COUL[self.tour]
            else:
                msg, c = "Choisissez le morceau suivant", COUL[self.actifs[0]]
            if not urgent or self.clignote(0.5):
                self.texte(msg, 26, c, (24, y), gras=True)
        self.texte("Enchaînés : %d" % self.enchaines, 20, COUL["doux"], (L - 24, y + 4), "topright")

    def dessiner_panneau(self, p):
        zone = pygame.Rect(p.x, HAUT_BANDEAU, LARG_PANNEAU, self.bas - HAUT_BANDEAU)
        coul = COUL[p.cote]
        actif = p.cote in self.actifs
        if not actif:
            elimine = p.cote in self.elimines
            if elimine:
                self.texte("GAME OVER", 64, COUL["alerte"], (zone.centerx, zone.centery - 245), "center", True)
            self.texte("JOUEUR %s" % p.cote, 48, coul, (zone.centerx, zone.centery - 160), "center", True)
            self.dessiner_pupitre(p.cote, zone.center)
            if self.clignote():
                self.texte("PUSH START", 44, COUL["texte"], (zone.centerx, zone.centery + 160), "center", True)
            self.texte("pour revenir dans la partie" if elimine else "pour rejoindre (mode relais)", 22,
                       COUL["doux"], (zone.centerx, zone.centery + 215), "center")
            return

        # En-tête : lettre du joueur et dossier courant
        pygame.draw.circle(self.ecran, coul, (p.x + 34, HAUT_BANDEAU + 30), 20)
        self.texte(p.cote, 26, COUL["fond"], (p.x + 34, HAUT_BANDEAU + 30), "center", True)
        nom = "Musique" if p.chemin == self.biblio.racine else os.path.basename(p.chemin or "")
        a_vous = self.duo() and self.tour == p.cote and not self.suivant and self.en_cours
        self.texte(nom, 24, COUL["texte"], (p.x + 66, HAUT_BANDEAU + 16), gras=True,
                   largeur=LARG_PANNEAU - (230 if a_vous else 90))
        if a_vous and self.clignote():
            self.texte("À VOUS !", 26, coul, (p.x + LARG_PANNEAU - 20, HAUT_BANDEAU + 16), "topright", True)

        contenu = pygame.Rect(p.x, HAUT_BANDEAU + HAUT_ENTETE, LARG_PANNEAU, self.bas - HAUT_BANDEAU - HAUT_ENTETE)
        if p.chargement:
            self.texte("Chargement…", 26, COUL["doux"], contenu.center, "center")
        elif p.erreur:
            self.texte(p.erreur, 20, COUL["alerte"], contenu.center, "center", largeur=LARG_PANNEAU - 40)
        elif not p.entrees:
            self.texte("Dossier vide", 26, COUL["doux"], contenu.center, "center")
        elif p.mode == "grille":
            self.dessiner_grille(p, contenu, coul)
        else:
            self.dessiner_liste(p, contenu, coul)

    def dessiner_alphabet(self, p, zone, coul):
        """Repère dans la liste : lettre du dossier choisi en pastille, lettres sans dossier estompées."""
        e = p.courante()
        actuelle = lettre_de(e.nom) if e and e.type == "d" else None
        haut = (zone.height - 12) / len(LETTRES)
        for i, c in enumerate(LETTRES):
            centre = (zone.centerx, zone.y + 6 + int((i + 0.5) * haut))
            if c == actuelle:
                pygame.draw.circle(self.ecran, coul, centre, 16)
                self.texte(c, 24, COUL["fond"], centre, "center", True)
            else:
                self.texte(c, 18, COUL["texte"] if c in p.lettres else COUL["champ"], centre, "center", True)

    def dessiner_grille(self, p, zone, coul):
        if p.lettres:           # alphabet sur le bord extérieur : à gauche pour A (et en Solo), à droite pour B
            gauche = p.cote == "A"
            self.dessiner_alphabet(p, pygame.Rect(zone.x if gauche else zone.right - LARG_ALPHABET, zone.y,
                                                  LARG_ALPHABET, zone.height), coul)
            zone = pygame.Rect(zone.x + (LARG_ALPHABET if gauche else 0), zone.y,
                               zone.width - LARG_ALPHABET, zone.height)
        lignes = max(1, zone.height // CELLULE_H)
        larg = (zone.width - 10) // p.colonnes          # 10 : barre de défilement
        ligne_sel = p.sel // p.colonnes
        if ligne_sel < p.defil:
            p.defil = ligne_sel
        elif ligne_sel >= p.defil + lignes:
            p.defil = ligne_sel - lignes + 1
        debut = p.defil * p.colonnes
        # Vignettes de la ligne suivante demandées d'avance
        for e in p.entrees[debut + lignes * p.colonnes: debut + (lignes + 1) * p.colonnes]:
            self.vignettes.obtenir(e.chemin)
        for i, e in enumerate(p.entrees[debut: debut + lignes * p.colonnes]):
            n = debut + i
            cx = zone.x + (i % p.colonnes) * larg
            cy = zone.y + (i // p.colonnes) * CELLULE_H
            case = pygame.Rect(cx + (larg - TAILLE_VIGNETTE) // 2, cy + 8, TAILLE_VIGNETTE, TAILLE_VIGNETTE)
            img = self.vignettes.obtenir(e.chemin) if e.type == "d" else None
            if img:
                self.ecran.blit(img, case)
            else:
                pygame.draw.rect(self.ecran, COUL["champ"], case)
                initiale = (cle_tri(e.nom)[:1] or "?").upper()
                self.texte({"d": initiale, "t": "▶", "r": "⚄"}.get(e.type, "♪"), 72, COUL["doux"], case.center, "center", True)
            choisi = n == p.sel
            if choisi:
                pygame.draw.rect(self.ecran, coul, case.inflate(12, 12), 6)
            self.texte(e.nom, 17, coul if choisi else COUL["texte"], (case.centerx, case.bottom + 8), "midtop",
                       gras=choisi, largeur=larg - 12)
        self.barre_defilement(zone, p.defil, lignes, (len(p.entrees) + p.colonnes - 1) // p.colonnes, coul)

    def dessiner_liste(self, p, zone, coul):
        lignes = max(1, zone.height // HAUT_LIGNE)
        if p.sel < p.defil:
            p.defil = p.sel
        elif p.sel >= p.defil + lignes:
            p.defil = p.sel - lignes + 1
        en_cours = self.en_cours.chemin if self.en_cours else None
        suivant = self.suivant.chemin if self.suivant else None
        for i, e in enumerate(p.entrees[p.defil: p.defil + lignes]):
            n = p.defil + i
            r = pygame.Rect(zone.x + 8, zone.y + i * HAUT_LIGNE, zone.width - 28, HAUT_LIGNE - 4)
            choisi = n == p.sel
            if choisi:
                self.voile(r, coul, 70)
                pygame.draw.rect(self.ecran, coul, (r.x, r.y, 6, r.height))
            if e.type == "d":
                img = self.vignettes.obtenir(e.chemin)
                case = pygame.Rect(r.x + 14, r.y + 3, 42, 42)
                if img:
                    self.ecran.blit(pygame.transform.smoothscale(img, case.size), case)
                else:
                    pygame.draw.rect(self.ecran, COUL["champ"], case)
            else:
                self.texte({"t": "▶", "r": "⚄"}.get(e.type, "♪"), 24, coul if choisi else COUL["doux"],
                           (r.x + 35, r.centery), "center")
            marque = ""
            if e.chemin == en_cours:
                marque = "EN COURS"
            elif e.chemin == suivant:
                marque = "SUIVANT"
            largeur = r.width - 80 - (110 if marque else 0)
            nom = os.path.splitext(e.nom)[0] if e.type == "m" else e.nom
            self.texte(nom, 21, COUL["texte"], (r.x + 68, r.centery), "midleft", gras=choisi, largeur=largeur)
            if marque:
                self.texte(marque, 15, coul, (r.right - 8, r.centery), "midright", True)
        self.barre_defilement(zone, p.defil, lignes, len(p.entrees), coul)

    def barre_defilement(self, zone, defil, visibles, total, coul):
        if total <= visibles:
            return
        rail = pygame.Rect(zone.right - 10, zone.y + 4, 6, zone.height - 8)
        pygame.draw.rect(self.ecran, COUL["champ"], rail)
        h = max(30, rail.height * visibles // total)
        y = rail.y + (rail.height - h) * defil // max(1, total - visibles)
        pygame.draw.rect(self.ecran, coul, (rail.x, y, rail.width, h))

    def presenter(self):
        if self.ecran is not self.fenetre:
            fw, fh = self.fenetre.get_size()
            k = min(fw / L, fh / H)
            taille = (int(L * k), int(H * k))
            if self.cadre is None or self.cadre.get_size() != taille:
                self.cadre = pygame.Surface(taille)
            pygame.transform.smoothscale(self.ecran, taille, self.cadre)
            self.fenetre.fill((0, 0, 0))
            self.fenetre.blit(self.cadre, ((fw - taille[0]) // 2, (fh - taille[1]) // 2))
        pygame.display.flip()

    # ---------------------------------------------------------------- Boucle
    def etape(self):
        self.evenements()
        self.mettre_a_jour()
        self.dessiner()
        self.presenter()

    def boucle(self):
        horloge = pygame.time.Clock()
        try:
            while self.en_marche:
                self.etape()
                horloge.tick(30)
        finally:
            self.lecteur.arreter()
            pygame.quit()


def main():
    ap = argparse.ArgumentParser(description="Musse-Zik Arcade : lecteur de musique à deux joueurs.")
    ap.add_argument("--musique", help="dossier de la musique")
    ap.add_argument("--plein-ecran", action="store_true", help="plein écran (borne)")
    ap.add_argument("--solo", action="store_true", help="mode Solo : albums et titres, sans jeu")
    ap.add_argument("--config", help="fichier de réglages (par défaut : arcade.json à côté du programme)")
    args = ap.parse_args()
    config = lire_config(args.config)
    if args.musique:
        config["musique"] = os.path.expanduser(args.musique)
    if args.plein_ecran:
        config["plein_ecran"] = True
    if args.solo:
        from solo import Solo
        Solo(config).boucle()
    else:
        app = App(config)
        app.ouvrir_serveur()
        app.boucle()


if __name__ == "__main__":
    sys.exit(main())
