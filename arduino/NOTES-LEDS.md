# LED de la borne d'arcade

> Notes de travail, dans l'ordre où elles ont été prises. Les parties 6 et 7 décrivent l'installation actuelle ; les parties 1 à 5 sont antérieures. Seul `borne-complete.ino` est dans ce dépôt, pas les autres programmes cités.

État au 25/12/2026 : **résistances de 330 Ω posées le 24/12/2026** sur toutes les LED et sur les fils de données des 2 bandeaux.

## Existant

- Arduino Mega 2560, LED câblées en direct sur les broches, **sans résistance**.
- 12 LED rouges : broches 2 à 13 (PWM, luminosité réglable).
- 1 LED multicolore : broches 65, 66, 67 (marquées A11, A12, A13), allumé ou éteint seulement. Couleur de chaque broche : à relever.
- Programme d'origine : `15 leds aleatoir.ino` (à garder).
- Nouveau programme : `leds-borne.ino`, piloté en USB par le Raspberry. Il compile, mais n'a pas été essayé sur le Mega.

## 1. Ajouter les résistances (avant tout le reste)

- [ ] 15 résistances de **330 Ω** (1/4 W) : une par LED rouge, une par couleur de la multicolore.
- [ ] Une résistance **par LED**, en série, d'un côté ou de l'autre. Pas une seule résistance commune.
- [ ] Alimentation du Mega débranchée pendant le câblage.

Calcul (LED rouge, environ 2 V) : (5 − 2) / 330 = 9 mA par LED. Le tout fait environ 130 mA, sous le maximum de 200 mA du Mega. Avec 220 Ω, on frôlerait les 200 mA.

## 2. Essayer le nouveau programme

- [ ] Téléverser `leds-borne.ino` (carte Mega 2560).
- [ ] Moniteur série : 115200 bauds, « Nouvelle ligne ».
- [ ] `C 1`, `C 2`, `C 4` : noter les couleurs. Si deux couleurs s'allument à la fois, mettre `MULTI_INVERSEE` à `true`.
- [ ] `N 1` à `N 12` : noter l'ordre et l'emplacement des LED rouges.

| Ordre | Couleur |
|---|---|
| C 1 (broche 65) | |
| C 2 (broche 66) | |
| C 4 (broche 67) | |

## 3. Relier à la borne

- [ ] Câble USB entre le Mega et le Raspberry de la borne.
- [ ] Musse-Zik Arcade : bleu ou rouge selon le joueur, compte à rebours sur les LED rouges en fin de morceau.

## 4. Projet : 4 bandeaux de 16 LED commandées une par une (64 LED)

**Choix retenu : bandeaux 3 fils WS2812B.** Dans tous les cas, le Mega actuel suffit, sans Uno ni Nano en plus. Un Uno séparé reste possible (même puce que le Nano), avec son propre port USB.

**LED adressables (WS2812B, 5 V)**
- 1 seule broche pour les 64 LED, bandeaux à la suite.
- Alimentation 5 V séparée, 4 A ou plus (64 × 60 mA = 3,8 A en blanc à fond). Ne pas les alimenter par l'Arduino.
- Masses de l'alimentation et de l'Arduino reliées ensemble.
- Résistance de 330 à 470 Ω sur le fil de données, condensateur de 1000 µF sur l'alimentation.
- Programme : l'envoi aux LED bloque la réception série environ 2 ms, donc attendre la réponse « ok » avant l'ordre suivant.

**LED simples, une couleur**
- 64 sorties directes : impossible sur un Uno ou un Nano (une vingtaine de broches), et insuffisant sur le Mega (55 broches libres au mieux).
- Un circuit **MAX7219** pilote exactement 64 LED avec 3 broches. Une seule résistance règle le courant de toutes les LED.
- Câblage en matrice 8 × 8 ; luminosité commune aux 64 LED.

### Câblage des WS2812B

- [ ] Alimentation 5 V, 5 A (3,8 A au maximum, plus une marge).
- [ ] +5 V et masse amenés de l'alimentation à **chaque** bandeau, en parallèle.
- [ ] Données : broche 6 de l'Arduino → résistance 330 à 470 Ω → DIN du 1er bandeau, puis DOUT → DIN du suivant. Respecter le sens des flèches.
- [ ] Masse de l'Arduino reliée à celle de l'alimentation.
- [ ] Condensateur 1000 µF (6,3 V ou plus) entre + et − à l'entrée du 1er bandeau, polarité à respecter.
- [ ] Ne pas relier le +5 V des bandeaux à celui de l'Arduino alimenté en USB.
- [ ] Allumer l'alimentation des bandeaux avant l'Arduino, ou en même temps.
- [ ] Bibliothèque Arduino : Adafruit NeoPixel ou FastLED. Luminosité à limiter dans le programme.

## 5. Bandeaux arrière (Uno)

> Ancien montage, remplacé par la partie 6 (Mega seule, alimentation 10 V et deux modules LM2596).

