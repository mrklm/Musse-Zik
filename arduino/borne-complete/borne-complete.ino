// Borne d'arcade, programme commun (Arduino Mega 2560) :
// 2 bandeaux WS2812B à l'arrière, 2 dans la vitrine sous l'écran, 14 LED rouges,
// 3e œil du masque de Ganesh, un poussoir, un afficheur à deux chiffres pour le numéro du mode.
// Bibliothèque nécessaire : « Adafruit NeoPixel ».
//
// Poussoir : appui court = mode suivant ; appui long (3 s) = éteindre. Éteint, tout appui rallume.
// 42 modes : 1 à 21 avec toutes les LED, 22 à 42 les mêmes sans les deux bandeaux arrière.
//    1 Hindou (vagues rouges)     8 Paon                   15 Crépuscule
//    2 Krishna (éclat blanc)      9 Holi (poudres)         16 Pac-Man
//    3 Ganesh (rouge et blanc)   10 Bhangra (tambour)      17 Néon
//    4 Mandala                   11 Arc-en-ciel            18 Disco
//    5 Diwali (lampes à huile)   12 Océan                  19 Rideaux
//    6 Mala (guirlandes)         13 Aurore                 20 Égaliseur
//    7 Sari                      14 Vitrail                21 Tourbillon
//   1 à 10 : Inde, de plus en plus rapide à partir du 5 ; 11 à 15 : très colorés et lents ;
//   16 à 21 : très colorés, de plus en plus rapides. 22 à 42 : même nom suivi de « avant ».
// À chaque changement et à l'allumage, la Mega envoie en USB le numéro et le nom : « mode 27 Mala avant », « mode 0 OFF ».
//   0 = éteint (le 3e œil reste allumé), hors de la liste : seulement par l'appui long.
//
// Décor pris en compte à partir du mode 5 : vitrine et arrière peints en rouge (ils renvoient peu le vert
// et le bleu), console noire en haut (elle ne montre que des reflets), console grise en bas (elle prend
// toutes les couleurs, et paraît vite trop claire).
// À l'allumage, la borne reprend le dernier mode animé : jamais « éteint ».
//
// Pour les essais, en USB à 9600 bauds : « M 0 » à « M 42 » (mode), « B 0 » à « B 255 » (luminosité),
// « T 1 » à « T 14 » (une seule LED rouge allumée, dans l'ordre du tableau ROUGES), « T 0 » (fin du test),
// « P 1 » à « P 4 » (un seul bandeau : première LED verte, dernière rouge, les autres bleu pâle), « P 0 » (fin),
// « R 0 » à « R 255 » (part de rouge gardée dans les modes très colorés),
// « I 0 » (durée de l'image la plus longue depuis la dernière demande, en ms).
#include <Adafruit_NeoPixel.h>
#include <EEPROM.h>

// ---- Branchements
const byte POUSSOIR = 24;                    // entre la broche 24 et GND, sans résistance
const byte NB_BANDEAUX = 4;
const byte PAR_BANDEAU = 16;
const byte BROCHES[NB_BANDEAUX] = {22, 23,    // arrière
                                   26,        // vitrine, étage du bas, première LED à droite (vue de face)
                                   27};       // vitrine, étage du haut, première LED à gauche (vue de face)
// Masque : 3e œil (LED multicolore autonome, simplement alimentée, toujours allumée) et deux yeux rouges.
// Œil droit : A11 ou A14 selon le câblage. Les deux suivent la même animation, l'une n'est pas câblée.
// Si c'est l'œil gauche qui reste allumé en mode éteint, échanger A12 et A13 ci-dessous.
const byte TROISIEME_OEIL = A12, OEIL_GAUCHE = A13;
const byte OEIL_DROIT = A14, OEIL_DROIT_BIS = A11;
// Afficheur Longtex DDS02-Z, 2 chiffres, anode commune : numéro du mode, éteint en mode 0.
// Une résistance de 1 kΩ par segment, aucune sur les communs. Pas moins de 1 kΩ sans transistor.
//   Mega :       45  46  47  48  49  50  51   52              53
//   Afficheur :   3   9   8   6   7   4   1   10              5
//   Rôle :        A   B   C   D   E   F   G   commun gauche   commun droit
// Les broches sont fixées dans l'interruption (ports L et B) : ne pas les changer ici seulement.
const byte AFFICHEUR_DEBUT = 45, AFFICHEUR_COMMUNS = 52;
// Courant maximal des bandeaux, en mA (module LM2596 réglé à 5,0 V), les 4 ensemble.
const unsigned long COURANT_MAX = 1500;
// true si le bandeau 1 est à droite de la borne, vue de face.
const bool BANDEAU_1_A_DROITE = false;

const byte NB = NB_BANDEAUX * PAR_BANDEAU;
const byte ARRIERE = 2 * PAR_BANDEAU;         // les LED 0 à 31 sont à l'arrière, 32 à 63 dans la vitrine
const byte NB_EFFETS = 21, NB_MODES = 2 * NB_EFFETS, ETEINT = 0;
const byte PREMIER_DECOR = 5, PREMIER_COLORE = 11;     // premiers modes adaptés au décor, puis très colorés
// Force des étages à partir du mode 5 : à revoir si les consoles changent.
const byte FORCE_BAS = 200;                  // console grise : un peu moins, sinon elle paraît délavée
const byte FORCE_HAUT = 255;                 // console noire : tout
Adafruit_NeoPixel bandeaux[NB_BANDEAUX] = {
  Adafruit_NeoPixel(PAR_BANDEAU, BROCHES[0], NEO_GRB + NEO_KHZ800),
  Adafruit_NeoPixel(PAR_BANDEAU, BROCHES[1], NEO_GRB + NEO_KHZ800),
  Adafruit_NeoPixel(PAR_BANDEAU, BROCHES[2], NEO_GRB + NEO_KHZ800),
  Adafruit_NeoPixel(PAR_BANDEAU, BROCHES[3], NEO_GRB + NEO_KHZ800)
};

