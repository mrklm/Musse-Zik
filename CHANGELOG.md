# Changelog

Toutes les modifications notables de ce projet sont documentées dans ce fichier.  
Le format est inspiré de *Keep a Changelog* et le versionnement suit une logique sémantique pragmatique.

## [0.7.2] – 2026-12-25

### Corrigé

- Dossier d'un artiste contenant aussi des morceaux en vrac : ses albums s'affichent de nouveau comme des dossiers (vignettes ou liste, selon le réglage), suivis des morceaux, et non plus dans une liste de titres.

## [0.7.1] – 2026-12-25

### Modifié

- Le choix de la source, « Kodi » ou « Borne », passe de la barre du haut aux paramètres, section « Arcade ». Le message « ne répond pas » indique où la changer.

### Corrigé

- Au démarrage, un onglet touché pendant l'attente de l'appareil n'est plus remplacé par « Musique » ou « En cours ».

## [0.7.0] – 2026-12-24

### Ajouté

- Paramètres : option « Mode spectateur Musse-Zik Arcade » (désactivée par défaut). Quand l'Arcade (1.2.0 ou plus) est ouvert sur la borne, l'écran se partage entre les joueurs A et B, avec les pochettes du morceau en cours et du suivant.

## [0.6.0] – 2026-12-24

### Ajouté

- Choix de l'appareil commandé, « Kodi » ou « Borne » (Musse-Zik Solo, à partir d'Arcade 0.7.0), dans la barre du haut. Dossiers, pochettes et recherche sont mémorisés séparément.
- Borne : bouton « Random » (lecture au hasard sans fin).

## [0.5.0] – 2026-12-21

### Ajouté

- Paramètres : section « Mixage » avec la case « Table de mixage », qui affiche un bouton en haut.
- Table de mixage : faders verticaux (même capuchon que les barres de défilement) Master, piste A (la musique) et piste B (pas encore reliée). Volume envoyé à Kodi = Master × piste A ; le curseur du bas règle le Master.

## [0.4.3] – 2026-12-20

### Ajouté

- Vue d'un album : flèche pour masquer la liste des titres, comme dans « En cours » (toujours dépliée à l'ouverture).

## [0.4.2] – 2026-12-20

### Corrigé

- Au lancement d'un album, « En cours » ne s'efface plus un instant (« Rien en lecture ») avant de se reconstruire.

## [0.4.1] – 2026-12-19

### Corrigé

- « En cours » : avec des titres très longs, la liste débordait de l'écran et la flèche pour masquer la liste de lecture disparaissait.

## [0.4.0] – 2026-12-19

### Ajouté

- Lecture complète de la musique en arrière-plan pour la recherche (index des dossiers et morceaux gardé dans IndexedDB) : lancée seule au démarrage si elle n'a jamais abouti ou si le dossier par défaut a changé, reprise après fermeture, relançable dans les paramètres.
- La recherche porte sur toute la musique ; au-delà de 80 résultats, le nombre total est indiqué.

### Corrigé

- Les listes de lecture (.m3u) et archives ne sont plus présentées comme des dossiers.

## [0.3.0] – 2026-12-19

### Modifié

- Les dossiers sont demandés à Kodi en simple liste de fichiers (et non « en tant que musique ») : la racine de 739 dossiers se liste en 0,7 s au lieu de 11 s sur un partage monté. Les fichiers audio sont toujours triés par la télécommande.

## [0.2.1] – 2026-12-19

### Modifié

- « Relire tous les dossiers » ne relit plus que les listes : pochettes et vignettes déjà trouvées sont gardées (seuls les dossiers sans image sont cherchés à nouveau).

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
