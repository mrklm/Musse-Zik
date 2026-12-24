# Musse-Zik Arcade

Lecteur de musique façon jeu d'arcade, pour une borne RetroPie à deux joueurs.

L'écran est coupé verticalement : la **piste A** (joueur A, manette 1) à gauche, la **piste B** (joueur B, manette 2) à droite. Le bandeau du haut montre la pochette et le décompte du morceau en cours. Chaque joueur parcourt la musique en mosaïque de pochettes (ou en liste dans un album).

## Déroulé

1. Logo, schéma des commandes de la borne, puis **PUSH START**.
2. **Solo** : choisissez un morceau, il se joue ; le bandeau du haut affiche le décompte du temps restant pour mettre le morceau suivant.
3. **À deux (relais)** : le second joueur rejoint avec Start. Celui qui n'a pas mis le morceau en cours doit préparer le suivant ; les rôles s'échangent à chaque morceau.
4. **GAME OVER d'un joueur** (à deux) : si le joueur qui devait préparer le suivant ne l'a pas fait à temps, c'est le silence et GAME OVER pour lui seul. L'autre continue seul : il relance la musique et met un morceau en attente. Le joueur éliminé revient avec Start : le morceau en attente est annulé et c'est à lui de préparer le suivant ; le relais reprend.
5. **GAME OVER général** : quand le dernier joueur en jeu laisse passer le silence, la partie est perdue. L'écran affiche le nombre de morceaux enchaînés ; Start relance une partie.

Start + bouton latéral (ou Échap au clavier) : quitter.

## Commandes

| Manette | Action |
|---|---|
| Joystick | se déplacer |
| Bouton haut gauche | choisir (morceau) / ouvrir (dossier) |
| Bouton bas gauche | ouvrir le dossier |
| Bouton bas droite | remonter |
| Bouton latéral + joystick haut / bas | son |
| Les deux boutons latéraux ensemble | passer au morceau préparé |
| Start + bouton latéral | quitter |

Au clavier (essais sur PC) : joueur A = Z Q S D, E, X, C, F1 ; joueur B = flèches, Entrée, Maj droite, Retour arrière, F2. Son : Tab (A) ou Fin (B) + haut / bas.

### Spectateurs sur la tablette

Avec l'option « Mode spectateur Musse-Zik Arcade » de la [télécommande](../README.md), la tablette affiche la partie : une moitié d'écran par joueur, avec les pochettes du morceau en cours et du suivant.

## Mode Solo

`./lancer.sh --solo` : un simple lecteur, sans jeu ni décompte, sur le modèle de la télécommande de la tablette. Il nécessite `mpv`. Les deux manettes le commandent.

- **▶ Tout lire**, en tête de chaque dossier, lance l'album (ou tous les albums d'un artiste).
- **⚄ Random**, en tête de la musique, lit sans fin des titres tirés au hasard ; choisir un album ou un titre y met fin.
- Un titre choisi lance l'album à partir de ce titre.
- La lecture continue pendant que vous parcourez la musique ; Start affiche « En cours » (grande pochette et liste de lecture), puis ramène à la musique.

| Manette | Action |
|---|---|
| Joystick | se déplacer |
| Bouton haut gauche | choisir |
| Bouton haut milieu / haut droite | titre précédent / suivant |
| Bouton bas gauche | tout lire (le dossier sélectionné, ou l'album ouvert) |
| Bouton bas milieu | pause |
| Bouton bas droite | retour |
| Start | En cours / Musique |
| Bouton latéral + joystick haut / bas | son |
| Start + bouton latéral | quitter |

Au clavier : flèches, Entrée, Page préc. / Page suiv., T, R (random), Espace, Retour arrière, F1, Fin + haut / bas (son) ; Échap pour quitter.

### Depuis la tablette

Quand le Solo est ouvert, la [télécommande Musse-Zik](../README.md) peut le piloter : choisir « Borne » en haut de l'écran. Les manettes restent actives.

Le Solo répond sur le port 8080 (`telecommande` dans `arcade.json`, 0 pour désactiver), **sans mot de passe** : à réserver au réseau de la maison, ne pas ouvrir ce port sur Internet. Seuls la lecture et le dossier de musique sont accessibles, sans modification possible.

## Installation

Python 3.7 ou plus, pygame (1.9 ou 2), et `mpv` ou `ffplay` pour le son (`ffprobe` pour la durée).

Réglages : copier `arcade.exemple.json` en `arcade.json` et indiquer le dossier de la musique.

```
./lancer.sh              # fenêtre
./lancer.sh --plein-ecran
```

Les vignettes des pochettes (180 px) sont fabriquées au fur et à mesure et gardées dans `~/.cache/musse-zik-arcade/vignettes`.

## Licence

GPL v3 — voir [LICENSE](../LICENSE).

💡 Pourquoi ce projet est-il sous licence libre ?

Ce projet s'inscrit dans la philosophie du logiciel libre, promue par des associations comme [April](https://www.april.org).

Le partage des connaissances et des outils est essentiel pour une société numérique plus juste et transparente.