- Programme : `bandeaux-arriere/bandeaux-arriere.ino` (bibliothèque Adafruit NeoPixel).
- Bandeau 1 : broche 6. Bandeau 2 : broche 7. Poussoir : entre broche **2** et GND, sans résistance.
- Modes : 1 éteint, 2 vagues rouges, 3 rouges + éclat blanc, 4 rouges et blanches, 5 mandala indien (jaune, orange, rouge, violet).
- Disposition en U : bandeau 1 en L, bandeau 2 en L inversé, alimentations et première LED en haut, jonction au milieu en bas.
- ⚠️ **L'alimentation dédiée est en 9 V, 3 A** (et non 5 V) : un bandeau grillé le 24/12/2026. Ne jamais la relier directement aux bandeaux ni à une broche 5V.
- [ ] Ajouter un convertisseur abaisseur 9 V → 5 V pour les bandeaux, réglé à 5,0 V au multimètre avant de les brancher.
- Uno et Mega : en 9 V par leur prise jack.
- [ ] Remplacer ou réparer le bandeau grillé.
- `COURANT_MAX` réglé à 2000 mA : à adapter au convertisseur choisi. À revoir si d'autres bandeaux s'y ajoutent (4 bandeaux : 3,8 A au maximum).

## 6. Programme commun sur la Mega (24/12/2026)

- Programme : `borne-complete/borne-complete.ino` (bibliothèque Adafruit NeoPixel). Essayé sur la borne le 24/12/2026 : tout fonctionne. Il remplacera l'Uno.
- Modes : 1 vagues rouges, 2 rouges + éclat blanc, 3 rouges et blanches, 4 mandala, 5 éteint (le 3e œil reste allumé). L'allumage reprend le dernier mode animé.
- Bandeaux : données sur **22** et **23**, avec 330 Ω en série (posées le 24/12/2026). Poussoir : entre **24** et GND.
- Côté gauche, de haut en bas : 6, 4, 2. Côté droit : 7, 5, 3. Façade, de gauche à droite : 9, 11, 13, 12, 10, 8.
- Masque de Ganesh, corrigé après essai : œil droit sur A14 ou A11, œil gauche sur A13, 3e œil (LED autonome) sur A12. Vérifié sur la borne en mode éteint.
- [x] LED du bas à gauche : bien sur la broche **2** (le plan indiquait la 1), vérifié sur la borne le 25/12/2026.
- [x] Résistances de 330 Ω sur les 14 LED rouges (posées le 24/12/2026, essai réussi le 25/12/2026).
- [x] Alimentation 10 V (remplacée par un bloc 12 V, 2 A le 27/12/2026, voir la partie 10) : un module LM2596 à 8,0 V pour le jack, un autre à 5,0 V pour les bandeaux (en place et réglés, 25/12/2026). Tous les − ensemble, jamais les +.
- [x] Échauffement vérifié le 25/12/2026 : après 20 min en mode 4 (le plus gourmand), les deux modules sont froids au toucher.
- `COURANT_MAX` : 1500 mA pour les bandeaux.
- La Mega contenait un programme d'horloge de 2017, copié dans `sauvegarde-mega/`.
- `leds-borne.ino` et `leds.py` utilisent d'autres ordres USB : le pilotage par Musse-Zik n'est pas repris ici.

## 7. Vitrine sous l'écran et 14 modes (25/12/2026)

> Programme envoyé sur la Mega le 25/12/2026 : envoi vérifié, les 14 modes tiennent 50 images par seconde. Essayé sur la borne le même jour : tout fonctionne.

