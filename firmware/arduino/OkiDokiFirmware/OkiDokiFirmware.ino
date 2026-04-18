// Oki-Doki companion firmware (monkey build)
//   SSD1306 128x64 OLED (I2C 0x3C, SDA=21, SCL=22) — renders both eyes
//   2x SG90 servos (GPIO 25, 26)                    — left + right arms
//   Non-blocking state machine · mood → {eye, arm} pattern
//
// Protocol: see include/protocol.h

// #include <Arduino.h>  // Arduino IDE adds this automatically
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <ArduinoJson.h>
#include <ESP32Servo.h>

// ---- hardware ----
#define SCREEN_W 128
#define SCREEN_H 64
#define OLED_RESET -1
#define OLED_ADDR 0x3C
#define SDA_PIN 21
#define SCL_PIN 22
#define SERVO_L_PIN 25
#define SERVO_R_PIN 26

// Safety clamps
static const int SERVO_MIN = 35;
static const int SERVO_MAX = 145;
static const int SERVO_CENTER = 90;

Adafruit_SSD1306 oled(SCREEN_W, SCREEN_H, &Wire, OLED_RESET);
Servo servoL, servoR;

// ---- moods ----
enum Mood {
  M_NEUTRAL, M_HAPPY, M_LOVING, M_EXCITED, M_SURPRISED,
  M_CURIOUS, M_SLEEPY, M_SAD, M_ANGRY, M_SHY, M_THINKING, M_DANCING
};

struct MoodSpec {
  const char* name;
  uint8_t     eyeStyle;     // 0 neutral, 1 happy (^^), 2 sad, 3 sleepy, 4 surprised, 5 curious, 6 angry, 7 loving, 8 shy, 9 thinking, 10 dancing
  uint8_t     flipPattern;  // 0 rest, 1 wave both, 2 paddle alt, 3 stretch, 4 droop, 5 slap, 6 pull-in, 7 wiggle
  uint8_t     repeats;
  uint16_t    stepMs;       // delay between motion steps
  int8_t      amplitude;    // degrees from center
};

static const MoodSpec MOODS[] = {
  //  name          eye flip rep stepMs amp
  {"neutral",      0,  0,   0,  0,     0 },
  {"happy",        1,  1,   2,  180,   40},
  {"loving",       7,  1,   3,  260,   20},
  {"excited",      4,  2,   5,  100,   45},
  {"surprised",    4,  3,   1,  90,    55},
  {"curious",      5,  7,   1,  200,   30},
  {"sleepy",       3,  0,   0,  0,     0 },
  {"sad",          2,  4,   1,  400,   15},
  {"angry",        6,  5,   4,  90,    50},
  {"shy",          8,  6,   1,  260,   12},
  {"thinking",     9,  2,   2,  240,   25},
  {"dancing",     10,  2,   6,  160,   40},
};

static const size_t NUM_MOODS = sizeof(MOODS) / sizeof(MOODS[0]);

// ---- state ----
Mood currentMood = M_NEUTRAL;
float intensity  = 1.0f;

// Eye animation state
int eyeBlinkH = 34;        // target eye height
int eyeBlinkHCur = 34;
int eyeLookX = 0;
int eyeLookY = 0;
unsigned long lastBlink = 0;
unsigned long lastDraw = 0;
bool blinking = false;
int blinkPhase = 0;        // 0 open, 1 closing, 2 opening

// Flipper animation state
int flipStep = 0;
int flipRepeat = 0;
unsigned long flipNextAt = 0;
unsigned long coolDownUntil = 0;
int flipTargetL = SERVO_CENTER, flipTargetR = SERVO_CENTER;

// ---- utilities ----
static int clampServo(int v) { return v < SERVO_MIN ? SERVO_MIN : (v > SERVO_MAX ? SERVO_MAX : v); }

static void writeServos(int l, int r) {
  servoL.write(clampServo(l));
  servoR.write(clampServo(r));
}