// Place de chaque LED rouge, borne vue de face.
//   u : place sur la boucle. 0 à 31 = le U des bandeaux, du haut à gauche au haut à droite en passant
//       par le bas ; ensuite le bandeau de façade, de droite à gauche, qui referme la boucle.
//   d : distance au milieu du bas, la même des deux côtés ; le masque est le point le plus haut.
struct Rouge { byte broche, u, d; };
const Rouge ROUGES[] = {
  {6, 1, 14}, {4, 5, 10}, {2, 9, 6},                       // côté gauche, de haut en bas
  {3, 22, 6}, {5, 26, 10}, {7, 30, 14},                    // côté droit, de bas en haut
  {8, 33, 17}, {10, 35, 19}, {12, 37, 21},                 // façade, de droite à gauche
  {13, 39, 21}, {11, 41, 19}, {9, 43, 17},
  {OEIL_DROIT, 38, 23}, {OEIL_GAUCHE, 38, 23}                             // yeux du masque : droit, gauche
};
const byte NB_ROUGES = sizeof(ROUGES) / sizeof(ROUGES[0]);
const byte OEIL = NB_ROUGES - 2;             // les deux yeux sont à la fin du tableau

byte leds[NB][3];
byte rouges[NB_ROUGES];
byte luminosite = 255;
byte partRouge = 195;                        // modes très colorés : le fond rouge en ajoute déjà
byte mode = 1, dernierAnime = 1;
byte effet = 1;                              // 1 à 21 : le même pour les modes 5 et 26, par exemple
bool sansArriere = false;                    // modes 22 à 42
byte test = 0, testBandeau = 0;
bool aEnregistrer = false;
unsigned long changement = 0, derniereImage = 0;
unsigned int imageLongue = 0;

// ---- Yeux du masque
// Les broches A11 à A14 n'ont pas de variation matérielle : le minuteur 5, libre, découpe le temps (244 Hz).
volatile byte yeux[2] = {0, 0};
const byte MASQUE_DROIT = _BV(OEIL_DROIT - A8) | _BV(OEIL_DROIT_BIS - A8);     // A8 à A15 = port K
const byte MASQUE_GAUCHE = _BV(OEIL_GAUCHE - A8);
// Afficheur : segments éteints à 1. Port L, bits 4 à 0 = A à E ; port B, bit 3 = F, bit 2 = G, bits 1 et 0 = communs.
volatile byte segmentsL[2] = {0x1F, 0x1F}, segmentsB[2] = {0x0C, 0x0C};       // gauche, droit
ISR(TIMER5_OVF_vect) {
  if (yeux[0]) PORTK |= MASQUE_DROIT;
  if (yeux[1]) PORTK |= MASQUE_GAUCHE;
  // Un chiffre sur deux à chaque passage : 122 Hz chacun. L'ancien est coupé avant de changer les segments.
  static byte chiffre = 0;
  chiffre ^= 1;
  PORTB &= ~0x03;
  PORTL = (PORTL & ~0x1F) | segmentsL[chiffre];
  PORTB = (PORTB & ~0x0F) | segmentsB[chiffre];
  PORTB |= chiffre ? 0x01 : 0x02;
}
ISR(TIMER5_COMPA_vect) { if (yeux[0] < 255) PORTK &= ~MASQUE_DROIT; }
ISR(TIMER5_COMPB_vect) { if (yeux[1] < 255) PORTK &= ~MASQUE_GAUCHE; }

void reglerYeux(byte droit, byte gauche) {
  yeux[0] = droit;
  yeux[1] = gauche;
  OCR5A = droit;
  OCR5B = gauche;
}

// Prépare un chiffre (0 à 9, ou 10 = éteint) ; place : 0 à gauche, 1 à droite.
void reglerChiffre(byte place, byte n) {
  static const byte FORMES[11] = {0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x07, 0x7F, 0x6F, 0};   // bit 0 = A, bit 6 = G
  byte l = 0x1F, b = 0x0C;
  for (byte s = 0; s < 5; s++) if (bitRead(FORMES[n], s)) bitClear(l, 4 - s);
  if (bitRead(FORMES[n], 5)) bitClear(b, 3);
  if (bitRead(FORMES[n], 6)) bitClear(b, 2);
  segmentsL[place] = l;
  segmentsB[place] = b;
}

void afficherNumero(byte n) {
  reglerChiffre(0, n >= 10 ? n / 10 : 10);
  reglerChiffre(1, n ? n % 10 : 10);
}

// L'envoi à un bandeau suspend les interruptions environ 0,5 ms (30 pas du minuteur) :
// on attend un moment où les yeux n'ont rien à changer, sinon ils scintilleraient.
void attendreCreneau() {
  const byte MARGE = 36;
  while (true) {
    byte t = TCNT5;
    bool libre = t < 256 - MARGE;
    for (byte n = 0; n < 2; n++) {
      if (yeux[n] >= t && yeux[n] - t <= MARGE) libre = false;
    }
    if (libre) return;
  }
}

// ---- Affichage
void regler(byte i, byte r, byte v, byte b) {
  leds[i][0] = r;
  leds[i][1] = v;
  leds[i][2] = b;
}

void remplir(byte r, byte v, byte b) {
  for (byte i = 0; i < NB; i++) regler(i, r, v, b);
}

// Contrôle du câblage : sens et couleurs d'un bandeau.
void montrerBandeau(byte n) {
  remplir(0, 0, 0);
  byte premier = (n - 1) * PAR_BANDEAU;
  for (byte i = 0; i < PAR_BANDEAU; i++) regler(premier + i, 0, 0, 40);
  regler(premier, 0, 255, 0);
  regler(premier + PAR_BANDEAU - 1, 255, 0, 0);
}