- 2 bandeaux WS2812B de 16 LED de plus, dans la vitrine des consoles : étage du bas sur **26** (première LED à droite), étage du haut sur **27** (première LED à gauche).
- [x] Sens des deux étages, vu de face : vérifié sur la borne le 25/12/2026 avec `P 3` (bas) et `P 4` (haut) ; la première LED est verte, la dernière rouge.
- [x] 330 Ω sur les deux nouveaux fils de données : contrôlé au multimètre.
- Modes 1 à 4 inchangés, étendus à la vitrine. Nouveaux : 5 vitrine blanc chaud, 6 arc-en-ciel, 7 océan, 8 aurore, 9 feu, 10 néon, 11 pluie verte, 12 balayage, 13 Pac-Man, 14 fête. Éteint devient le mode **15**.
- Poussoir : appui court = mode suivant, appui long (1 s) = éteindre ou rallumer.
- `COURANT_MAX` reste à 1500 mA pour les 4 bandeaux. Les plus gourmands : modes 6 et 10 (environ 1,5 A en continu, d'après la simulation).
- [x] Échauffement du module 5 V vérifié avec les 4 bandeaux : froid après 20 min en mode 6.
- L'intérieur de la vitrine et l'arrière de la borne sont peints en **rouge** : la peinture renvoie peu le vert et le bleu.
- Pour programmer : jack 8 V débranché, 5 V des bandeaux allumé, puis USB. La masse doit relier la Mega aux bandeaux sans passer par le jack.

## 8. 21 modes, adaptés au décor (25/12/2026)

> Envoyé sur la Mega le 25/12/2026 : envoi vérifié, 50 images par seconde dans les 21 modes. Couleurs et vitesses à régler à l'œil. Remplace la liste des modes de la partie 7.

- Décor : fond rouge, choisi et définitif ; étage du haut, Master System 2 **noire** ; étage du bas, PlayStation 1 **grise** (bientôt Super Nintendo grise).
- 1 à 4 : inchangés. 5 à 10 : esprit indien, de plus en plus rapide (lampes à huile, guirlandes, sari, paon, Holi, dhol). 11 à 15 : très colorés et lents (arc-en-ciel, océan, aurore, vitrail, crépuscule). 16 à 21 : très colorés, de plus en plus rapides (Pac-Man, néon, pluie de couleurs, hélice, comètes, bouquet final).
- Éteint : mode **0**, hors de la liste. Appui long (3 s) = éteindre ; éteint, tout appui rallume le dernier mode.
- Réglages du décor, à partir du mode 5 : `FORCE_BAS` (console grise, 200 sur 255), `FORCE_HAUT` (console noire, 255), `partRouge` (rouge réduit à partir du mode 11, réglable en direct avec `R 0` à `R 255`).
- Retirés : vitrine blanc chaud, feu, balayage rouge.

## 9. 42 modes (25/12/2026)

> Envoyé sur la Mega le 26/12/2026 : envoi vérifié, 50 images par seconde dans les 42 modes. Complète la partie 8.

- Modes 1 à 21 : toutes les LED. Modes 22 à 42 : les mêmes, sans les deux bandeaux arrière (broches 22 et 23).
- 16 à 21 refaits, les anciens se ressemblaient trop : Pac-Man sur labyrinthe bleu, néon (inchangé), disco, rideaux, égaliseur, tourbillon.
- Noms : 1 Hindou, 2 Krishna, 3 Ganesh, 4 Mandala, 5 Diwali, 6 Mala, 7 Sari, 8 Paon, 9 Holi, 10 Bhangra, 11 Arc-en-ciel, 12 Océan, 13 Aurore, 14 Vitrail, 15 Crépuscule, 16 Pac-Man, 17 Néon, 18 Disco, 19 Rideaux, 20 Égaliseur, 21 Tourbillon ; 22 à 42 : même nom suivi de « avant » ; 0 : OFF.
- La Mega envoie en USB le numéro et le nom à chaque changement (`mode 27 Mala avant`), pour un affichage à venir.
- [x] Les modes défilent bien (21, puis 21 sans l'arrière) : les anciens modes 16 à 21 se ressemblaient trop.
- Étage du haut éteint le 26/12/2026 : c'était un problème de connectique, réparé.

## 10. Bloc 12 V et mini voltmètres (27/12/2026)

- Mini voltmètres ajoutés à l'arrière : 220 V, 5 V et 8 V. Ils ont montré 6 V au lieu de 8 V sur le jack de la Mega avec l'ancien bloc.
- [x] Bloc remplacé par un **12 V, 2 A** ; les deux modules LM2596 réglés à vide à 5 V et 8 V. Un LM2596 demande environ 1,5 V de plus à l'entrée qu'à la sortie.
- [x] Mesures en mode 11 (arc-en-ciel) avec les 4 bandeaux : **4,98 V** et **7,8 V** à la sortie des modules. Froids au toucher après 20 min.
- [ ] À mesurer en charge : 5 V au bout du bandeau le plus éloigné (4,6 V ou plus), sortie du bloc 12 V (11,5 V ou plus).
- Le Raspberry garde son alimentation à part (5 V, 2,5 A).

## 11. Afficheur du numéro de mode (28/12/2026)

> Installé le 28/12/2026 : programme envoyé sur la Mega (envoi vérifié) et essayé sur la borne, tout fonctionne.

- Longtex DDS02-Z, 2 chiffres, anode commune, 9 broches (la 2 est absente, les points ne sont pas raccordés). Broche 1 en bas à gauche, vu de face ; on tourne dans le sens inverse des aiguilles d'une montre.
- Une résistance de **1 kΩ** par segment, aucune sur les communs.

| Mega | 45 | 46 | 47 | 48 | 49 | 50 | 51 | 52 | 53 |
|---|---|---|---|---|---|---|---|---|---|
| Afficheur | 3 | 9 | 8 | 6 | 7 | 4 | 1 | 10 | 5 |
| Rôle | A | B | C | D | E | F | G | commun gauche | commun droit |

- Placé au bout du connecteur : les broches 25 et 28 à 44 restent libres pour d'autres bandeaux.
- Affiche 1 à 42 ; éteint en mode 0. Piloté par le minuteur 5, comme les yeux du masque.
- [x] Vérifié sur la borne le 28/12/2026 : numéro juste, aucun scintillement, yeux du masque inchangés.