// ---- eye rendering ----
//  eye geometry — positioned for the monkey puppet cutout
//  EYE_Y=8 straddles the yellow (0-15) / cyan (16-63) phosphor boundary, so
//  each eye has a yellow top strip + cyan body — two-tone pop without
//  any color control. PUPIL bumped to 12 with a small catchlight so the
//  eyes look wet / alive instead of flat.
static const int EYE_W  = 34;
static const int EYE_H  = 36;
static const int EYE_Y  = 8;
static const int L_X    = 18;
static const int R_X    = 76;
static const int PUPIL  = 12;

static void drawHalfEye(int x, int h, bool topHalf) {
  // draw eye rounded rect then mask half
  oled.fillRoundRect(x, EYE_Y, EYE_W, h, 10, SSD1306_WHITE);
  if (topHalf)
    oled.fillRect(x, EYE_Y + h/2, EYE_W, h/2 + 1, SSD1306_BLACK);
  else
    oled.fillRect(x, EYE_Y, EYE_W, h/2, SSD1306_BLACK);
}

static void drawEyeRect(int x, int h) {
  oled.fillRoundRect(x, EYE_Y, EYE_W, h, 10, SSD1306_WHITE);
}

static void drawPupil(int x, int h, int dx, int dy) {
  int px = x + EYE_W/2 - PUPIL/2 + dx;
  int py = EYE_Y + h/2 - PUPIL/2 + dy;
  px = constrain(px, x + 3, x + EYE_W - PUPIL - 3);
  py = constrain(py, EYE_Y + 3, EYE_Y + h - PUPIL - 3);
  int cx = px + PUPIL/2, cy = py + PUPIL/2;
  oled.fillCircle(cx, cy, PUPIL/2, SSD1306_BLACK);
  // catchlight — tiny white sparkle top-right of each pupil
  oled.fillCircle(cx + 2, cy - 2, 2, SSD1306_WHITE);
}

static void drawEyebrow(int x, bool angry) {
  if (!angry) return;
  // thick triangular brow slanting down toward the nose bridge
  int y0 = EYE_Y - 5;
  if (x == L_X) oled.fillTriangle(x, y0 + 6, x + EYE_W, y0,          x + EYE_W, y0 + 6, SSD1306_WHITE);
  else          oled.fillTriangle(x, y0,     x + EYE_W, y0 + 6,      x,        y0 + 6,  SSD1306_WHITE);
}

static void drawHeart(int cx, int cy, int r) {
  oled.fillCircle(cx - r/2, cy - r/3, r/2, SSD1306_WHITE);
  oled.fillCircle(cx + r/2, cy - r/3, r/2, SSD1306_WHITE);
  oled.fillTriangle(cx - r, cy, cx + r, cy, cx, cy + r, SSD1306_WHITE);
}

