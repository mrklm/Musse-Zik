// Borne d'arcade, programme commun (Arduino Mega 2560) :
// 2 bandeaux WS2812B à l'arrière, 2 dans la vitrine sous l'écran, 14 LED rouges,
// 3e œil du masque de Ganesh, un poussoir.
// Bibliothèque nécessaire : « Adafruit NeoPixel ».
//
// Poussoir : appui court = mode suivant ; appui long (1 s) = éteindre ou rallumer.
//   1 vagues rouges                               8 aurore boréale (vert, violet)
//   2 vagues rouges, éclat blanc par moments      9 feu
//   3 vagues rouges et blanches                  10 néon années 80 (rose, cyan)
//   4 mandala indien                             11 pluie verte
//   5 vitrine (blanc chaud, calme)               12 balayage rouge (K2000)
//   6 arc-en-ciel                                13 Pac-Man et les fantômes
//   7 océan                                      14 fête (comètes multicolores)
//                                                15 éteint (le 3e œil reste allumé)
// À l'allumage, la borne reprend le dernier mode animé : jamais « éteint ».
//
// Pour les essais, en USB à 9600 bauds : « M 1 » à « M 15 » (mode), « B 0 » à « B 255 » (luminosité),
// « T 1 » à « T 14 » (une seule LED rouge allumée, dans l'ordre du tableau ROUGES), « T 0 » (fin du test),
// « P 1 » à « P 4 » (un seul bandeau : première LED verte, dernière rouge, les autres bleu pâle), « P 0 » (fin),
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
// Courant maximal des bandeaux, en mA (module LM2596 réglé à 5,0 V), les 4 ensemble.
const unsigned long COURANT_MAX = 1500;
// true si le bandeau 1 est à droite de la borne, vue de face.
const bool BANDEAU_1_A_DROITE = false;

const byte NB = NB_BANDEAUX * PAR_BANDEAU;
const byte ARRIERE = 2 * PAR_BANDEAU;         // les LED 0 à 31 sont à l'arrière, 32 à 63 dans la vitrine
const byte NB_MODES = 15, ETEINT = 15;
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
byte mode = 1, dernierAnime = 1;
byte test = 0, testBandeau = 0;
bool aEnregistrer = false;
unsigned long changement = 0, derniereImage = 0;
unsigned int imageLongue = 0;

// ---- Yeux du masque
// Les broches A11 à A14 n'ont pas de variation matérielle : le minuteur 5, libre, découpe le temps (244 Hz).
volatile byte yeux[2] = {0, 0};
const byte MASQUE_DROIT = _BV(OEIL_DROIT - A8) | _BV(OEIL_DROIT_BIS - A8);     // A8 à A15 = port K
const byte MASQUE_GAUCHE = _BV(OEIL_GAUCHE - A8);
ISR(TIMER5_OVF_vect) {
  if (yeux[0]) PORTK |= MASQUE_DROIT;
  if (yeux[1]) PORTK |= MASQUE_GAUCHE;
}
ISR(TIMER5_COMPA_vect) { if (yeux[0] < 255) PORTK &= ~MASQUE_DROIT; }
ISR(TIMER5_COMPB_vect) { if (yeux[1] < 255) PORTK &= ~MASQUE_GAUCHE; }