void afficher() {
  if (testBandeau) montrerBandeau(testBandeau);
  // Adaptation au décor, bandeau par bandeau : 255 = inchangé.
  byte part[NB_BANDEAUX][3];
  for (byte n = 0; n < NB_BANDEAUX; n++) {
    byte force = effet < PREMIER_DECOR || testBandeau ? 255 : n == 2 ? FORCE_BAS : n == 3 ? FORCE_HAUT : 255;
    part[n][0] = effet >= PREMIER_COLORE && !testBandeau ? force * (partRouge + 1) >> 8 : force;
    part[n][1] = part[n][2] = force;
  }
  bool cacher = sansArriere && !testBandeau;
  if (cacher) for (byte i = 0; i < ARRIERE; i++) regler(i, 0, 0, 0);
  // Environ 20 mA par couleur à fond, et 1 mA par LED même éteinte.
  unsigned long total = 0;
  for (byte i = 0; i < NB; i++) {
    for (byte x = 0; x < 3; x++) total += leds[i][x] * (part[i / PAR_BANDEAU][x] + 1) >> 8;
  }
  unsigned long echelle = luminosite;
  unsigned long courant = total * echelle / 255 * 20 / 255;
  if (courant > COURANT_MAX - NB) echelle = echelle * (COURANT_MAX - NB) / courant;
  // 256 = pleine valeur : un décalage remplace une division, bien plus lente.
  for (byte i = 0; i < NB; i++) {
    byte c[3];
    for (byte x = 0; x < 3; x++) c[x] = (leds[i][x] * (part[i / PAR_BANDEAU][x] + 1) >> 8) * ((unsigned int)echelle + 1) >> 8;
    bandeaux[i / PAR_BANDEAU].setPixelColor(i % PAR_BANDEAU, c[0], c[1], c[2]);
  }
  for (byte n = 0; n < NB_BANDEAUX; n++) {
    attendreCreneau();
    bandeaux[n].show();
  }
  byte v[NB_ROUGES];
  for (byte k = 0; k < NB_ROUGES; k++) {
    v[k] = test ? (k == test - 1 ? 255 : 0) : (unsigned int)rouges[k] * luminosite / 255;
    if (k < OEIL) analogWrite(ROUGES[k].broche, v[k]);
  }
  reglerYeux(v[OEIL], v[OEIL + 1]);
}

// ---- Effets
// Vitrine : colonne d'une LED, de 0 (à gauche) à 15 (à droite), borne vue de face.
bool etageHaut(byte i) { return i >= ARRIERE + PAR_BANDEAU; }
byte colonne(byte i) { return etageHaut(i) ? i - ARRIERE - PAR_BANDEAU : ARRIERE + PAR_BANDEAU - 1 - i; }

// Place d'une LED des bandeaux sur la boucle : 0 en haut à gauche, 31 en haut à droite.
// La vitrine suit le bas du U, juste derrière elle ; ses deux étages sont un peu décalés.
byte trajet(byte i) {
  if (i >= ARRIERE) return 8 + colonne(i) + (etageHaut(i) ? 3 : 0);
  byte u = i < PAR_BANDEAU ? i : ARRIERE - 1 - (i - PAR_BANDEAU);
  return BANDEAU_1_A_DROITE ? ARRIERE - 1 - u : u;
}

// Distance au milieu du bas, la même des deux côtés.
byte distance(byte i) {
  if (i >= ARRIERE) {
    byte x = colonne(i);
    return (x < 8 ? 7 - x : x - 8) + (etageHaut(i) ? 3 : 0);
  }
  byte u = trajet(i);
  return u < ARRIERE / 2 ? ARRIERE / 2 - 1 - u : u - ARRIERE / 2;
}

// Deux ondulations de vitesses différentes : la vague ne se répète pas à l'identique.
byte vagueRouge(byte u, unsigned long t) {
  byte a = Adafruit_NeoPixel::sine8((byte)(u * 16 + t / 8));
  byte b = Adafruit_NeoPixel::sine8((byte)(u * 9 - t / 13));
  return Adafruit_NeoPixel::gamma8((a + b) / 2);
}

void vaguesRouges() {
  unsigned long t = millis();
  for (byte i = 0; i < NB; i++) regler(i, vagueRouge(trajet(i), t), 0, 0);
  for (byte k = 0; k < NB_ROUGES; k++) rouges[k] = vagueRouge(ROUGES[k].u, t);
}

// L'éclat blanc d'un bandeau allume aussi les yeux du masque et la LED rouge voisine.
void eclatBlanc() {
  static unsigned long debut = 0, prochain = 0;
  static byte position = 0;
  unsigned long t = millis();
  if ((long)(t - prochain) >= 0) {
    debut = t;
    position = random(sansArriere ? ARRIERE : 0, NB);
    prochain = t + random(1500, 5000);
  }
  if (t - debut < 500) {
    byte v = 255 - (t - debut) * 255 / 500;
    regler(position, max(leds[position][0], v), v, v);
    for (byte k = 0; k < NB_ROUGES; k++) {
      if (k >= OEIL || abs((int)ROUGES[k].u - trajet(position)) <= 2) rouges[k] = max(rouges[k], v);
    }
  }
}

// Crêtes étroites, en sens inverse des vagues rouges.
byte crete(byte u, unsigned long t) {
  byte s = Adafruit_NeoPixel::sine8((byte)(u * 12 - t / 6));
  return Adafruit_NeoPixel::gamma8(Adafruit_NeoPixel::gamma8(s));
}

void vaguesRougesEtBlanches() {
  unsigned long t = millis() * 2 / 5;           // 2,5 fois plus lent que les modes 1 et 2
  for (byte i = 0; i < NB; i++) {
    byte r = vagueRouge(trajet(i), t), b = crete(trajet(i), t);
    regler(i, max(r, b), b, b);
  }
  for (byte k = 0; k < NB_ROUGES; k++) {
    byte r = vagueRouge(ROUGES[k].u, t), b = crete(ROUGES[k].u, t);
    rouges[k] = max(r, b);
  }
}

// Couleurs du mandala, dans l'ordre où elles se fondent l'une dans l'autre : ni vert, ni bleu.
const byte INDE[8][3] = {
  {255, 0, 0},      // rouge
  {255, 35, 0},     // vermillon
  {255, 80, 0},     // orange
  {255, 150, 0},    // jaune d'or
  {255, 80, 0},     // orange
  {255, 10, 0},     // rouge
  {210, 0, 80},     // pourpre
  {130, 0, 180}     // violet
};
const unsigned int DUREE_FIGURE = 12000;