static void renderEyes() {
  oled.clearDisplay();
  int h = eyeBlinkHCur;
  if (h < 2) h = 2;

  const MoodSpec& m = MOODS[currentMood];
  switch (m.eyeStyle) {
    case 0: // neutral
      drawEyeRect(L_X, h); drawEyeRect(R_X, h);
      drawPupil(L_X, h, eyeLookX, eyeLookY);
      drawPupil(R_X, h, eyeLookX, eyeLookY);
      break;
    case 1: // happy — curved-up arcs (show bottom half only)
      drawHalfEye(L_X, h, true);
      drawHalfEye(R_X, h, true);
      break;
    case 2: // sad — drooping (show top half)
      drawHalfEye(L_X, h, false);
      drawHalfEye(R_X, h, false);
      // small tear
      oled.fillCircle(L_X + 4, EYE_Y + h + 3, 2, SSD1306_WHITE);
      break;
    case 3: // sleepy — thin slits
      oled.fillRoundRect(L_X, EYE_Y + h/2 - 2, EYE_W, 4, 2, SSD1306_WHITE);
      oled.fillRoundRect(R_X, EYE_Y + h/2 - 2, EYE_W, 4, 2, SSD1306_WHITE);
      break;
    case 4: // surprised — bigger, tiny pupil
      oled.fillRoundRect(L_X - 2, EYE_Y - 2, EYE_W + 4, h + 4, 12, SSD1306_WHITE);
      oled.fillRoundRect(R_X - 2, EYE_Y - 2, EYE_W + 4, h + 4, 12, SSD1306_WHITE);
      oled.fillCircle(L_X + EYE_W/2, EYE_Y + h/2, 3, SSD1306_BLACK);
      oled.fillCircle(R_X + EYE_W/2, EYE_Y + h/2, 3, SSD1306_BLACK);
      break;
    case 5: // curious — asymmetric, pupils up
      drawEyeRect(L_X, h);
      drawEyeRect(R_X, h + 2);
      drawPupil(L_X, h,      eyeLookX, -3);
      drawPupil(R_X, h + 2,  eyeLookX, -3);
      break;
    case 6: // angry — slits + brows
      oled.fillRoundRect(L_X, EYE_Y + h/3,   EYE_W, h/3, 6, SSD1306_WHITE);
      oled.fillRoundRect(R_X, EYE_Y + h/3,   EYE_W, h/3, 6, SSD1306_WHITE);
      drawEyebrow(L_X, true); drawEyebrow(R_X, true);
      break;
    case 7: // loving — happy + tiny heart between
      drawHalfEye(L_X, h, true);
      drawHalfEye(R_X, h, true);
      drawHeart(SCREEN_W/2, EYE_Y - 4, 4);
      break;
    case 8: // shy — half-closed, look away
      drawEyeRect(L_X, h/2); drawEyeRect(R_X, h/2);
      drawPupil(L_X, h/2,  6, 0);
      drawPupil(R_X, h/2,  6, 0);
      break;
    case 9: // thinking — one squinted, look up
      drawEyeRect(L_X, h);
      oled.fillRoundRect(R_X, EYE_Y + h/4, EYE_W, h/2, 6, SSD1306_WHITE);
      drawPupil(L_X, h, 2, -4);
      break;
    case 10: // dancing — happy with bouncing pupils
      drawEyeRect(L_X, h); drawEyeRect(R_X, h);
      drawPupil(L_X, h, eyeLookX,  0);
      drawPupil(R_X, h, -eyeLookX, 0);
      break;
  }
  oled.display();
}

// ---- flipper patterns (non-blocking, driven by flipStep / flipNextAt) ----
static void advanceFlipperAnim(unsigned long now) {
  if (now < flipNextAt) return;
  if (now < coolDownUntil) return;

  const MoodSpec& m = MOODS[currentMood];
  if (m.flipPattern == 0 || m.repeats == 0) {
    writeServos(SERVO_CENTER, SERVO_CENTER);
    return;
  }
  if (flipRepeat >= m.repeats) {
    writeServos(SERVO_CENTER, SERVO_CENTER);
    if (intensity >= 0.8f) coolDownUntil = now + 300;
    return;
  }

  int amp = (int)(m.amplitude * intensity);
  uint16_t step = max<uint16_t>(60u, (uint16_t)(m.stepMs / max(0.3f, intensity)));

  int l = SERVO_CENTER, r = SERVO_CENTER;
  switch (m.flipPattern) {
    case 1: // wave both — synchronous up/down
      if (flipStep % 2 == 0) { l = SERVO_CENTER + amp; r = SERVO_CENTER + amp; }
      else                   { l = SERVO_CENTER - amp; r = SERVO_CENTER - amp; }
      break;
    case 2: // paddle alternate
      if (flipStep % 2 == 0) { l = SERVO_CENTER + amp; r = SERVO_CENTER - amp; }
      else                   { l = SERVO_CENTER - amp; r = SERVO_CENTER + amp; }
      break;
    case 3: // stretch out then back
      if (flipStep % 2 == 0) { l = SERVO_CENTER + amp; r = SERVO_CENTER - amp; }
      else                   { l = SERVO_CENTER;       r = SERVO_CENTER;       }
      break;
    case 4: // droop — down then back
      if (flipStep % 2 == 0) { l = SERVO_CENTER - amp; r = SERVO_CENTER - amp; }
      else                   { l = SERVO_CENTER;       r = SERVO_CENTER;       }
      break;
    case 5: // slap — hard alternating outwards
      if (flipStep % 2 == 0) { l = SERVO_CENTER + amp; r = SERVO_CENTER + amp; }
      else                   { l = SERVO_CENTER;       r = SERVO_CENTER;       }
      break;
    case 6: // pull-in — inward
      if (flipStep % 2 == 0) { l = SERVO_CENTER - amp; r = SERVO_CENTER + amp; }
      else                   { l = SERVO_CENTER;       r = SERVO_CENTER;       }
      break;
    case 7: // wiggle — tiny
      if (flipStep % 2 == 0) { l = SERVO_CENTER + amp/2; r = SERVO_CENTER - amp/2; }
      else                   { l = SERVO_CENTER - amp/2; r = SERVO_CENTER + amp/2; }
      break;
  }
  writeServos(l, r);

  flipStep++;
  if (flipStep >= 2) { flipStep = 0; flipRepeat++; }
  flipNextAt = now + step;
}