void reglerYeux(byte droit, byte gauche) {
  yeux[0] = droit;
  yeux[1] = gauche;
  OCR5A = droit;
  OCR5B = gauche;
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
  // Environ 20 mA par couleur à fond, et 1 mA par LED même éteinte.
  unsigned long total = 0;
  for (byte i = 0; i < NB; i++) total += leds[i][0] + leds[i][1] + leds[i][2];
  unsigned long echelle = luminosite;
  unsigned long courant = total * echelle / 255 * 20 / 255;
  if (courant > COURANT_MAX - NB) echelle = echelle * (COURANT_MAX - NB) / courant;
  unsigned int e = echelle + 1;                // 256 = pleine valeur : un décalage remplace une division, bien plus lente
  for (byte i = 0; i < NB; i++) {
    bandeaux[i / PAR_BANDEAU].setPixelColor(i % PAR_BANDEAU, leds[i][0] * e >> 8, leds[i][1] * e >> 8, leds[i][2] * e >> 8);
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
    position = random(NB);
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

// ---- Les dix modes ajoutés avec la vitrine
byte sinus(byte a) { return Adafruit_NeoPixel::sine8(a); }
byte adoucir(byte v) { return Adafruit_NeoPixel::gamma8(v); }
byte doser(byte v, byte force) { return v * (force + 1) >> 8; }

// teinte : 0 à 65535, un tour complet des couleurs.
void reglerTeinte(byte i, unsigned int teinte, byte force) {
  unsigned long c = Adafruit_NeoPixel::ColorHSV(teinte, 255, 255);
  regler(i, doser(adoucir(c >> 16), force), doser(adoucir(c >> 8), force), doser(adoucir(c), force));
}

// Laisse une traînée : chaque couleur garde n/256 de sa valeur d'une image à l'autre.
void estomper(byte r, byte v, byte b) {
  for (byte i = 0; i < NB; i++) regler(i, leds[i][0] * r >> 8, leds[i][1] * v >> 8, leds[i][2] * b >> 8);
}
void estomperRouges(byte n) {
  for (byte k = 0; k < NB_ROUGES; k++) rouges[k] = rouges[k] * n >> 8;
}

// Houle lente des LED rouges, pour accompagner les modes calmes.
void houleRouge(unsigned long t, byte force) {
  for (byte k = 0; k < NB_ROUGES; k++) rouges[k] = doser(adoucir(sinus((byte)(ROUGES[k].d * 10 - t / 24))), force);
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

// 5. Blanc chaud sur les consoles, avec un reflet qui passe lentement ; l'arrière reste en veilleuse.
void vitrine() {
  unsigned long t = millis();
  for (byte i = 0; i < NB; i++) {
    byte reflet = adoucir(adoucir(sinus((byte)(colonne(i) * 8 + (etageHaut(i) ? 0 : 128) - t / 40))));
    byte f = i < ARRIERE ? 45 : 165 + (reflet * 90 >> 8);
    regler(i, f, doser(150, f), doser(55, f));
  }
  houleRouge(t, 90);
}

// 6. Toute la boucle ; les étages de la vitrine tournent en sens contraires.
void arcEnCiel() {
  unsigned long t = millis();
  unsigned int tour = t * 5;                     // un tour en 13 s
  for (byte i = 0; i < NB; i++) {
    if (i < ARRIERE) reglerTeinte(i, trajet(i) * 2048U - tour, 230);
    else reglerTeinte(i, etageHaut(i) ? colonne(i) * 2048U - tour : colonne(i) * 2048U + tour, 230);
  }
  houleRouge(t, 200);
}

// 7. Deux houles bleues qui se croisent, un peu d'écume sur les crêtes.
void ocean() {
  unsigned long t = millis();
  for (byte i = 0; i < NB; i++) {
    byte u = trajet(i);
    byte a = sinus((byte)(u * 11 - t / 28)), b = sinus((byte)(u * 7 + t / 41));
    byte m = (a + b) / 2, ecume = m > 215 ? (m - 215) * 3 : 0;
    regler(i, ecume, 8 + doser(adoucir(a), 130) + ecume / 2, 45 + doser(adoucir(m), 210));
  }
  houleRouge(t, 60);
}

// 8. Des voiles verts et violets dont la couleur et la clarté glissent séparément.
void aurore() {
  unsigned long t = millis();
  for (byte i = 0; i < NB; i++) {
    byte u = trajet(i);
    byte melange = sinus((byte)(u * 9 + t / 37));
    byte voile = (sinus((byte)(u * 13 - t / 23)) + sinus((byte)(u * 5 + t / 53))) / 2;
    reglerTeinte(i, 21000U + melange * 118U, 25 + doser(adoucir(voile), 230));       // du vert au violet
  }
  houleRouge(t, 80);
}

// 9. Chaque LED a sa propre braise, qui vacille autour de celle de ses voisines.
void feu() {
  static byte braise[NB + NB_ROUGES];
  static unsigned long suivant = 0;
  unsigned long t = millis();
  if ((long)(t - suivant) >= 0) {
    suivant = t + 40;
    for (byte i = 0; i < NB + NB_ROUGES; i++) {
      byte cible = random(8) ? random(70, 190) : 255;                     // une flamme plus vive de temps en temps
      braise[i] = (braise[i] * 5 + cible * 3) >> 3;
    }
  }
  for (byte i = 0; i < NB; i++) {
    byte f = braise[i];
    regler(i, f, doser(f > 60 ? (f - 60) / 2 : 0, f), f > 215 ? (f - 215) / 4 : 0);
  }
  for (byte k = 0; k < NB_ROUGES; k++) rouges[k] = adoucir(braise[NB + k]);
}

// 10. Rose et cyan qui défilent, avec une pulsation douce à 100 battements par minute.
void neon() {
  unsigned long t = millis();
  unsigned int phase = t % 600;
  byte pouls = 255 - phase / 5;                  // 255 à 136
  for (byte i = 0; i < NB; i++) {
    byte p = trajet(i) * 16;
    byte m = sinus(etageHaut(i) ? (byte)(p + t / 10) : (byte)(p - t / 10));
    m = m < 96 ? 0 : m > 160 ? 255 : (m - 96) * 4 - (m == 160 ? 1 : 0);              // bords nets, sans marche
    regler(i, doser(255 - m, pouls), doser(doser(170, m), pouls), doser(110 + doser(145, m), pouls));
  }
  for (byte k = 0; k < NB_ROUGES; k++) rouges[k] = adoucir((phase < 300) == (ROUGES[k].broche & 1) ? 255 - phase % 300 / 2 : 60);
}

// 11. Des gouttes à tête claire descendent l'arrière, et tombent d'un étage à l'autre dans la vitrine.
void pluieVerte() {
  static int tete[4] = { -3, -9, -6, -14};       // deux gouttes par bandeau arrière
  static byte bas[PAR_BANDEAU];                  // images avant l'arrivée à l'étage du bas, par colonne
  static byte image = 0;
  image++;
  estomper(150, 236, 165);
  estomperRouges(225);
  if (image % 4 == 0) {
    for (byte g = 0; g < 4; g++) {
      if (++tete[g] >= PAR_BANDEAU) {
        tete[g] = -(int)random(2, 16);
        rouges[g < 2 ? random(3) : 3 + random(3)] = 255;                             // LED rouge du même côté
      }
      if (tete[g] >= 0) regler(g / 2 * PAR_BANDEAU + tete[g], 120, 255, 130);
    }
  }
  if (image % 7 == 0) {
    byte x = random(PAR_BANDEAU);
    regler(ARRIERE + PAR_BANDEAU + x, 120, 255, 130);
    bas[x] = 9;
    if (x < 4) rouges[6 + random(6)] = 160;
  }
  for (byte x = 0; x < PAR_BANDEAU; x++) {
    if (bas[x] && --bas[x] == 0) regler(ARRIERE + PAR_BANDEAU - 1 - x, 120, 255, 130);
  }
}

// 12. Aller et retour ; les deux étages, et les deux côtés de l'arrière, vont en sens opposés.
void balayage() {
  byte pas = millis() / 45 % 30;
  byte x = pas < 16 ? pas : 30 - pas;
  estomper(218, 0, 0);
  estomperRouges(218);
  regler(ARRIERE + PAR_BANDEAU + x, 255, 0, 0);            // haut : de gauche à droite
  regler(ARRIERE + x, 255, 0, 0);                          // bas : de droite à gauche
  regler(x, 255, 0, 0);
  regler(PAR_BANDEAU + 15 - x, 255, 0, 0);
  rouges[11 - x * 3 / 8] = 255;                            // façade
  rouges[x / 6] = rouges[5 - x / 6] = 255;                 // côtés
  if (x == 7 || x == 8) rouges[OEIL] = rouges[OEIL + 1] = 255;
}

// 13. Pac-Man mange les points, poursuivi par les quatre fantômes ; puis il revient et les chasse, bleus de peur.
const byte FANTOMES[4][3] = {{255, 0, 0}, {255, 60, 110}, {0, 190, 220}, {255, 90, 0}};
void pacman() {
  const byte COURSE = ARRIERE + 14;
  unsigned long t = millis() - changement;
  unsigned int pas = t / 95 % (2 * COURSE);
  bool retour = pas >= COURSE;
  int p = retour ? (int)(2 * COURSE - 1 - pas) - 13 : pas;             // place de Pac-Man
  bool bouche = t / 190 & 1;
  remplir(0, 0, 0);
  if (!retour) for (int x = 1; x < ARRIERE; x += 3) if (x > p) surCircuits(x, 28, 22, 16);
  for (byte f = 0; f < 4; f++) {
    int place = retour ? p + 4 + 2 * f : p - 4 - 2 * f;
    // En fuite, le premier fantôme rattrapé clignote en blanc.
    if (!retour) surCircuits(place, FANTOMES[f][0], FANTOMES[f][1], FANTOMES[f][2]);
    else if (f == 0 && bouche) surCircuits(place, 120, 120, 160);
    else surCircuits(place, 0, 0, 220);
  }
  surCircuits(p, 255, bouche ? 170 : 120, 0);
  estomperRouges(200);
  for (byte k = 0; k < OEIL; k++) if (abs((int)ROUGES[k].u - p * 44 / 32) <= 1) rouges[k] = 255;
  rouges[OEIL] = rouges[OEIL + 1] = retour ? 255 : (bouche ? 130 : 50);
}

// 14. Quatre comètes qui changent de couleur, et des éclats au hasard.
void fete() {
  static byte pas = 0;
  static unsigned long suivant = 0;
  static unsigned int teinte = 0;
  unsigned long t = millis();
  estomper(205, 205, 205);
  estomperRouges(215);
  if ((long)(t - suivant) >= 0) {
    suivant = t + 28;
    pas = (pas + 1) % ARRIERE;
    teinte += 420;
    byte oppose = (pas + 16) % ARRIERE;
    reglerTeinte(circuitVitrine(pas), teinte, 255);
    reglerTeinte(circuitVitrine(oppose), teinte + 32768U, 255);
    reglerTeinte(circuitArriere(ARRIERE - 1 - pas), teinte + 16384U, 255);
    reglerTeinte(circuitArriere(ARRIERE - 1 - oppose), teinte + 49152U, 255);
    if (pas % 3 == 0) reglerTeinte(random(NB), random(65536), 255);
    if (pas % 4 == 0) rouges[random(NB_ROUGES)] = 255;
  }
}

// ---- Modes et commandes
void changerMode(byte m) {
  mode = m;
  if (m != ETEINT) dernierAnime = m;
  test = testBandeau = 0;
  remplir(0, 0, 0);
  for (byte k = 0; k < NB_ROUGES; k++) rouges[k] = 0;
  changement = millis();
  aEnregistrer = true;
}

// Appui court (au relâchement) : mode suivant. Appui long (dès 1 s) : éteindre ou rallumer.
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
    } else if (!longFait) changerMode(mode % NB_MODES + 1);
  }
  if (etat == LOW && !longFait && millis() - appui >= 1000) {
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
    if (ligne[0] == 'M' && v >= 1 && v <= NB_MODES) changerMode(v);
    else if (ligne[0] == 'B') luminosite = constrain(v, 0, 255);
    else if (ligne[0] == 'T' && v >= 0 && v <= NB_ROUGES) test = v;
    else if (ligne[0] == 'P' && v >= 0 && v <= NB_BANDEAUX) testBandeau = v;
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
  Serial.begin(9600);
  randomSeed(analogRead(A0));
  for (byte n = 0; n < NB_BANDEAUX; n++) bandeaux[n].begin();
  byte m = EEPROM.read(0);
  if (m >= 1 && m <= NB_MODES && m != ETEINT) mode = dernierAnime = m;
  // Minuteur 5 : comptage rapide sur 8 bits, un pas toutes les 16 µs.
  TCCR5A = _BV(WGM50);
  TCCR5B = _BV(WGM52) | _BV(CS52);
  TIMSK5 = _BV(TOIE5) | _BV(OCIE5A) | _BV(OCIE5B);
  Serial.print("pret, mode ");
  Serial.println(mode);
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
  if (mode == 1) vaguesRouges();
  else if (mode == 2) { vaguesRouges(); eclatBlanc(); }
  else if (mode == 3) vaguesRougesEtBlanches();
  else if (mode == 4) mandala();
  else if (mode == 5) vitrine();
  else if (mode == 6) arcEnCiel();
  else if (mode == 7) ocean();
  else if (mode == 8) aurore();
  else if (mode == 9) feu();
  else if (mode == 10) neon();
  else if (mode == 11) pluieVerte();
  else if (mode == 12) balayage();
  else if (mode == 13) pacman();
  else if (mode == 14) fete();
  else {
    remplir(0, 0, 0);
    for (byte k = 0; k < NB_ROUGES; k++) rouges[k] = 0;
  }
  afficher();
  imageLongue = max(imageLongue, (unsigned int)(millis() - derniereImage));
}
