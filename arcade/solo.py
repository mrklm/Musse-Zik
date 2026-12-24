# -*- coding: utf-8 -*-
# Musse-Zik Solo : lecteur simple pour la borne, sur le modèle de la télécommande de la tablette.
# Pas de jeu : on lance un album complet (« Tout lire ») ou un titre, et la lecture s'enchaîne.
# « Random » : des titres tirés au hasard dans toute la musique, sans fin.
# Lancé par « arcade.py --solo » ; reprend la navigation et le dessin de l'Arcade.
import json
import os
import random
import shutil
import socket
import subprocess
import tempfile
import threading
import time

import pygame

import arcade
import telecommande
from arcade import COUL, DIRECTIONS, H, L, PETIT_PUPITRE, App, Entree, Panneau, duree_texte, recadrer

HAUT_TETE = 64
HAUT_BARRE = 150
TAILLE_GRANDE = 460
MAX_TITRES = 3000
HASARD_AVANCE = 5               # titres au hasard gardés prêts après celui en cours
HASARD_ESSAIS = 60
PAS_VOLUME = 5


# ---------------------------------------------------------------- Lecture (un seul mpv, qui enchaîne la liste)
class LecteurMpv:
    def __init__(self):
        self.disponible = bool(shutil.which("mpv"))
        self.proc = None
        self.sock = None
        self.dossier = tempfile.mkdtemp(prefix="musse-zik-")
        self.pret = threading.Event()
        self.verrou = threading.Lock()
        self.liste = []
        self.index = {}
        self.numero = 0
        self.volume, self.muet = 100, False
        self.oublier()
        if self.disponible:
            threading.Thread(target=self._demarrer, daemon=True).start()

    def oublier(self):
        self.chemin, self.temps, self.duree, self.pause, self.actif = None, 0.0, None, False, False

    def _demarrer(self):
        adresse = os.path.join(self.dossier, "mpv")
        self.proc = subprocess.Popen(
            ["mpv", "--idle=yes", "--no-video", "--no-terminal", "--really-quiet", "--gapless-audio=weak",
             "--input-ipc-server=" + adresse],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                s.connect(adresse)
                break
            except OSError:
                s.close()
                time.sleep(0.1)
        else:
            return
        self.sock = s
        threading.Thread(target=self._ecouter, args=(s,), daemon=True).start()
        for i, nom in enumerate(("path", "duration", "pause", "idle-active")):
            self.commander("observe_property", i + 1, nom)
        self.regler_son()
        self.pret.set()

    def commander(self, *commande, **options):
        s = self.sock
        if not s:
            return
        try:
            s.sendall((json.dumps(dict(options, command=commande)) + "\n").encode("utf-8"))
        except OSError:
            pass

    def _ecouter(self, s):
        reste = b""
        while True:
            try:
                recu = s.recv(65536)
            except OSError:
                recu = b""
            if not recu:
                break
            lignes = (reste + recu).split(b"\n")
            reste = lignes.pop()
            for ligne in lignes:
                try:
                    self._noter(json.loads(ligne.decode("utf-8", "surrogateescape")))
                except ValueError:
                    pass
        # mpv s'est arrêté : il sera relancé à la prochaine lecture.
        self.pret.clear()
        self.sock = None
        self.oublier()

    def _noter(self, m):
        if m.get("event") == "property-change":
            v = m.get("data")
            if m["name"] == "path":
                self.chemin, self.temps = v, 0.0
            elif m["name"] == "duration":
                self.duree = v
            elif m["name"] == "pause":
                self.pause = bool(v)
            else:
                self.actif = not v
        elif m.get("request_id") == 100 and m.get("error") == "success":
            self.temps = m.get("data") or 0.0

    @property
    def position(self):
        """Rang du titre joué dans la liste, ou None."""
        return self.index.get(self.chemin) if self.actif else None

    def lire(self, liste, n=0):
        if not self.disponible or not liste:
            return False
        with self.verrou:
            if not self.pret.is_set() and self.proc and self.proc.poll() is not None:
                self._demarrer()
            if not self.pret.wait(10):
                return False
            self.liste = list(liste)
            self.index = {c: i for i, c in enumerate(self.liste)}
            # Le reste de la liste, à partir du titre choisi, passe par un fichier .m3u8.
            self._envoyer(self.liste[n:], "replace")
            self.commander("set_property", "pause", False)
        return True

    def ajouter(self, chemin, valable):
        """Ajoute un titre à la fin de la liste, si « valable() » (la lecture n'a pas changé entre-temps)."""
        with self.verrou:
            if self.pret.is_set() and valable() and chemin not in self.index:
                self.index[chemin] = len(self.liste)
                self.liste.append(chemin)
                self._envoyer([chemin], "append")

    def _envoyer(self, titres, mode):
        # Les derniers fichiers sont gardés : mpv n'a peut-être pas encore lu le précédent.
        ancien = os.path.join(self.dossier, "%d.m3u8" % (self.numero - 10))
        if os.path.exists(ancien):
            os.remove(ancien)
        fichier = os.path.join(self.dossier, "%d.m3u8" % self.numero)
        self.numero += 1
        with open(fichier, "w", encoding="utf-8", errors="surrogateescape") as f:
            f.write("#EXTM3U\n" + "\n".join(titres) + "\n")
        self.commander("loadlist", fichier, mode)

    def aller(self, n):
        if 0 <= n < len(self.liste):
            self.lire(self.liste, n)

    def suivant(self):
        if self.position is not None:
            self.aller(self.position + 1)

    def precedent(self):
        n = self.position
        if n is None:
            return
        if self.temps > 4 or n == 0:
            self.commander("seek", 0, "absolute")       # début du titre, comme sur un lecteur CD
        else:
            self.aller(n - 1)

    def basculer_pause(self):
        if self.actif:
            self.commander("cycle", "pause")

    def regler_son(self, volume=None, muet=None):
        """Volume du lecteur seul (0 à 100), gardé si mpv doit être relancé."""
        if volume is not None:
            self.volume = volume
        if muet is not None:
            self.muet = muet
        self.commander("set_property", "volume", self.volume)
        self.commander("set_property", "mute", self.muet)

    def demander_temps(self):
        self.commander("get_property", "time-pos", request_id=100)

    def arreter(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        shutil.rmtree(self.dossier, ignore_errors=True)


# ---------------------------------------------------------------- Grandes pochettes (en arrière-plan)
class GrandesPochettes:
    def __init__(self, vignettes):
        self.vignettes = vignettes
        self.images = {}                # dossier -> Surface, False (aucune) ou None (en cours)

    def obtenir(self, dossier):
        if dossier not in self.images:
            if len(self.images) > 12:
                self.images.clear()
            self.images[dossier] = None
            threading.Thread(target=self._charger, args=(dossier,), daemon=True).start()
        return self.images.get(dossier)

    def _charger(self, dossier):
        s = False
        try:
            source = self.vignettes._trouver_image(dossier)
            if source:
                s = recadrer(pygame.image.load(source), TAILLE_GRANDE)
        except Exception:
            pass
        self.images[dossier] = s


# ---------------------------------------------------------------- Navigation
class PanneauSolo(Panneau):
    colonnes = 6

    def entrees_de(self, chemin, l):
        entrees = super().entrees_de(chemin, l)
        if entrees and chemin != self.app.biblio.racine:
            entrees.insert(0, Entree("t", "Tout lire", chemin))
        elif entrees:
            entrees.insert(0, Entree("r", "Random", chemin))
        return entrees

    def choisir(self):
        e = self.courante()
        if not e:
            return
        if e.type == "d":
            self.ouvrir()
        elif e.type == "t":
            self.app.tout_lire(e.chemin)
        elif e.type == "r":
            self.app.au_hasard()
        else:
            titres = [x.chemin for x in self.entrees if x.type == "m"]
            self.app.lire(titres, titres.index(e.chemin))

    def tout_lire(self):
        """Bouton « Tout lire » : le dossier sélectionné dans la mosaïque, ou l'album ouvert."""
        e = self.courante()
        if e and e.type == "r":
            self.app.au_hasard()
        elif e:
            self.app.tout_lire(e.chemin if self.mode == "grille" else self.chemin)


class ListeLecture(Panneau):
    """Liste de lecture de la vue « En cours »."""

    def __init__(self, app):
        super().__init__(app, "A")
        self.mode = "liste"
        self.source = None

    def suivre(self, liste, position):
        if self.source is not liste:
            self.source = liste
            self.entrees = [Entree("m", os.path.basename(c), c) for c in liste]
        self.completer()
        if position is not None:
            self.sel = position

    def completer(self):
        """Titres ajoutés depuis (lecture au hasard) : la sélection ne bouge pas."""
        if self.source is not None:
            self.entrees += [Entree("m", os.path.basename(c), c) for c in self.source[len(self.entrees):]]

    def deplacer(self, dx, dy):
        if dy and self.entrees:
            self.sel = max(0, min(len(self.entrees) - 1, self.sel + dy))

    def choisir(self):
        self.app.lecteur.aller(self.sel)


class EnCours:
    """Titre joué, sous la forme attendue par le dessin de l'Arcade."""

    def __init__(self, chemin):
        self.chemin = chemin
        self.titre = os.path.splitext(os.path.basename(chemin))[0]
        self.dossier = os.path.basename(os.path.dirname(chemin))


# ---------------------------------------------------------------- Application
class Solo(App):
    sous_titre = "SOLO"
    aide_titre = "Start : En cours / Musique  ·  Start + bouton latéral : quitter"
    aide_clavier = ("Clavier — flèches, Entrée choisir, T tout lire, R random, Espace pause, Page préc. / suiv. : titre, "
                    "Retour arrière : retour, F1 : En cours, Fin + ↑↓ : son · Échap : quitter")
    touches = {"A": {"up": "haut", "down": "bas", "left": "gauche", "right": "droite", "return": "choisir",
                     "t": "ouvrir", "r": "hasard", "backspace": "remonter", "space": "pause", "page up": "precedent",
                     "page down": "suivant", "f1": "start", "end": "select"}}
    libelles = {"choisir": "Choisir", "ouvrir": "Tout lire", "remonter": "Retour", "precedent": "Préc.",
                "suivant": "Suivant", "pause": "Pause"}

    def __init__(self, config):
        super().__init__(config)
        self.lecteur = LecteurMpv()
        self.grandes = GrandesPochettes(self.vignettes)
        self.musique = PanneauSolo(self, "A")
        self.file = ListeLecture(self)
        self.panneaux = {"A": self.musique}
        self.joy_joueur = {k: "A" for k in self.joy_joueur}     # les deux manettes commandent
        self.actifs = ["A"]
        self.demande = 0
        self.prochain_temps = 0.0
        self.hasard = None              # numéro de la demande « Random » en cours de lecture
        self.hasard_joue = False
        self.hasard_limite = 0.0
        self.tirage = False             # un tirage est en préparation
        self.prochain_tirage = 0.0
        port = config.get("telecommande")
        self.capuchons = {}             # bouton du curseur de volume, par hauteur
        self.volume_visible = 0.0       # heure de fin du grand affichage du volume
        self.serveur = telecommande.demarrer(self, port) if port else None
        if self.musique_ok:
            self.musique.aller(self.biblio.racine)

    # ---------------------------------------------------------------- Lecture
    def lire(self, titres, n=0):
        self.demande += 1               # annule un « Tout lire » encore en préparation
        self._lancer(titres, n, self.demande)

    def _lancer(self, titres, n, demande):
        def travail():
            if demande == self.demande and not self.lecteur.lire(titres, n):
                self.annoncer("Lecture impossible : mpv est nécessaire", COUL["alerte"])
        threading.Thread(target=travail, daemon=True).start()

    def tout_lire(self, dossier):
        self.demande += 1
        demande = self.demande
        self.annoncer("Préparation : " + os.path.basename(dossier), COUL["A"])

        def travail():
            titres, a_voir = [], [dossier]
            while a_voir and len(titres) < MAX_TITRES and demande == self.demande:
                d = a_voir.pop(0)
                try:
                    l = self.biblio.lister(d)
                except OSError:
                    continue
                titres += [os.path.join(d, n) for n in l["m"]]
                a_voir = [os.path.join(d, n) for n in l["d"]] + a_voir
            if demande != self.demande:
                return
            if not titres:
                self.annoncer("Aucun titre dans ce dossier", COUL["alerte"])
                return
            self.annoncer("Lecture : %s (%d titre%s)" % (os.path.basename(dossier), len(titres),
                                                         "s" if len(titres) > 1 else ""), COUL["A"])
            self._lancer(titres, 0, demande)
        threading.Thread(target=travail, daemon=True).start()

    # ---------------------------------------------------------------- Lecture au hasard, sans fin
    def tirer(self, exclus, demande):
        """Descend au hasard dans les dossiers jusqu'à un titre : inutile de parcourir toute la musique."""
        for _ in range(HASARD_ESSAIS):
            d = self.biblio.racine
            while demande == self.demande:
                try:
                    l = self.biblio.lister(d)
                except OSError:
                    break
                n = random.randrange(len(l["d"]) + bool(l["m"])) if l["d"] or l["m"] else None
                if n is None:
                    break
                if n < len(l["d"]):
                    d = os.path.join(d, l["d"][n])
                    continue
                chemin = os.path.join(d, random.choice(l["m"]))
                if chemin not in exclus:
                    return chemin
                break
        return None

    def au_hasard(self):
        self.demande += 1
        demande = self.demande
        self.tirage = True
        self.annoncer("Lecture au hasard", COUL["A"])

        def travail():
            try:
                titre = self.tirer((), demande)
                if demande != self.demande:
                    return
                if not titre:
                    self.annoncer("Aucun titre trouvé", COUL["alerte"])
                elif not self.lecteur.lire([titre]):
                    self.annoncer("Lecture impossible : mpv est nécessaire", COUL["alerte"])
                else:
                    self.hasard_joue = False
                    self.hasard_limite = time.monotonic() + 15
                    self.hasard = demande
            finally:
                if demande == self.demande:
                    self.tirage = False
        threading.Thread(target=travail, daemon=True).start()

    def completer_hasard(self, demande):
        self.tirage = True

        def travail():
            try:
                titre = self.tirer(self.lecteur.index, demande)
                if titre:
                    self.lecteur.ajouter(titre, lambda: demande == self.demande)
                else:
                    self.prochain_tirage = time.monotonic() + 5     # petite bibliothèque : tout est déjà passé
            finally:
                if demande == self.demande:
                    self.tirage = False
        threading.Thread(target=travail, daemon=True).start()

    def au_hasard_actif(self):
        return self.hasard is not None and self.hasard == self.demande

    def stopper(self):
        self.demande += 1               # met fin aussi à la lecture au hasard
        self.lecteur.commander("stop")

    def montrer_partie(self):
        """Lecture lancée depuis la tablette : l'écran de titre laisse la place à la musique."""
        if self.etat == "titre":
            self.etat = "partie"

    def suivre_hasard(self, maintenant):
        if self.hasard != self.demande or self.tirage:
            return
        n = self.lecteur.position
        if n is not None:
            self.hasard_joue = True
            if len(self.lecteur.liste) - n - 1 < HASARD_AVANCE and maintenant >= self.prochain_tirage:
                self.completer_hasard(self.demande)
        elif not self.lecteur.actif and (self.hasard_joue or maintenant > self.hasard_limite):
            self.au_hasard()                # liste épuisée ou titre illisible : on repart

    # ---------------------------------------------------------------- Commandes
    def action(self, joueur, action):
        tenus = self.boutons_tenus[joueur]
        if action in ("start", "select"):
            tenus.add(action)
            if {"start", "select"} <= tenus:
                self.en_marche = False
            elif action == "start" and self.musique_ok:
                if self.etat == "titre":
                    self.etat = "partie"
                else:
                    self.changer_vue()
            return
        if self.etat == "titre":
            return
        p = self.panneaux["A"]
        if action in DIRECTIONS:
            # Bouton latéral (« select ») tenu : haut et bas règlent le son, sans déplacer la sélection.
            son = "select" in tenus
            self.diriger(action, son)
            self.tenu[joueur] = [action, time.monotonic() + arcade.REPETITION_DELAI, son]
        elif action == "choisir":
            p.choisir()
        elif action == "ouvrir":
            if p is self.musique:
                p.tout_lire()
        elif action == "hasard":
            self.au_hasard()
        elif action == "remonter":
            if p is self.file:
                self.changer_vue()
            else:
                p.remonter()
        elif action == "pause":
            self.lecteur.basculer_pause()
        elif action == "suivant":
            self.lecteur.suivant()
        elif action == "precedent":
            self.lecteur.precedent()

    def diriger(self, action, son):
        if not son:
            self.panneaux["A"].deplacer(*DIRECTIONS[action])
        elif action in ("haut", "bas"):
            v = self.lecteur.volume // PAS_VOLUME * PAS_VOLUME
            if action == "haut":
                v += PAS_VOLUME
            elif v == self.lecteur.volume:
                v -= PAS_VOLUME
            self.lecteur.regler_son(volume=max(0, min(100, v)), muet=False)
            self.volume_visible = time.monotonic() + 1.5

    def changer_vue(self):
        self.tenu.clear()
        self.panneaux["A"] = self.musique if self.panneaux["A"] is self.file else self.file
        self.file.suivre(self.lecteur.liste, self.lecteur.position)

    def mettre_a_jour(self):
        maintenant = time.monotonic()
        for t in list(self.tenu.values()):
            if maintenant >= t[1]:
                self.diriger(t[0], t[2])
                t[1] = maintenant + arcade.REPETITION_PAS
        if maintenant >= self.prochain_temps:
            self.prochain_temps = maintenant + 0.25
            self.lecteur.demander_temps()
        n, chemin = self.lecteur.position, self.lecteur.chemin
        if n is None or not chemin:
            # Entre deux titres, mpv n'annonce rien un court instant : l'affichage ne change qu'à l'arrêt.
            if not self.lecteur.actif:
                self.en_cours = None
        elif self.en_cours is None or self.en_cours.chemin != chemin or self.file.source is not self.lecteur.liste:
            self.en_cours = EnCours(chemin)
            self.file.suivre(self.lecteur.liste, n)
        self.file.completer()
        self.suivre_hasard(maintenant)
        if self.flash and maintenant > self.flash[2]:
            self.flash = None

    # ---------------------------------------------------------------- Dessin
    def dessiner(self):
        self.ecran.fill(COUL["fond"])
        if self.etat == "titre":
            self.dessiner_titre()
        else:
            zone = pygame.Rect(0, HAUT_TETE, L, self.bas - HAUT_TETE - HAUT_BARRE)
            if self.panneaux["A"] is self.file:
                self.dessiner_en_cours(zone)
            else:
                self.dessiner_musique(zone)
            self.dessiner_barre()
            if time.monotonic() < self.volume_visible:
                self.dessiner_grand_volume()
            elif self.flash:
                texte, coul, _ = self.flash
                img = self.rendu(texte, 26, COUL["fond"], True, L - 200)
                r = img.get_rect(center=(L // 2, self.bas - HAUT_BARRE - 40))
                pygame.draw.rect(self.ecran, coul, r.inflate(40, 20))
                self.ecran.blit(img, r)
        if not self.plein_ecran:
            pygame.draw.rect(self.ecran, COUL["panneau"], (0, self.bas, L, H - self.bas))
            self.texte(self.aide_clavier, 14, COUL["doux"], (L // 2, self.bas + 13), "center")

    def tete(self, titre, aide):
        pygame.draw.rect(self.ecran, COUL["panneau"], (0, 0, L, HAUT_TETE - 6))
        self.texte(titre, 30, COUL["texte"], (24, 10), gras=True, largeur=L - 700)
        self.texte(aide, 20, COUL["doux"], (L - 24, 17), "topright")
        self.texte("Latéral + ↕ : son", 16, COUL["doux"], (L - 445, 20), "topright")
        self.curseur_volume(pygame.Rect(L - 425, 24, 130, 10), 42, 20)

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

    def dessiner_grand_volume(self):
        cadre = pygame.Rect(0, 0, 700, 110)
        cadre.center = (L // 2, self.bas - HAUT_BARRE - 85)
        pygame.draw.rect(self.ecran, COUL["panneau"], cadre)
        pygame.draw.rect(self.ecran, COUL["A"], cadre, 3)
        self.texte("SON", 34, COUL["texte"], (cadre.x + 28, cadre.centery), "midleft", True)
        self.curseur_volume(pygame.Rect(cadre.x + 140, cadre.centery - 10, 400, 16), 84, 40)

    def grande_pochette(self, dossier, zone):
        case = pygame.Rect(0, 0, TAILLE_GRANDE, TAILLE_GRANDE)
        case.center = zone.center
        img = self.grandes.obtenir(dossier)
        if img:
            self.ecran.blit(img, case)
        else:
            pygame.draw.rect(self.ecran, COUL["champ"], case)
            self.texte("♪", 200, COUL["doux"], case.center, "center", True)

    def moities(self, zone):
        gauche = pygame.Rect(zone.x, zone.y, TAILLE_GRANDE + 60, zone.height)
        return gauche, pygame.Rect(gauche.right, zone.y, zone.right - gauche.right, zone.height)

    def dessiner_musique(self, zone):
        p = self.musique
        self.tete("Musique" if p.chemin == self.biblio.racine else os.path.basename(p.chemin or ""),
                  "Start : En cours")
        if p.chargement:
            self.texte("Chargement…", 26, COUL["doux"], zone.center, "center")
        elif p.erreur:
            self.texte(p.erreur, 22, COUL["alerte"], zone.center, "center", largeur=L - 80)
        elif not p.entrees:
            self.texte("Dossier vide", 26, COUL["doux"], zone.center, "center")
        elif p.mode == "grille":
            self.dessiner_grille(p, zone, COUL["A"])
        else:
            gauche, droite = self.moities(zone)
            self.grande_pochette(p.chemin, gauche)
            self.dessiner_liste(p, droite, COUL["A"])

    def dessiner_en_cours(self, zone):
        n = len(self.file.entrees)
        detail = "  ·  au hasard" if self.hasard == self.demande else " (%d titre%s)" % (n, "s" if n > 1 else "")
        self.tete("En cours" + (detail if self.en_cours else ""),
                  "Start : Musique")
        if not self.en_cours:
            self.texte("Rien en lecture", 36, COUL["texte"], (zone.centerx, zone.centery - 190), "center", True)
            self.dessiner_pupitre("A", zone.center)
            return
        gauche, droite = self.moities(zone)
        self.grande_pochette(os.path.dirname(self.en_cours.chemin), gauche)
        self.dessiner_liste(self.file, droite, COUL["A"])

    def dessiner_barre(self):
        haut = self.bas - HAUT_BARRE
        pygame.draw.rect(self.ecran, COUL["panneau"], (0, haut, L, HAUT_BARRE))
        self.dessiner_pupitre("A", (L - 8, haut + HAUT_BARRE // 2), PETIT_PUPITRE, "midright")
        droite = L - 8 - PETIT_PUPITRE[0] - 20          # place restante, à gauche du schéma
        m = self.en_cours
        if not m:
            self.texte("Rien en lecture : choisissez un album, puis « Tout lire », ou « Random »", 26, COUL["doux"],
                       (droite // 2, haut + HAUT_BARRE // 2), "center", largeur=droite - 30)
            return
        case = pygame.Rect(16, haut + 14, 122, 122)
        img = self.pochette(m, case.width)
        if img:
            self.ecran.blit(img, case)
        else:
            pygame.draw.rect(self.ecran, COUL["champ"], case)
            self.texte("♪", 60, COUL["doux"], case.center, "center", True)
        x, lec = case.right + 22, self.lecteur
        self.texte(m.titre, 32, COUL["texte"], (x, haut + 14), gras=True, largeur=droite - x - 260)
        rang = "" if lec.position is None else "  ·  titre %d sur %d" % (lec.position + 1, len(lec.liste))
        if self.hasard == self.demande:
            rang = "  ·  au hasard"
        self.texte(m.dossier + rang, 21, COUL["doux"], (x, haut + 60), largeur=droite - x - 130)
        temps = duree_texte(lec.temps) + (" / " + duree_texte(lec.duree) if lec.duree else "")
        self.texte(temps, 32, COUL["texte"], (droite, haut + 14), "topright", True)
        if lec.pause and self.clignote():
            self.texte("PAUSE", 22, COUL["alerte"], (droite, haut + 60), "topright", True)
        rail = pygame.Rect(x, haut + 108, droite - x, 10)
        pygame.draw.rect(self.ecran, COUL["champ"], rail)
        if lec.duree:
            pygame.draw.rect(self.ecran, COUL["A"],
                             (rail.x, rail.y, int(rail.width * min(1.0, lec.temps / lec.duree)), rail.height))
