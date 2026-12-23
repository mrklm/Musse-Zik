# Musse-Zik Arcade

Lecteur de musique façon jeu d'arcade, pour une borne RetroPie à deux joueurs.

L'écran est coupé verticalement : la **piste A** (joueur A, manette 1) à gauche, la **piste B** (joueur B, manette 2) à droite. Le bandeau du haut montre la pochette et le décompte du morceau en cours. Chaque joueur parcourt la musique en mosaïque de pochettes (ou en liste dans un album).

## Déroulé

1. Logo, schéma des commandes de la borne, puis **PUSH START**.
2. **Solo** : choisissez un morceau, il se joue ; le bandeau du haut affiche le décompte du temps restant pour mettre le morceau suivant.
3. **À deux (relais)** : le second joueur rejoint avec Start. Celui qui n'a pas mis le morceau en cours doit préparer le suivant ; les rôles s'échangent à chaque morceau.
4. **GAME OVER d'un joueur** (à deux) : si le joueur qui devait préparer le suivant ne l'a pas fait à temps, c'est le silence et GAME OVER pour lui seul. L'autre continue seul : il relance la musique et met un morceau en attente. Le joueur éliminé revient avec Start : le morceau en attente est annulé et c'est à lui de préparer le suivant ; le relais reprend.
5. **GAME OVER général** : quand le dernier joueur en jeu laisse passer le silence, la partie est perdue. L'écran affiche le nombre de morceaux enchaînés ; Start relance une partie.

Start + Select (ou Échap au clavier) : quitter.

## Commandes

| Manette | Action |
|---|---|
| Joystick | se déplacer |
| Bouton haut gauche | choisir (morceau) / ouvrir (dossier) |
| Bouton bas gauche | ouvrir le dossier |
| Bouton bas droite | remonter |

Au clavier (essais sur PC) : joueur A = Z Q S D, E, X, C, F1 ; joueur B = flèches, Entrée, Maj droite, Retour arrière, F2.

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
