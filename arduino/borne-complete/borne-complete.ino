// Borne d'arcade, programme commun (Arduino Mega 2560) :
// 2 bandeaux WS2812B à l'arrière, 14 LED rouges, 3e œil du masque de Ganesh, un poussoir.
// Bibliothèque nécessaire : « Adafruit NeoPixel ».
//
// Chaque appui sur le poussoir passe au mode suivant :
//   1 vagues rouges
//   2 vagues rouges, avec un éclat blanc de temps en temps
//   3 vagues rouges et blanches
//   4 mandala indien
//   5 éteint (le 3e œil reste allumé)
// À l'allumage, la borne reprend le dernier mode animé : jamais « éteint ».
//
// Pour les essais, en USB à 9600 bauds : « M 1 » à « M 5 » (mode), « B 0 » à « B 255 » (luminosité),
// « T 1 » à « T 14 » (une seule LED rouge allumée, dans l'ordre du tableau ROUGES), « T 0 » (fin du test).
#include <Adafruit_NeoPixel.h>
#include <EEPROM.h>

// ---- Branchements
const byte POUSSOIR = 24;                    // entre la broche 24 et GND, sans résistance
const byte NB_BANDEAUX = 2;
const byte PAR_BANDEAU = 16;
const byte BROCHES[NB_BANDEAUX] = {22, 23};
// Masque : 3e œil (LED multicolore autonome, simplement alimentée, toujours allumée) et deux yeux rouges.
// Œil droit : A11 ou A14 selon le câblage. Les deux suivent la même animation, l'une n'est pas câblée.
// Si c'est l'œil gauche qui reste allumé en mode éteint, échanger A12 et A13 ci-dessous.
const byte TROISIEME_OEIL = A12, OEIL_GAUCHE = A13;
const byte OEIL_DROIT = A14, OEIL_DROIT_BIS = A11;
// Courant maximal des bandeaux, en mA (module LM2596 réglé à 5,0 V).
const unsigned long COURANT_MAX = 1500;
// true si le bandeau 1 est à droite de la borne, vue de face.
const bool BANDEAU_1_A_DROITE = false;

const byte NB = NB_BANDEAUX * PAR_BANDEAU;
const byte NB_MODES = 5, ETEINT = 5;
Adafruit_NeoPixel bandeaux[NB_BANDEAUX] = {
  Adafruit_NeoPixel(PAR_BANDEAU, BROCHES[0], NEO_GRB + NEO_KHZ800),
  Adafruit_NeoPixel(PAR_BANDEAU, BROCHES[1], NEO_GRB + NEO_KHZ800)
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
byte mode = 1;
byte test = 0;
bool aEnregistrer = false;
unsigned long changement = 0, derniereImage = 0;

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

void afficher() {
  // Environ 20 mA par couleur à fond, et 1 mA par LED même éteinte.
  unsigned long total = 0;
  for (byte i = 0; i < NB; i++) total += leds[i][0] + leds[i][1] + leds[i][2];
  unsigned long echelle = luminosite;
  unsigned long courant = total * echelle / 255 * 20 / 255;
  if (courant > COURANT_MAX - NB) echelle = echelle * (COURANT_MAX - NB) / courant;
  for (byte i = 0; i < NB; i++) {
    bandeaux[i / PAR_BANDEAU].setPixelColor(i % PAR_BANDEAU, leds[i][0] * echelle / 255,
                                            leds[i][1] * echelle / 255, leds[i][2] * echelle / 255);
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
// Place d'une LED des bandeaux sur la boucle : 0 en haut à gauche, NB - 1 en haut à droite.
byte trajet(byte i) {
  byte u = i < PAR_BANDEAU ? i : NB - 1 - (i - PAR_BANDEAU);
  return BANDEAU_1_A_DROITE ? NB - 1 - u : u;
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
    byte d = u < NB / 2 ? NB / 2 - 1 - u : u - NB / 2;      // 0 à 15
    byte forme = formeMandala(figure, u, d, ouverture, t);
    byte p = figure == 0 ? d * 10 - t / 45 : figure == 1 ? d * 14 + t / 45 : u * 8 - t / 45;
    byte n = p / 32, suivante = (n + 1) % 8;
    unsigned int f = (p % 32) * 8;
    unsigned int v = (15 + forme * 240U / 255) * fondu / 255;
    byte c[3];
    for (byte x = 0; x < 3; x++) {
      c[x] = ((unsigned long)INDE[n][x] * (256 - f) + (unsigned long)INDE[suivante][x] * f) / 256 * v / 255;
    }
    regler(i, c[0], c[1], c[2]);
  }
  for (byte k = 0; k < NB_ROUGES; k++) {
    byte forme = formeMandala(figure, ROUGES[k].u, ROUGES[k].d, ouverture, t);
    rouges[k] = (15 + forme * 240U / 255) * fondu / 255;
  }
}

// ---- Modes et commandes
void changerMode(byte m) {
  mode = m;
  test = 0;
  changement = millis();
  aEnregistrer = true;
}

void lirePoussoir() {
  static bool etat = HIGH, brut = HIGH;
  static unsigned long depuis = 0;
  bool lu = digitalRead(POUSSOIR);
  if (lu != brut) {
    brut = lu;
    depuis = millis();
  }
  if (brut != etat && millis() - depuis > 30) {   // rebonds du contact ignorés
    etat = brut;
    if (etat == LOW) changerMode(mode % NB_MODES + 1);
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
  if (m >= 1 && m <= NB_MODES && m != ETEINT) mode = m;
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
  else {
    remplir(0, 0, 0);
    for (byte k = 0; k < NB_ROUGES; k++) rouges[k] = 0;
  }
  afficher();
}