// Trois figures se succèdent, avec un fondu entre elles :
//   0 la fleur s'ouvre depuis le milieu du bas, monte des deux côtés jusqu'au masque, puis se referme
//   1 des guirlandes descendent du masque des deux côtés et se rejoignent en bas
//   2 une procession parcourt toute la boucle
byte formeMandala(byte figure, byte u, byte d, byte ouverture, unsigned long t) {
  if (figure == 0) {
    byte petales = Adafruit_NeoPixel::sine8((byte)(d * 32 - t / 12));
    int seuil = d < 16 ? d * 16 : 224;          // façade et masque : pleinement allumés fleur ouverte
    int portee = constrain(((int)ouverture - seuil) * 4 + 128, 0, 255);
    return Adafruit_NeoPixel::gamma8(100 + petales * 155U / 255) * (unsigned int)portee / 255;
  }
  if (figure == 1) return Adafruit_NeoPixel::gamma8(Adafruit_NeoPixel::sine8((byte)(d * 40 + t / 9)));
  return Adafruit_NeoPixel::gamma8(Adafruit_NeoPixel::sine8((byte)(u * 24 - t / 8)));
}

void mandala() {
  unsigned long t = millis();
  byte figure = t / DUREE_FIGURE % 3;
  unsigned int instant = t % DUREE_FIGURE;
  byte fondu = min(255U, min(instant, DUREE_FIGURE - instant) / 3);
  // Une ouverture et une fermeture complètes par figure.
  byte ouverture = Adafruit_NeoPixel::sine8((byte)(instant * 256UL / DUREE_FIGURE + 192));
  for (byte i = 0; i < NB; i++) {
    byte u = trajet(i);
    byte d = distance(i);
    byte forme = formeMandala(figure, u, d, ouverture, t);
    byte p = figure == 0 ? d * 10 - t / 45 : figure == 1 ? d * 14 + t / 45 : u * 8 - t / 45;
    byte n = p / 32, suivante = (n + 1) % 8;
    unsigned int f = (p % 32) * 8;
    unsigned int v = (15 + forme * 240U / 255) * fondu / 255;
    byte c[3];
    for (byte x = 0; x < 3; x++) {
      byte melange = (INDE[n][x] * (256 - f) + INDE[suivante][x] * f) >> 8;
      c[x] = melange * (v + 1) >> 8;
    }
    regler(i, c[0], c[1], c[2]);
  }
  for (byte k = 0; k < NB_ROUGES; k++) {
    byte forme = formeMandala(figure, ROUGES[k].u, ROUGES[k].d, ouverture, t);
    rouges[k] = (15 + forme * 240U / 255) * fondu / 255;
  }
}

// ---- Outils des modes 5 à 21
byte sinus(byte a) { return Adafruit_NeoPixel::sine8(a); }
byte adoucir(byte v) { return Adafruit_NeoPixel::gamma8(v); }
byte doser(byte v, byte force) { return v * (force + 1) >> 8; }
byte ajouter(byte a, byte b) { return a > 255 - b ? 255 : a + b; }

// teinte : 0 à 65535, un tour complet des couleurs.
void reglerTeinte(byte i, unsigned int teinte, byte force) {
  unsigned long c = Adafruit_NeoPixel::ColorHSV(teinte, 255, 255);
  regler(i, doser(adoucir(c >> 16), force), doser(adoucir(c >> 8), force), doser(adoucir(c), force));
}

// Palettes de 8 couleurs qui se fondent l'une dans l'autre ; place : 0 à 255, un tour complet.
const byte SOUCI[8][3] = {{255, 60, 0}, {255, 110, 0}, {255, 170, 10}, {255, 200, 25}, {255, 140, 0}, {255, 70, 0}, {255, 15, 0}, {255, 25, 0}};
const byte SARI[8][3] = {{255, 0, 90}, {220, 0, 130}, {130, 0, 200}, {200, 0, 130}, {255, 0, 60}, {255, 90, 0}, {255, 180, 10}, {255, 60, 20}};
const byte PAON[8][3] = {{120, 0, 200}, {30, 20, 230}, {0, 130, 200}, {0, 210, 130}, {255, 190, 0}, {255, 100, 0}, {230, 0, 90}, {170, 0, 160}};
const byte VITRAIL[8][3] = {{0, 230, 140}, {0, 140, 255}, {70, 0, 255}, {230, 0, 200}, {255, 0, 60}, {255, 130, 0}, {240, 220, 0}, {70, 240, 0}};
const byte CREPUSCULE[8][3] = {{20, 0, 200}, {90, 0, 230}, {200, 0, 190}, {255, 20, 110}, {255, 90, 20}, {255, 160, 30}, {255, 30, 90}, {120, 0, 220}};
void reglerPalette(byte i, const byte palette[8][3], byte place, byte force) {
  byte n = place >> 5, suivante = (n + 1) & 7;
  unsigned int f = (place & 31) * 8;
  byte c[3];
  for (byte x = 0; x < 3; x++) c[x] = doser((palette[n][x] * (256 - f) + palette[suivante][x] * f) >> 8, force);
  regler(i, c[0], c[1], c[2]);
}

// Laisse une traînée : chaque couleur garde n/256 de sa valeur d'une image à l'autre.
void estomper(byte n) {
  for (byte i = 0; i < NB; i++) regler(i, leds[i][0] * n >> 8, leds[i][1] * n >> 8, leds[i][2] * n >> 8);
}
void estomperRouges(byte n) {
  for (byte k = 0; k < NB_ROUGES; k++) rouges[k] = rouges[k] * n >> 8;
}

// Houle des LED rouges, pour accompagner les modes calmes.
void houleRouge(unsigned long t, byte force) {
  for (byte k = 0; k < NB_ROUGES; k++) rouges[k] = doser(adoucir(sinus((byte)(ROUGES[k].d * 10 - t / 24))), force);
}