// ---- blink / ambient ----
static void advanceBlink(unsigned long now) {
  if (!blinking) {
    if (now - lastBlink > 4000) {
      blinking = true; blinkPhase = 1; lastBlink = now;
    }
    return;
  }
  if (now - lastDraw < 18) return;
  lastDraw = now;
  if (blinkPhase == 1) {
    eyeBlinkHCur -= 4;
    if (eyeBlinkHCur <= 2) { eyeBlinkHCur = 2; blinkPhase = 2; }
  } else if (blinkPhase == 2) {
    eyeBlinkHCur += 4;
    if (eyeBlinkHCur >= eyeBlinkH) { eyeBlinkHCur = eyeBlinkH; blinking = false; blinkPhase = 0; }
  }
  renderEyes();
}

// ---- command parsing ----
static int moodIndexByName(const char* s) {
  for (size_t i = 0; i < NUM_MOODS; i++) if (strcmp(MOODS[i].name, s) == 0) return (int)i;
  return -1;
}

static void applyMood(int idx, float newIntensity) {
  if (idx < 0 || (size_t)idx >= NUM_MOODS) return;
  currentMood = (Mood)idx;
  intensity = constrain(newIntensity, 0.0f, 1.0f);
  flipStep = 0; flipRepeat = 0; flipNextAt = 0;
  renderEyes();
}

static void handleLine(const String& line) {
  JsonDocument doc;
  auto err = deserializeJson(doc, line);
  if (err) {
    Serial.print("{\"ok\":false,\"err\":\"");
    Serial.print(err.c_str());
    Serial.println("\"}");
    return;
  }

  if (doc["mood"].is<const char*>()) {
    float it = doc["intensity"].is<float>() ? doc["intensity"].as<float>() : 1.0f;
    int idx = moodIndexByName(doc["mood"].as<const char*>());
    applyMood(idx, it);
  }
  if (doc["blink"].as<bool>()) {
    blinking = true; blinkPhase = 1; lastBlink = millis();
  }
  if (doc["flipper_left"].is<int>() || doc["flipper_right"].is<int>()) {
    int l = doc["flipper_left"].is<int>()  ? doc["flipper_left"].as<int>()  : SERVO_CENTER;
    int r = doc["flipper_right"].is<int>() ? doc["flipper_right"].as<int>() : SERVO_CENTER;
    writeServos(l, r);
  }
  Serial.println("{\"ok\":true}");
}

// ---- arduino ----
static String inbuf;

void setup() {
  Serial.begin(115200);
  Wire.begin(SDA_PIN, SCL_PIN);

  if (!oled.begin(SSD1306_SWITCHCAPVCC, OLED_ADDR)) {
    Serial.println("{\"boot\":false,\"err\":\"oled\"}");
    while (true) delay(1000);
  }

  ESP32PWM::allocateTimer(0);
  ESP32PWM::allocateTimer(1);
  ESP32PWM::allocateTimer(2);
  ESP32PWM::allocateTimer(3);
  servoL.setPeriodHertz(50);
  servoR.setPeriodHertz(50);
  servoL.attach(SERVO_L_PIN, 500, 2400);
  servoR.attach(SERVO_R_PIN, 500, 2400);
  writeServos(SERVO_CENTER, SERVO_CENTER);

  renderEyes();
  Serial.println("{\"boot\":true,\"ver\":\"0.1.0\"}");
}

void loop() {
  // serial
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\n') { handleLine(inbuf); inbuf = ""; }
    else if (inbuf.length() < 200) inbuf += c;
  }

  unsigned long now = millis();
  advanceBlink(now);
  advanceFlipperAnim(now);

  delay(5);
}
