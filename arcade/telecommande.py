# -*- coding: utf-8 -*-
# Liaison avec la télécommande de la tablette : elle commande le Solo, ou regarde la partie de l'Arcade.
# Petit serveur HTTP qui répond comme Kodi (JSON-RPC), pour les seules commandes utilisées par la télécommande :
# parcourir la musique, lancer la lecture, la piloter. Rien n'est modifiable, rien n'est lisible hors du dossier
# de musique. Pas de mot de passe : à réserver au réseau de la maison.
import ipaddress
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote, unquote_to_bytes, urlsplit

from arcade import EXT_AUDIO, EXT_IMAGE

RELECTURE = 60                  # un dossier lu depuis plus longtemps est relu sur le NAS (en secondes)
TAILLE_MAX = 8 * 1024 * 1024    # demande la plus longue acceptée (listes de titres)
TYPES_IMAGE = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}


class Refus(Exception):
    pass


def instant(s):
    s = max(0, int(s or 0))
    return {"hours": s // 3600, "minutes": s % 3600 // 60, "seconds": s % 60, "milliseconds": 0}


def origine_permise(origine):
    """Page ouverte depuis un fichier ou depuis le réseau de la maison ; refusée depuis un site d'Internet."""
    if not origine or origine in ("null", "file://"):
        return True
    hote = urlsplit(origine).hostname or ""
    if hote == "localhost" or hote.endswith(".local"):
        return True
    try:
        return ipaddress.ip_address(hote).is_private
    except ValueError:
        return False


class Base:
    """Réponses aux demandes JSON-RPC et contrôle des chemins, communs au Solo et à l'Arcade."""

    def __init__(self, app):
        self.app = app
        self.methodes = {}

    def chemin(self, brut):
        """Chemin contrôlé : toujours dans le dossier de musique."""
        racine = self.app.biblio.racine
        if not isinstance(brut, str) or any(c in brut for c in "\0\r\n"):
            raise Refus("Chemin incorrect")
        c = os.path.normpath(brut)
        if c != racine and not c.startswith(racine.rstrip("/") + "/"):
            raise Refus("Hors du dossier de musique")
        return c

    def repondre(self, demande):
        numero = demande.get("id") if isinstance(demande, dict) else None
        try:
            if not isinstance(demande, dict):
                raise Refus("Demande incorrecte")
            methode = self.methodes.get(demande.get("method"))
            if not methode:
                return {"jsonrpc": "2.0", "id": numero, "error": {"code": -32601, "message": "Commande inconnue"}}
            p = demande.get("params") or {}
            if not isinstance(p, dict):
                raise Refus("Demande incorrecte")
            return {"jsonrpc": "2.0", "id": numero, "result": methode(p)}
        except Refus as e:
            return {"jsonrpc": "2.0", "id": numero, "error": {"code": -32602, "message": str(e)}}


class Spectateur(Base):
    """Arcade : la tablette regarde la partie, sans pouvoir la commander."""

    def __init__(self, app):
        super().__init__(app)
        self.session = "%x" % int(time.time() * 1000)
        self.images = {}                # dossier -> adresse de la pochette, ou None (aucune, ou pas encore trouvée)
        self.methodes = {"JSONRPC.Ping": lambda p: "pong", "MusseZik.Partie": self.partie}

    def image(self, dossier):
        if dossier not in self.images:
            self.images[dossier] = None

            def chercher():
                try:
                    source = self.app.vignettes._trouver_image(dossier)
                except OSError:
                    self.images.pop(dossier, None)          # NAS momentanément absent : réessayé
                    return
                if source:
                    self.images[dossier] = "/vfs/" + quote(os.fsencode(source), safe="")
            threading.Thread(target=chercher, daemon=True).start()
        return self.images.get(dossier)

    def morceau(self, m):
        if not m:
            return None
        return {"joueur": m.joueur, "titre": m.titre, "dossier": m.dossier, "duree": m.duree,
                "image": self.image(os.path.dirname(m.chemin))}

    def partie(self, p):
        app, fin = self.app, self.app.fin
        en_cours = self.morceau(app.en_cours)
        if en_cours:
            en_cours["temps"] = app.lecteur.ecoule()
        return {"session": self.session, "etat": app.etat, "tour": app.tour, "score": app.enchaines,
                "joueurs": {j: {"present": j in app.actifs, "elimine": j in app.elimines} for j in "AB"},
                "enCours": en_cours, "suivant": self.morceau(app.suivant),
                "fin": {"raison": fin[0], "score": fin[2], "dernier": fin[4].titre if fin[4] else None}
                if app.etat == "fin" and fin else None}


class Commandes(Base):
    """Solo : les méthodes de Kodi connues de la télécommande."""

    def __init__(self, app):
        super().__init__(app)
        self.attente = []               # liste préparée par Playlist.Add, lancée par Player.Open
        self.dossier = None             # ou dossier complet à lire
        self.lus = {}
        self.methodes = {
            "JSONRPC.Ping": lambda p: "pong",
            "Files.GetSources": self.sources,
            "Files.GetDirectory": self.lister,
            "AudioLibrary.GetArtists": lambda p: {"artists": []},     # pas de médiathèque : dossiers seulement
            "Player.GetActivePlayers": lambda p: [{"playerid": 0, "type": "audio"}] if app.lecteur.actif else [],
            "Player.GetItem": self.titre,
            "Player.GetProperties": self.proprietes,
            "Player.PlayPause": self.pause,
            "Player.Stop": self.stop,
            "Player.GoTo": self.aller,
            "Player.Seek": self.chercher,
            "Player.Open": self.lancer,
            "Playlist.Clear": self.vider,
            "Playlist.Add": self.ajouter,
            "Playlist.GetItems": self.liste,
            "Application.GetProperties": self.application,
            "Application.SetVolume": self.volume,
            "Application.SetMute": self.muet,
            "MusseZik.Hasard": self.hasard,                             # propre à la borne
        }

    # ---------------------------------------------------------------- Chemins
    def audio(self, brut):
        c = self.chemin(brut)
        if not c.lower().endswith(EXT_AUDIO):
            raise Refus("Ce n'est pas un titre")
        return c

    # ---------------------------------------------------------------- Dossiers
    def sources(self, p):
        racine = self.app.biblio.racine
        if not os.path.isdir(racine):
            raise Refus("Dossier de musique introuvable")
        return {"sources": [{"file": racine.rstrip("/") + "/", "label": "Musique"}]}

    def lister(self, p):
        d = self.chemin(p.get("directory"))
        maintenant = time.monotonic()
        if maintenant - self.lus.get(d, -RELECTURE) >= RELECTURE:
            with self.app.biblio.verrou:
                self.app.biblio.cache.pop(d, None)
            self.lus[d] = maintenant
        try:
            l = self.app.biblio.lister(d)
        except OSError as e:
            self.lus.pop(d, None)
            raise Refus("Dossier illisible : %s" % (e.strerror or e))
        base = d.rstrip("/") + "/"
        return {"files": [{"file": base + n + "/", "label": n, "filetype": "directory"} for n in l["d"]] +
                         [{"file": base + n, "label": n, "filetype": "file"} for n in l["m"] + l["i"]]}

    # ---------------------------------------------------------------- État
    @staticmethod
    def element(chemin):
        nom = os.path.basename(chemin)
        return {"file": chemin, "label": nom, "title": os.path.splitext(nom)[0],
                "artist": [os.path.basename(os.path.dirname(chemin))], "type": "song"}

    def titre(self, p):
        lec = self.app.lecteur
        c = lec.chemin
        if not lec.actif or not c:
            return {"item": None}
        return {"item": dict(self.element(c), duration=int(lec.duree or 0), thumbnail="", art={})}

    def proprietes(self, p):
        lec, n = self.app.lecteur, self.app.lecteur.position
        return {"time": instant(lec.temps), "totaltime": instant(lec.duree), "speed": 0 if lec.pause else 1,
                "shuffled": False, "repeat": "off", "position": -1 if n is None else n,
                "hasard": self.app.au_hasard_actif(), "titres": len(lec.liste)}

    def liste(self, p):
        return {"items": [self.element(c) for c in list(self.app.lecteur.liste)]}

    def application(self, p):
        return {"volume": self.app.lecteur.volume, "muted": self.app.lecteur.muet}

    # ---------------------------------------------------------------- Lecture
    def vider(self, p):
        self.attente, self.dossier = [], None
        return "OK"

    def ajouter(self, p):
        elements = p.get("item")
        for e in elements if isinstance(elements, list) else [elements]:
            if not isinstance(e, dict):
                raise Refus("Titre incorrect")
            if "directory" in e:
                self.dossier = self.chemin(e["directory"])
            else:
                self.attente.append(self.audio(e.get("file")))
        return "OK"

    def lancer(self, p):
        n = (p.get("item") or {}).get("position") or 0
        titres, dossier = self.attente, self.dossier
        self.attente, self.dossier = [], None
        if dossier:
            self.app.montrer_partie()
            self.app.tout_lire(dossier)
        elif titres:
            if not isinstance(n, int) or not 0 <= n < len(titres):
                raise Refus("Position incorrecte")
            self.app.montrer_partie()
            self.app.lire(titres, n)
        else:
            raise Refus("Rien à lire")
        return "OK"

    def hasard(self, p):
        self.app.montrer_partie()
        self.app.au_hasard()
        return "OK"

    def pause(self, p):
        self.app.lecteur.basculer_pause()
        return "OK"

    def stop(self, p):
        self.app.stopper()
        return "OK"

    def aller(self, p):
        vers, lec = p.get("to"), self.app.lecteur
        if vers == "next":
            lec.suivant()
        elif vers == "previous":
            lec.precedent()
        elif isinstance(vers, int) and 0 <= vers < len(lec.liste):
            lec.aller(vers)
        else:
            raise Refus("Position incorrecte")
        return "OK"

    def chercher(self, p):
        v = p.get("value")
        v = v.get("percentage") if isinstance(v, dict) else None
        if not isinstance(v, (int, float)) or not 0 <= v <= 100:
            raise Refus("Position incorrecte")
        self.app.lecteur.commander("seek", v, "absolute-percent")
        return "OK"

    def volume(self, p):
        v = p.get("volume")
        if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v <= 100:
            raise Refus("Volume incorrect")
        self.app.lecteur.regler_son(volume=v)
        return v

    def muet(self, p):
        v = p.get("mute")
        self.app.lecteur.regler_son(muet=not self.app.lecteur.muet if v == "toggle" else bool(v))
        return self.app.lecteur.muet


class Requete(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version, sys_version = "Musse-Zik", ""
    timeout = 30

    def log_message(self, *a):
        pass

    def entetes(self, code, type_, taille, cache="no-store"):
        self.send_response(code)
        self.send_header("Content-Type", type_)
        self.send_header("Content-Length", str(taille))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        origine = self.headers.get("Origin")
        if origine:
            self.send_header("Access-Control-Allow-Origin", origine)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Max-Age", "3600")
        self.end_headers()

    def refuser(self, code):
        self.close_connection = True
        self.send_response(code)
        self.send_header("Content-Length", "0")
        self.send_header("Connection", "close")
        self.end_headers()

    def do_OPTIONS(self):
        if not origine_permise(self.headers.get("Origin")):
            return self.refuser(403)
        self.entetes(200, "text/plain", 0)

    def do_POST(self):
        # Le type JSON oblige les navigateurs à demander d'abord la permission (do_OPTIONS).
        if not origine_permise(self.headers.get("Origin")) or \
                self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
            return self.refuser(403)
        if urlsplit(self.path).path != "/jsonrpc":
            return self.refuser(404)
        try:
            taille = int(self.headers.get("Content-Length", ""))
        except ValueError:
            return self.refuser(411)
        if not 0 <= taille <= TAILLE_MAX:
            return self.refuser(413)
        try:
            demande = json.loads(self.rfile.read(taille).decode("utf-8"))
        except ValueError:
            return self.refuser(400)
        corps = json.dumps(self.server.commandes.repondre(demande)).encode("ascii")
        self.entetes(200, "application/json", len(corps))
        self.wfile.write(corps)

    def do_GET(self):
        """Images des dossiers : /vfs/<chemin encodé>, comme Kodi."""
        if not origine_permise(self.headers.get("Origin")):
            return self.refuser(403)
        chemin = self.path.split("?")[0]
        if not chemin.startswith("/vfs/"):
            return self.refuser(404)
        try:
            c = self.server.commandes.chemin(os.fsdecode(unquote_to_bytes(chemin[5:])))
            type_ = TYPES_IMAGE.get(os.path.splitext(c)[1].lower())
            if not type_ or not c.lower().endswith(EXT_IMAGE):
                raise Refus
            f = open(c, "rb")
        except (Refus, OSError, ValueError):
            return self.refuser(404)
        with f:
            reste = os.fstat(f.fileno()).st_size
            self.entetes(200, type_, reste, "private, max-age=3600")
            while reste > 0:
                bloc = f.read(min(65536, reste))
                if not bloc:
                    self.close_connection = True
                    break
                self.wfile.write(bloc)
                reste -= len(bloc)


class Serveur(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        pass                    # tablette partie en cours de réponse


def demarrer(app, port, commandes=Commandes):
    """Ouvre le serveur en arrière-plan ; renvoie None si le port est déjà pris."""
    try:
        s = Serveur(("", port), Requete)
    except OSError:
        return None
    s.commandes = commandes(app)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s
