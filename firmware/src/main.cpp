// Desktop companion — ESP32 firmware
// Reads JSON commands over USB-serial, drives a GC9A01 240x240 round TFT (eyes)
// and two SG90 servos (hands/arms).

#include <Arduino.h>
#include <ArduinoJson.h>
#include <ESP32Servo.h>
#include <TFT_eSPI.h>

// -------- pins --------
static const int SERVO_LEFT_PIN  = 25;
static const int SERVO_RIGHT_PIN = 26;

// -------- globals --------
TFT_eSPI tft = TFT_eSPI();
Servo servoLeft;
Servo servoRight;

enum EyeState { NEUTRAL, HAPPY, SAD, SLEEPY, CURIOUS, SURPRISED };
EyeState eye = NEUTRAL;
bool waving = false;
unsigned long waveStart = 0;
unsigned long lastBlink = 0;
bool blinkOn = false;

// -------- eye rendering (simple primitives) --------
static void drawEye(int cx, int cy, EyeState s) {
  const int r = 40;
  tft.fillCircle(cx, cy, r + 4, TFT_BLACK);
  switch (s) {
    case HAPPY:
      tft.drawArc(cx, cy, r, r - 6, 180, 360, TFT_WHITE, TFT_BLACK);
      break;
    case SAD:
      tft.drawArc(cx, cy, r, r - 6, 0, 180, TFT_WHITE, TFT_BLACK);
      break;
    case SLEEPY:
      tft.fillRect(cx - r, cy - 4, 2 * r, 8, TFT_WHITE);
      break;
    case CURIOUS:
      tft.fillCircle(cx, cy, r, TFT_WHITE);
      tft.fillCircle(cx + 10, cy - 6, r / 2, TFT_BLACK);
      break;
    case SURPRISED:
      tft.fillCircle(cx, cy, r + 8, TFT_WHITE);
      tft.fillCircle(cx, cy, r / 3, TFT_BLACK);
      break;
    case NEUTRAL:
    default:
      tft.fillCircle(cx, cy, r, TFT_WHITE);
      tft.fillCircle(cx, cy, r / 3, TFT_BLACK);
      break;
  }
}

static void renderFrame() {
  // Single round display. We draw one eye centred. If you wire two panels
  // on different CS pins, extend here.
  if (blinkOn) {
    tft.fillScreen(TFT_BLACK);
    tft.fillRect(80, 118, 80, 4, TFT_WHITE);
  } else {
    drawEye(120, 120, eye);
  }
}

// -------- servos --------
static void setHands(int left, int right) {
  servoLeft.write(constrain(left, 0, 180));
  servoRight.write(constrain(right, 0, 180));
}

static void waveTick() {
  if (!waving) return;
  unsigned long t = millis() - waveStart;
  if (t > 1500) { waving = false; setHands(90, 90); return; }
  int a = (sin(t / 150.0) * 40) + 90;
  setHands(a, 180 - a);
}

// -------- serial parsing --------
static void applyCommand(const JsonDocument &doc) {
  if (doc.containsKey("eye")) {
    const char* s = doc["eye"];
    if      (!strcmp(s, "happy"))     eye = HAPPY;
    else if (!strcmp(s, "sad"))       eye = SAD;
    else if (!strcmp(s, "sleepy"))    eye = SLEEPY;
    else if (!strcmp(s, "curious"))   eye = CURIOUS;
    else if (!strcmp(s, "surprised")) eye = SURPRISED;
    else                              eye = NEUTRAL;
  }
  if (doc.containsKey("wave") && doc["wave"].as<bool>()) {
    waving = true;
    waveStart = millis();
  }
  if (doc.containsKey("blink") && doc["blink"].as<bool>()) {
    blinkOn = true;
    lastBlink = millis();
  }
  Serial.println("{\"ok\":true}");
}

static String inbuf;

static void readSerial() {
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\n') {
      JsonDocument doc;
      DeserializationError err = deserializeJson(doc, inbuf);
      if (!err) applyCommand(doc);
      else Serial.printf("{\"ok\":false,\"err\":\"%s\"}\n", err.c_str());
      inbuf = "";
    } else if (inbuf.length() < 512) {
      inbuf += c;
    }
  }
}

// -------- arduino --------
void setup() {
  Serial.begin(115200);
  tft.init();
  tft.setRotation(0);
  tft.fillScreen(TFT_BLACK);
  servoLeft.attach(SERVO_LEFT_PIN);
  servoRight.attach(SERVO_RIGHT_PIN);
  setHands(90, 90);
  renderFrame();
  Serial.println("{\"ok\":true,\"state\":\"boot\"}");
}

void loop() {
  readSerial();
  waveTick();

  // auto-blink ~every 4s
  unsigned long now = millis();
  if (!blinkOn && now - lastBlink > 4000) {
    blinkOn = true; lastBlink = now;
    renderFrame();
  }
  if (blinkOn && now - lastBlink > 120) {
    blinkOn = false;
    renderFrame();
  }

  // re-render if eye changed (simple dirty flag would be better)
  static EyeState lastEye = (EyeState)-1;
  if (lastEye != eye) { lastEye = eye; renderFrame(); }

  delay(10);
}
