# Musse-Zik

Télécommande [Kodi](https://kodi.tv) pour la musique, en une seule page HTML, pensée pour une tablette tactile (1280×800, à l'horizontale).

Elle parcourt la musique **par dossiers** (sans médiathèque Kodi) et pilote la lecture via l'interface JSON-RPC de Kodi.

## Fonctions

- **En cours** : grande pochette (vignette Kodi ou image `cover.jpg` / `folder.jpg` du dossier), liste de lecture repliable, barre de progression.
- **Musique** : navigation dans les dossiers, en vignettes ou en liste ; un album s'ouvre avec sa pochette et ses titres.
- **Recherche** d’artistes, d’albums et de titres dans toute la musique, lue en arrière-plan (sans médiathèque Kodi).
- Fader de volume, bouton muet, commandes ⏮ ⏹ ⏯ ⏭.
- Barre alphabétique (articles « the », « le », « la », « les », « l' » ignorés, comme Kodi) et curseur de défilement façon fader.
- Vignettes, dossiers et positions de défilement gardés sur l'appareil.
- Relecture ciblée d'un dossier par appui long (option des paramètres).
- Choix de la source, **Kodi ou Borne** (paramètres, section « Arcade ») : la même télécommande pilote aussi [Musse-Zik Solo](arcade/README.md#mode-solo) sur la borne, avec un bouton « Random ».
- **Mode spectateur** (option des paramètres) : suit la partie de [Musse-Zik Arcade](arcade/README.md) en plein écran, une moitié par joueur.
- Seize thèmes de couleurs.
- **Table de mixage** (option des paramètres, section « Mixage ») : Master, piste A (la musique) et piste B (pas encore reliée). Le volume envoyé à Kodi vaut Master × piste A.

## Captures d'écran

Prises sur la tablette (1280×800).

### En cours

Grande pochette, liste de lecture avec le morceau joué en surbrillance, curseur de défilement façon fader. La flèche au centre masque la liste.

![En cours](captures/en-cours.jpg)

![En cours, liste de lecture masquée](captures/en-cours-repliee.jpg)

### Musique

Dossiers en vignettes (pochettes trouvées dans chaque dossier), barre alphabétique à gauche pour sauter à une lettre.

![Musique : dossiers en vignettes et barre alphabétique](captures/musique.jpg)

Un album s'ouvre avec sa pochette et ses titres ; « ▶ Tout lire » lance tout l'album, un titre touché lance la lecture à partir de lui.

![Vue d'un album](captures/album.jpg)

### Recherche

Dans toute la musique (noms de dossiers et de morceaux), sans médiathèque Kodi.

![Recherche « dub »](captures/recherche.jpg)

### Paramètres et thèmes

![Paramètres](captures/parametres.jpg)

![Choix du thème](captures/themes.jpg)

| Thème clair | Thème « Pouêt » |
|---|---|
| ![Thème clair Latte Vanille](captures/theme-clair.jpg) | ![Thème Chewing-gum Océan](captures/theme-pouet.jpg) |

## Utilisation

1. Dans Kodi : *Paramètres → Services → Contrôle* → activer « Autoriser le contrôle à distance via HTTP » (port 8080 par défaut), avec un nom d'utilisateur et un mot de passe.
2. Adapter l'adresse de Kodi dans `index.html` :
   ```js
   const APPAREILS = {
     kodi: { nom: "Kodi", adresse: "http://192.168.1.58:8080", … },
   ```
   Pour commander aussi la borne, adapter de même son adresse dans `APPAREILS`.
3. Conseillé pour une grande collection : monter le partage du NAS dans le système de Kodi (sous LibreELEC, unité `.mount` dans `/storage/.config/system.d/`) et l’ajouter comme source locale. Lister des centaines de dossiers passe alors de plusieurs dizaines de secondes (`smb://`) à moins d’une seconde.
4. Ouvrir `index.html` dans une vue web qui fournit l'identification HTTP de Kodi (c'est le cas du menu de la tablette pour lequel elle a été écrite).

Une version installable comme interface web de Kodi (accessible depuis n'importe quel navigateur du réseau) est prévue.

## Musse-Zik Arcade

Le dossier [`arcade/`](arcade/) contient un second programme : un lecteur de musique façon jeu d'arcade pour une borne RetroPie à deux joueurs (Python + pygame). Écran coupé en deux pistes A et B, mode solo ou « relais » à deux. Voir son [README](arcade/README.md).

## Licence

GPL v3 — voir [LICENSE](LICENSE).

💡 Pourquoi ce projet est-il sous licence libre ?

Ce projet s'inscrit dans la philosophie du logiciel libre, promue par des associations comme [April](https://www.april.org).

Le partage des connaissances et des outils est essentiel pour une société numérique plus juste et transparente.