// Reflet clair qui glisse sur la console noire : sans lui, elle disparaît dans les modes lents.
void refletHaut(unsigned long t) {
  for (byte i = ARRIERE + PAR_BANDEAU; i < NB; i++) {
    byte v = adoucir(adoucir(sinus((byte)(colonne(i) * 9 - t / 30))));
    v = doser(v, 150);
    regler(i, ajouter(leds[i][0], v), ajouter(leds[i][1], v), ajouter(leds[i][2], v));
  }
}

// Les deux circuits de 32 LED : l'arrière (de gauche à droite) et la vitrine
// (étage du haut vers la droite, puis étage du bas vers la gauche).
byte circuitArriere(byte p) { return p < PAR_BANDEAU ? p : ARRIERE - 1 - (p - PAR_BANDEAU); }
byte circuitVitrine(byte p) { return p < PAR_BANDEAU ? ARRIERE + PAR_BANDEAU + p : ARRIERE + p - PAR_BANDEAU; }
void surCircuits(int p, byte r, byte v, byte b) {
  if (p < 0 || p >= ARRIERE) return;
  regler(circuitArriere(p), r, v, b);
  regler(circuitVitrine(p), r, v, b);
}

// ---- Inde, de plus en plus rapide (vitesse : durée du passage d'une LED à la suivante)
// 5. Lampes à huile : une flamme dorée toutes les 4 LED, qui vacille doucement. Rien ne se déplace.
void lampes() {
  static byte flamme[NB / 4 + NB_ROUGES];
  static byte image = 0;
  unsigned long t = millis();
  if (++image % 4 == 0) {
    for (byte n = 0; n < sizeof(flamme); n++) flamme[n] = (flamme[n] * 7 + random(130, 256)) >> 3;
  }
  const byte HALO[4] = {70, 255, 70, 22};
  for (byte i = 0; i < NB; i++) {
    byte n = i / 4;
    byte f = doser(doser(flamme[n], HALO[i % 4]), 150 + (sinus((byte)(n * 45 + t / 24)) * 105 >> 8));
    regler(i, ajouter(f, 10), doser(f, i % 4 == 1 ? 150 : 95), f / 16);
  }
  for (byte k = 0; k < NB_ROUGES; k++) rouges[k] = doser(adoucir(flamme[NB / 4 + k]), 200);
}

// 6. Guirlandes de soucis, orange et or, qui descendent des deux côtés. 320 ms par LED.
void guirlandes() {
  unsigned long t = millis();
  for (byte i = 0; i < NB; i++) {
    byte d = distance(i);
    reglerPalette(i, SOUCI, d * 16 + t / 20, 40 + doser(adoucir(sinus((byte)(d * 64 + t / 5))), 215));
  }
  for (byte k = 0; k < NB_ROUGES; k++) rouges[k] = 20 + doser(adoucir(sinus((byte)(ROUGES[k].d * 32 + t / 10))), 220);
}

// 7. Soie rose, violette et or, parcourue de fils d'or. 200 ms par LED.
void sari() {
  unsigned long t = millis();
  for (byte i = 0; i < NB; i++) {
    byte u = trajet(i);
    reglerPalette(i, SARI, u * 8 - t / 25, 70 + doser(sinus((byte)(u * 20 - t / 10)), 185));
    byte fil = adoucir(adoucir(adoucir(sinus((byte)(u * 20 + t / 10)))));
    regler(i, ajouter(leds[i][0], fil), ajouter(leds[i][1], doser(fil, 170)), ajouter(leds[i][2], fil / 10));
  }
  for (byte k = 0; k < NB_ROUGES; k++) rouges[k] = adoucir(sinus((byte)(ROUGES[k].u * 20 - t / 10)));
}

// 8. Le paon fait la roue : des ocelles s'ouvrent depuis le milieu. 130 ms par LED.
void paon() {
  unsigned long t = millis();
  for (byte i = 0; i < NB; i++) {
    byte d = distance(i);
    reglerPalette(i, PAON, d * 20 - t * 2 / 13, 30 + doser(adoucir(sinus((byte)(d * 40 - t * 4 / 13))), 225));
  }
  for (byte k = 0; k < NB_ROUGES; k++) rouges[k] = adoucir(sinus((byte)(ROUGES[k].d * 40 - t * 4 / 13)));
}

// Éclosions : des taches de couleur naissent au hasard sur un bandeau et s'étalent des deux côtés.
//   pas : durée du passage d'une LED à la suivante ; attente : nombre de pas entre deux naissances.
const byte POUDRES[6][3] = {{255, 0, 110}, {255, 80, 0}, {255, 190, 0}, {140, 0, 220}, {0, 170, 190}, {255, 0, 30}};
void eclosions(byte pas, byte attente, byte rayon, byte trainee) {
  struct Tache { byte bandeau, centre, age, c[3]; };
  static Tache taches[8];
  static byte suivante = 0, compte = 0;
  static unsigned long prochain = 0;
  unsigned long t = millis();
  estomper(trainee);
  estomperRouges(215);
  if ((long)(t - prochain) < 0) return;
  prochain = t + pas;
  if (++compte >= attente) {
    compte = 0;
    Tache &n = taches[suivante];
    suivante = (suivante + 1) % 8;
    n.bandeau = random(sansArriere ? 2 : 0, NB_BANDEAUX);
    n.centre = random(PAR_BANDEAU);
    n.age = 1;
    byte couleur = random(6);
    for (byte x = 0; x < 3; x++) n.c[x] = POUDRES[couleur][x];
    for (byte q = 0; q < 2; q++) rouges[random(NB_ROUGES)] = 255;
  }
  for (byte q = 0; q < 8; q++) {
    Tache &a = taches[q];
    if (!a.age) continue;
    byte loin = a.age - 1, force = 255 - loin * (170 / rayon);
    for (int8_t cote = -1; cote <= 1; cote += 2) {
      int place = a.centre + cote * loin;
      if (place >= 0 && place < PAR_BANDEAU)
        regler(a.bandeau * PAR_BANDEAU + place, doser(a.c[0], force), doser(a.c[1], force), doser(a.c[2], force));
    }
    if (++a.age > rayon + 1) a.age = 0;
  }
}

