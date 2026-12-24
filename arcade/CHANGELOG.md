# Changelog

## [1.4.0] – 2026-12-25

### Ajouté

- Solo : alphabet à gauche des dossiers, comme dans l'Arcade.

## [1.3.0] – 2026-12-25

### Ajouté

- Arcade : alphabet le long des dossiers de chaque joueur (à gauche pour A, à droite pour B), avec la lettre du dossier choisi mise en évidence.

### Corrigé

- Les noms commençant par une lettre accentuée sont rangés à leur place (Élodie avec les E), plus après le Z.

## [1.2.0] – 2026-12-24

### Ajouté

- Arcade : la tablette peut suivre la partie (mode spectateur de la télécommande 0.7.0), sans pouvoir la commander.

## [1.1.0] – 2026-12-24

### Ajouté

- Arcade : les deux boutons latéraux pressés ensemble passent tout de suite au morceau préparé.

## [1.0.0] – 2026-12-24

### Ajouté

- Arcade : réglage du son avec bouton latéral + joystick haut / bas, comme en mode Solo ; le niveau est affiché dans le bandeau du haut.

## [0.9.1] – 2026-12-24

### Modifié

- Solo : curseur du son avec le même bouton de fader que la télécommande.

## [0.9.0] – 2026-12-24

### Ajouté

- Solo : réglage du son avec bouton latéral + joystick haut / bas. Le niveau est toujours affiché en haut, et le curseur de la tablette suit.

### Modifié

- Textes à l'écran : « bouton latéral » au lieu de « Select ».

## [0.8.0] – 2026-12-24

### Ajouté

- Schéma des commandes en petit, toujours visible : en haut à droite dans l'Arcade, dans la barre de lecture en mode Solo.

## [0.7.0] – 2026-12-24

### Ajouté

- Solo : commande depuis la télécommande Musse-Zik de la tablette (0.6.0 ou plus), par le réseau de la maison. Port réglable (`telecommande`, 8080 par défaut, 0 pour désactiver).

## [0.6.0] – 2026-12-24

### Ajouté

- Solo : « Random », en tête de la musique (touche R au clavier), lit sans fin des titres tirés au hasard dans toute la musique.

## [0.5.0] – 2026-12-23

### Ajouté

- Mode Solo (`--solo`), sans jeu, comme la télécommande de la tablette : « Tout lire » pour un album ou un artiste, lecture à partir d'un titre, vue « En cours » avec la liste de lecture, pause, précédent et suivant.

## [0.4.0] – 2026-12-23

### Ajouté

- Schéma des commandes de la borne sur chaque écran « PUSH START » : titre, joueur absent ou éliminé, GAME OVER (suit les réglages de `arcade.json`).

## [0.3.0] – 2026-12-22

### Ajouté

- GAME OVER par joueur à deux : celui qui n'a pas choisi à temps est éliminé, l'autre continue seul et relance la musique.
- Retour d'un joueur éliminé avec Start : le morceau en attente est annulé et c'est à lui de préparer le suivant.
- Liserets séparés au milieu de l'écran, entre les deux joueurs.

## [0.2.1] – 2026-12-22

### Modifié

- Couleurs des joueurs : A en bleu, B en rouge.
- Liseret aux couleurs du joueur autour de chaque moitié d'écran.

## [0.2.0] – 2026-12-22

### Ajouté

- Pochette du morceau en cours dans le bandeau du haut.
- Écran GAME OVER quand aucun morceau suivant n'a été choisi : raison, dernier morceau et nombre de morceaux enchaînés ; Start relance une partie.

### Retiré

- Joker (morceau tiré au hasard) et compteur de retards : sans morceau suivant, c'est le silence.

## [0.1.0] – 2026-12-22

### Ajouté

- Écran titre (logo, PUSH START), écran coupé en deux pistes A et B.
- Navigation dans la musique en mosaïque de pochettes ou en liste, au joystick ou au clavier.
- Solo : morceau en cours avec décompte, choix du morceau suivant.
- À deux : mode relais, joker tiré au hasard et compteur de retards.
- Vignettes des pochettes fabriquées en arrière-plan et gardées sur disque.
