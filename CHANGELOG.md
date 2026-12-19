# Changelog

Toutes les modifications notables de ce projet sont documentées dans ce fichier.  
Le format est inspiré de *Keep a Changelog* et le versionnement suit une logique sémantique pragmatique.

## [0.2.0] – 2026-12-19

### Modifié

- La recherche porte sur les dossiers déjà parcourus (artistes, albums, titres), sans médiathèque Kodi.
- L'appui long ne relit les sous-dossiers que dans un artiste ou un album ; un grand dossier comme la racine n'est relu qu'à son niveau.
- Délai d'attente porté à 2 minutes pour lister un grand dossier.

### Corrigé

- Une vue lente à charger ne remplace plus celle demandée entre-temps.
- Un échec de relecture ne vide plus la mémoire du dossier.

## [0.1.0] – 2026-12-19

### Ajouté

- Première version : télécommande Kodi en une page HTML, pensée pour une tablette tactile.
- Onglets « En cours », « Musique » (navigation par dossiers) et « Recherche ».
- Vue « En cours » : grande pochette, liste de lecture repliable, fader de volume.
- Vue album : pochette et liste des titres côte à côte.
- Vignettes des albums gardées sur l'appareil (IndexedDB), même après redémarrage.
- Barre alphabétique et curseur de défilement façon fader.
- Position de défilement retenue pour chaque dossier.
- Relecture ciblée d'un dossier par appui long (3 s), avec bilan des changements.
- Seize thèmes de couleurs, avec choix aléatoire au démarrage en option.