// 9. Holi : des poignées de poudre de couleur éclatent partout. 80 ms par LED.
void holi() { eclosions(80, 1, 5, 240); }

// 10. Tambour dhol, 130 temps par minute : chaque coup part du milieu, un contretemps doré le suit. 45 ms par LED.
byte coup(unsigned long t, byte d, byte &couleur, bool &contretemps) {
  unsigned long local = t + 100000UL - d * 45U;
  unsigned int phase = local % 460;
  couleur = local / 460 % 6;
  contretemps = phase >= 307;
  if (contretemps) phase -= 307;
  if (phase >= 150) return 0;
  return (contretemps ? 170 : 255) - phase;
}
void dhol() {
  unsigned long t = millis();
  byte couleur;
  bool contretemps;
  for (byte i = 0; i < NB; i++) {
    byte f = coup(t, distance(i), couleur, contretemps);
    if (!f) regler(i, 30, 3, 0);
    else if (contretemps) regler(i, f, doser(150, f), 0);
    else regler(i, doser(POUDRES[couleur][0], f), doser(POUDRES[couleur][1], f), doser(POUDRES[couleur][2], f));
  }
  for (byte k = 0; k < NB_ROUGES; k++) rouges[k] = coup(t, ROUGES[k].d, couleur, contretemps);
}

// ---- Très colorés et lents
// 11. Un tour en 22 s ; les étages de la vitrine tournent en sens contraires.
void arcEnCiel() {
  unsigned long t = millis();
  unsigned int tour = t * 3;
  for (byte i = 0; i < NB; i++) {
    if (i < ARRIERE) reglerTeinte(i, trajet(i) * 2048U - tour, 230);
    else reglerTeinte(i, etageHaut(i) ? colonne(i) * 2048U - tour : colonne(i) * 2048U + tour, 230);
  }
  refletHaut(t);
  houleRouge(t, 160);
}

// 12. Deux houles bleues qui se croisent, un peu d'écume sur les crêtes.
void ocean() {
  unsigned long t = millis();
  for (byte i = 0; i < NB; i++) {
    byte u = trajet(i);
    byte a = sinus((byte)(u * 11 - t / 28)), b = sinus((byte)(u * 7 + t / 41));
    byte m = (a + b) / 2, ecume = m > 215 ? (m - 215) * 3 : 0;
    regler(i, ecume, 15 + doser(adoucir(a), 170) + ecume / 2, 60 + doser(adoucir(m), 195));
  }
  refletHaut(t);
  houleRouge(t, 40);
}

// 13. Des voiles verts et violets dont la couleur et la clarté glissent séparément.
void aurore() {
  unsigned long t = millis();
  for (byte i = 0; i < NB; i++) {
    byte u = trajet(i);
    byte melange = sinus((byte)(u * 9 + t / 37));
    byte voile = (sinus((byte)(u * 13 - t / 23)) + sinus((byte)(u * 5 + t / 53))) / 2;
    reglerTeinte(i, 21000U + melange * 118U, 35 + doser(adoucir(voile), 220));       // du vert au violet
  }
  refletHaut(t);
  houleRouge(t, 60);
}

// 14 et 15. De grandes plages de couleur qui se déforment lentement ; les étages glissent en sens contraires.
void plages(const byte palette[8][3], byte largeur, byte lenteur) {
  unsigned long t = millis();
  for (byte i = 0; i < NB; i++) {
    byte u = trajet(i);
    byte place = u * largeur + sinus((byte)(u * 7 + t / 47)) / 3 + (etageHaut(i) ? -(t / lenteur) : t / lenteur);
    reglerPalette(i, palette, place, 150 + doser(sinus((byte)(u * 17 - t / 31)), 105));
  }
  refletHaut(t);
  houleRouge(t, 120);
}
void vitrail() { plages(VITRAIL, 16, 30); }
void crepuscule() { plages(CREPUSCULE, 9, 24); }

// ---- Très colorés, de plus en plus rapides
// 16. Pac-Man mange les points, poursuivi par les quatre fantômes ; puis il revient et les chasse, bleus de peur.
//     90 ms par LED.
const byte FANTOMES[4][3] = {{255, 0, 0}, {255, 60, 140}, {0, 210, 230}, {255, 90, 0}};
void pacman() {
  const byte COURSE = ARRIERE + 14;
  unsigned long t = millis() - changement;
  unsigned int pas = t / 90 % (2 * COURSE);
  bool retour = pas >= COURSE;
  int p = retour ? (int)(2 * COURSE - 1 - pas) - 13 : pas;             // place de Pac-Man
  bool bouche = t / 180 & 1;
  remplir(0, 0, 38);                             // le bleu du labyrinthe
  if (!retour) for (int x = 1; x < ARRIERE; x += 3) if (x > p) surCircuits(x, 90, 90, 75);
  for (byte f = 0; f < 4; f++) {
    int place = retour ? p + 4 + 2 * f : p - 4 - 2 * f;
    // En fuite, le premier fantôme rattrapé clignote en blanc.
    if (!retour) surCircuits(place, FANTOMES[f][0], FANTOMES[f][1], FANTOMES[f][2]);
    else if (f == 0 && bouche) surCircuits(place, 140, 140, 170);
    else surCircuits(place, 0, 110, 255);
  }
  surCircuits(p, 255, bouche ? 210 : 150, 0);
  estomperRouges(200);
  for (byte k = 0; k < OEIL; k++) if (abs((int)ROUGES[k].u - p * 44 / 32) <= 1) rouges[k] = 255;
  rouges[OEIL] = rouges[OEIL + 1] = retour ? 255 : (bouche ? 130 : 50);
}

