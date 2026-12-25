# Soirée du 24 au 25 décembre 2026

Récapitulatif des modifications de la soirée. Le détail par version est dans le [changelog de la télécommande](CHANGELOG.md) et dans [celui de l'Arcade](arcade/CHANGELOG.md).

| Élément | Avant | Après |
|---|---|---|
| Musse-Zik Arcade / Solo (borne) | 0.5.0 | **1.4.0** |
| Télécommande (tablette) | 0.5.0 | **0.7.0** |
| LED de la borne (Arduino Mega) | ancien programme | **`borne-complete.ino`** |

## Arcade (deux joueurs)

- **Son** : bouton latéral + joystick haut / bas, avec un curseur toujours visible. Chaque joueur peut le régler. Le niveau est gardé d'un morceau à l'autre (1.0.0).
- **Passer au morceau préparé** : les deux boutons latéraux pressés ensemble (1.1.0).
- **Spectateurs** : la tablette peut suivre la partie, sans pouvoir la commander (1.2.0).
- **Alphabet** le long des dossiers, à gauche pour le joueur A, à droite pour le joueur B (1.3.0).
- **Schéma des commandes** en petit, toujours visible (0.8.0).

## Solo

- **Random** : lecture sans fin de titres tirés au hasard dans toute la musique (0.6.0).
- **Commande depuis la tablette**, par le réseau de la maison (0.7.0).
- **Schéma des commandes** en petit, dans la barre de lecture (0.8.0).
- **Son** : bouton latéral + joystick haut / bas ; le curseur de la tablette suit (0.9.0). Même bouton de fader que la télécommande (0.9.1).
- **Alphabet** à gauche des dossiers (1.4.0).

## Commun à l'Arcade et au Solo

- Les noms commençant par une lettre accentuée sont classés à leur place, plus après le Z (1.3.0).

## Télécommande

- **Choix de l'appareil** commandé, « Kodi » ou « Borne », et bouton « Random » pour la borne (0.6.0).
- **Mode spectateur Musse-Zik Arcade** : option des paramètres, désactivée par défaut. L'écran se partage entre les joueurs A et B, avec les pochettes du morceau en cours et du suivant (0.7.0).

## Combinaisons de la borne

| Combinaison | Action |
|---|---|
| Bouton latéral + joystick haut / bas | son |
| Les deux boutons latéraux ensemble | passer au morceau préparé (Arcade) |
| Start + bouton latéral | quitter |

## LED de la borne

Programme de l'Arduino Mega 2560 : [`arduino/borne-complete/borne-complete.ino`](arduino/borne-complete/borne-complete.ino). Bibliothèque nécessaire : *Adafruit NeoPixel*.

Il commande deux bandeaux de 16 LED WS2812B, 12 LED rouges et le masque de Ganesh. Un poussoir fait défiler les modes :

1. vagues rouges ;
2. vagues rouges avec des éclats blancs ;
3. vagues rouges et blanches ;
4. mandala indien ;
5. éteint (le 3e œil du masque reste allumé).

À l'allumage, la borne reprend le dernier mode animé.

| Élément | Broches |
|---|---|
| Bandeaux (données) | 22 et 23 |
| Poussoir | 24, vers GND |
| LED rouges, côté gauche de haut en bas | 6, 4, 2 |
| LED rouges, côté droit de haut en bas | 7, 5, 3 |
| LED rouges, façade de gauche à droite | 9, 11, 13, 12, 10, 8 |
| Masque : 3e œil, œil gauche, œil droit | A12, A13, A14 (ou A11) |

Autres fichiers :

- [`arduino/NOTES-LEDS.md`](arduino/NOTES-LEDS.md) : notes de câblage et points restant à faire.
- [`arduino/sauvegarde-mega/`](arduino/sauvegarde-mega/) : contenu de la carte avant remplacement (un programme d'horloge de 2017), relu sur la Mega. `mega-actuel.hex` est le programme, `mega-eeprom.hex` la mémoire EEPROM, vide.

Points à respecter :

- Bandeaux alimentés en **5 V**, jamais directement par une tension plus élevée. Le programme limite leur courant à 1500 mA.
- Les masses (−) de l'alimentation, des bandeaux et de l'Arduino sont reliées ensemble.
- Une résistance de 330 Ω est recommandée en série avec chaque LED rouge, et de 330 à 470 Ω sur le fil de données de chaque bandeau.