// 17. Rose et cyan qui défilent, avec une pulsation douce. 70 ms par LED.
void neon() {
  unsigned long t = millis();
  unsigned int phase = t % 560;
  byte pouls = 255 - phase / 5;                  // 255 à 144
  byte defile = t * 8 / 35;
  for (byte i = 0; i < NB; i++) {
    byte p = trajet(i) * 16;
    byte m = sinus(etageHaut(i) ? (byte)(p + defile) : (byte)(p - defile));
    m = m < 96 ? 0 : m >= 160 ? 255 : (m - 96) * 4;                                   // bords nets
    regler(i, doser(255 - m, pouls), doser(doser(200, m), pouls), doser(120 + doser(135, m), pouls));
  }
  for (byte k = 0; k < NB_ROUGES; k++) rouges[k] = adoucir((phase < 280) == (ROUGES[k].broche & 1) ? 255 - phase % 280 / 2 : 60);
}

// 18. Disco : des carreaux de 4 LED, tous allumés ; l'un après l'autre, ils sautent à une autre couleur. Rien ne glisse.
void disco() {
  static byte teintes[NB / 4], eclat[NB / 4];
  static unsigned long prochain = 0;
  unsigned long t = millis();
  if ((long)(t - prochain) >= 0) {
    prochain = t + (sansArriere ? 110 : 60);
    byte n = random(sansArriere ? NB / 8 : 0, NB / 4);
    teintes[n] += random(60, 196);
    eclat[n] = 255;
    rouges[random(NB_ROUGES)] = 255;
  }
  estomperRouges(236);
  for (byte n = 0; n < NB / 4; n++) if (eclat[n] < 120) eclat[n] = 120; else if (eclat[n] > 122) eclat[n] -= 3;
  for (byte i = 0; i < NB; i++) reglerTeinte(i, (teintes[i / 4] + i / 4 * 48) * 256U, eclat[i / 4]);
}

// 19. Rideaux : une couleur unie recouvre la précédente, du milieu vers les bords, puis des bords vers le milieu.
//     40 ms par LED, une couleur toutes les 0,8 s.
void rideaux() {
  unsigned long pas = millis() / 40;
  byte phase = pas % 20;
  unsigned int n = pas / 20;
  for (byte i = 0; i < NB; i++) {
    byte x = colonne(i), d = i < ARRIERE ? distance(i) : (x < 8 ? 7 - x : x - 8) * 2;
    if (n & 1) d = 15 - d;
    bool nouvelle = d <= phase;
    reglerTeinte(i, (nouvelle ? n : n - 1) * 24500U, 230);
    if (d == phase || d + 1 == phase) for (byte q = 0; q < 3; q++) leds[i][q] = ajouter(leds[i][q], 110);    // bord clair
  }
  for (byte k = 0; k < NB_ROUGES; k++) {
    byte d = min(ROUGES[k].d, (byte)15);
    if (n & 1) d = 15 - d;
    rouges[k] = d <= phase ? 255 - (phase - d) * 13 : 20;
  }
}

// 20. Égaliseur : quatre colonnes de son qui bondissent, avec une crête blanche qui retombe. 30 ms par LED.
//     Arrière : du bas vers le haut, de chaque côté. Vitrine : du milieu vers les bords.
void egaliseur() {
  static byte niveau[NB_BANDEAUX], cible[NB_BANDEAUX], crete[NB_BANDEAUX];
  static byte pas = 0;
  static unsigned long prochain = 0;
  unsigned long t = millis();
  if ((long)(t - prochain) >= 0) {
    prochain = t + 30;
    pas++;
    for (byte n = 0; n < NB_BANDEAUX; n++) {
      if ((pas + n * 2) % 8 == 0) cible[n] = random(5, 17);
      else if (niveau[n] >= cible[n]) cible[n] = 2;                          // sommet atteint : ça retombe
      if (niveau[n] < cible[n]) niveau[n] = min(niveau[n] + 2, 16);
      else if (niveau[n] > 1) niveau[n]--;
      if (niveau[n] >= crete[n]) crete[n] = niveau[n];
      else if (pas % 4 == 0) crete[n]--;
    }
  }
  for (byte i = 0; i < NB; i++) {
    byte n = i / PAR_BANDEAU, x = colonne(i);
    byte h = i < ARRIERE ? 15 - i % PAR_BANDEAU : (x < 8 ? 7 - x : x - 8) * 2;
    if (h < niveau[n]) reglerTeinte(i, 30000U + h * 2700U, 255);              // turquoise, bleu, violet, rose, orange
    else regler(i, 8, 0, 30);
    if (crete[n] && (i < ARRIERE ? h == crete[n] - 1 : h / 2 == (crete[n] - 1) / 2)) regler(i, 230, 230, 230);
  }
  for (byte k = 0; k < 3; k++) {                                              // côtés, puis façade
    rouges[k] = niveau[0] > 12 - 5 * k ? 255 : 12;
    rouges[5 - k] = niveau[1] > 12 - 5 * k ? 255 : 12;
    rouges[11 - k] = rouges[6 + k] = niveau[3] > 12 - 5 * k ? 255 : 12;
  }
  rouges[OEIL] = rouges[OEIL + 1] = min(niveau[2] * 16, 255);
}

// 21. Tourbillon : l'arc-en-ciel entier lancé à toute vitesse, criblé d'étincelles blanches. 20 ms par LED.
void tourbillon() {
  static byte etincelle[NB];
  unsigned long t = millis();
  unsigned int tour = t * 102;
  for (byte q = 0; q < 2; q++) etincelle[random(sansArriere ? ARRIERE : 0, NB)] = 255;
  for (byte i = 0; i < NB; i++) {
    byte p = i < ARRIERE ? trajet(i) : colonne(i);
    reglerTeinte(i, etageHaut(i) ? p * 2048U + tour : p * 2048U - tour, 200);
    byte e = etincelle[i];
    regler(i, ajouter(leds[i][0], e), ajouter(leds[i][1], e), ajouter(leds[i][2], e));
    etincelle[i] = e * 3 / 5;
  }
  for (byte k = 0; k < NB_ROUGES; k++) rouges[k] = adoucir(sinus((byte)(ROUGES[k].u * 24 - t * 6 / 5)));
}

// ---- Modes et commandes
const char NOMS[NB_EFFETS][13] PROGMEM = {
  "Hindou", "Krishna", "Ganesh", "Mandala", "Diwali", "Mala", "Sari", "Paon", "Holi", "Bhangra",
  "Arc-en-ciel", "Océan", "Aurore", "Vitrail", "Crépuscule",
  "Pac-Man", "Néon", "Disco", "Rideaux", "Égaliseur", "Tourbillon"
};
void annoncer() {
  Serial.print(F("mode "));
  Serial.print(mode);
  Serial.print(' ');
  if (mode == ETEINT) Serial.print(F("OFF"));
  else Serial.print((const __FlashStringHelper *)NOMS[effet - 1]);
  if (sansArriere) Serial.print(F(" avant"));
  Serial.println();
}

void choisir(byte m) {
  mode = m;
  effet = m == ETEINT ? 0 : (m - 1) % NB_EFFETS + 1;
  sansArriere = m > NB_EFFETS;
  afficherNumero(m);
}

void changerMode(byte m) {
  choisir(m);
  annoncer();
  if (m != ETEINT) dernierAnime = m;
  test = testBandeau = 0;
  remplir(0, 0, 0);
  for (byte k = 0; k < NB_ROUGES; k++) rouges[k] = 0;
  changement = millis();
  aEnregistrer = true;
}

// Appui court (au relâchement) : mode suivant. Appui long (dès 3 s) : éteindre. Éteint, tout appui rallume.
void lirePoussoir() {
  static bool etat = HIGH, brut = HIGH, longFait = false;
  static unsigned long depuis = 0, appui = 0;
  bool lu = digitalRead(POUSSOIR);
  if (lu != brut) {
    brut = lu;
    depuis = millis();
  }
  if (brut != etat && millis() - depuis > 30) {   // rebonds du contact ignorés
    etat = brut;
    if (etat == LOW) {
      appui = millis();
      longFait = false;
    } else if (!longFait) changerMode(mode == ETEINT ? dernierAnime : mode % NB_MODES + 1);
  }
  if (etat == LOW && !longFait && millis() - appui >= 3000) {
    longFait = true;
    changerMode(mode == ETEINT ? dernierAnime : ETEINT);
  }
}

void lireUsb() {
  static char ligne[12];
  static byte longueur = 0;
  while (Serial.available()) {
    char c = Serial.read();
    if (c != '\n' && c != '\r') {
      if (longueur < sizeof(ligne) - 1) ligne[longueur++] = c;
      continue;
    }
    if (!longueur) continue;
    ligne[longueur] = 0;
    longueur = 0;
    int v = atoi(ligne + 1);
    if (ligne[0] == 'M' && v >= 0 && v <= NB_MODES) changerMode(v);
    else if (ligne[0] == 'B') luminosite = constrain(v, 0, 255);
    else if (ligne[0] == 'T' && v >= 0 && v <= NB_ROUGES) test = v;
    else if (ligne[0] == 'P' && v >= 0 && v <= NB_BANDEAUX) testBandeau = v;
    else if (ligne[0] == 'R') partRouge = constrain(v, 0, 255);
    else if (ligne[0] == 'I') {
      Serial.print("image la plus longue (ms) : ");
      Serial.println(imageLongue);
      imageLongue = 0;
    }
    else {
      Serial.println("?");
      continue;
    }
    Serial.print("ok, mode ");
    Serial.println(mode);
  }
}

void setup() {
  pinMode(POUSSOIR, INPUT_PULLUP);
  pinMode(TROISIEME_OEIL, OUTPUT);
  digitalWrite(TROISIEME_OEIL, HIGH);
  pinMode(OEIL_DROIT_BIS, OUTPUT);
  for (byte k = 0; k < NB_ROUGES; k++) pinMode(ROUGES[k].broche, OUTPUT);
  for (byte p = AFFICHEUR_DEBUT; p < AFFICHEUR_COMMUNS + 2; p++) {
    digitalWrite(p, p < AFFICHEUR_COMMUNS ? HIGH : LOW);     // tout éteint
    pinMode(p, OUTPUT);
  }
  Serial.begin(9600);
  randomSeed(analogRead(A0));
  for (byte n = 0; n < NB_BANDEAUX; n++) bandeaux[n].begin();
  byte m = EEPROM.read(0);
  if (m >= 1 && m <= NB_MODES) dernierAnime = m;
  choisir(dernierAnime);
  // Minuteur 5 : comptage rapide sur 8 bits, un pas toutes les 16 µs.
  TCCR5A = _BV(WGM50);
  TCCR5B = _BV(WGM52) | _BV(CS52);
  TIMSK5 = _BV(TOIE5) | _BV(OCIE5A) | _BV(OCIE5B);
  Serial.print("pret, ");
  annoncer();
}

void loop() {
  lirePoussoir();
  lireUsb();
  // Mode retenu seulement s'il est gardé 3 s : ménage la mémoire de l'Arduino.
  if (aEnregistrer && millis() - changement > 3000) {
    aEnregistrer = false;
    if (mode != ETEINT) EEPROM.update(0, mode);
  }
  if (millis() - derniereImage < 20) return;
  derniereImage = millis();
  if (effet == 1) vaguesRouges();
  else if (effet == 2) { vaguesRouges(); eclatBlanc(); }
  else if (effet == 3) vaguesRougesEtBlanches();
  else if (effet == 4) mandala();
  else if (effet == 5) lampes();
  else if (effet == 6) guirlandes();
  else if (effet == 7) sari();
  else if (effet == 8) paon();
  else if (effet == 9) holi();
  else if (effet == 10) dhol();
  else if (effet == 11) arcEnCiel();
  else if (effet == 12) ocean();
  else if (effet == 13) aurore();
  else if (effet == 14) vitrail();
  else if (effet == 15) crepuscule();
  else if (effet == 16) pacman();
  else if (effet == 17) neon();
  else if (effet == 18) disco();
  else if (effet == 19) rideaux();
  else if (effet == 20) egaliseur();
  else if (effet == 21) tourbillon();
  else {
    remplir(0, 0, 0);
    for (byte k = 0; k < NB_ROUGES; k++) rouges[k] = 0;
  }
  afficher();
  imageLongue = max(imageLongue, (unsigned int)(millis() - derniereImage));
}
