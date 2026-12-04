// Averted: Arduino side.
//
// Listens on serial for lines like <-42.5,-8.0> (pan, tilt in degrees,
// 0 = facing the room) and moves two servos there. The computer already
// shapes the motion, so this only adds a light per-step limit to keep the
// servos from buzzing on noisy input, plus a watchdog: if the computer
// goes quiet for 2 seconds, the mirror slowly comes home.

#include <Servo.h>

const uint8_t PAN_PIN = 9;
const uint8_t TILT_PIN = 10;

// Trim these to your mount: the servo angle that makes the mirror face straight out.
const float PAN_CENTER = 90.0;
const float TILT_CENTER = 90.0;
const float PAN_LIMIT = 70.0;
const float TILT_LIMIT = 30.0;

const float MAX_STEP_DEG = 8.0;       // per 5 ms tick, about 1600 deg/s: only stops glitches
const float HOME_STEP_DEG = 0.05;     // slow drift home when the computer stops talking
const unsigned long TICK_MS = 5;
const unsigned long WATCHDOG_MS = 2000;

Servo panServo, tiltServo;
float panTarget = 0, tiltTarget = 0;
float panNow = 0, tiltNow = 0;
unsigned long lastMsg = 0, lastTick = 0;

char buf[32];
uint8_t len = 0;
bool inFrame = false;

float clampf(float x, float lo, float hi) { return x < lo ? lo : (x > hi ? hi : x); }

float approach(float now, float target, float step) {
  float d = target - now;
  if (d > step) return now + step;
  if (d < -step) return now - step;
  return target;
}

void handleLine(const char *s) {
  char *comma = strchr(s, ',');
  if (!comma) return;
  float p = atof(s);
  float t = atof(comma + 1);
  panTarget = clampf(p, -PAN_LIMIT, PAN_LIMIT);
  tiltTarget = clampf(t, -TILT_LIMIT, TILT_LIMIT);
  lastMsg = millis();
}

void readSerial() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '<') { inFrame = true; len = 0; continue; }
    if (!inFrame) continue;
    if (c == '>') { buf[len] = '\0'; handleLine(buf); inFrame = false; continue; }
    if (len < sizeof(buf) - 1) buf[len++] = c; else inFrame = false;  // too long: drop it
  }
}

void setup() {
  Serial.begin(115200);
  panServo.attach(PAN_PIN);
  tiltServo.attach(TILT_PIN);
  panServo.write(PAN_CENTER);
  tiltServo.write(TILT_CENTER);
}

void loop() {
  readSerial();
  unsigned long now = millis();
  if (now - lastTick < TICK_MS) return;
  lastTick = now;

  bool stale = (now - lastMsg) > WATCHDOG_MS;
  float step = stale ? HOME_STEP_DEG : MAX_STEP_DEG;
  if (stale) { panTarget = 0; tiltTarget = 0; }

  panNow = approach(panNow, panTarget, step);
  tiltNow = approach(tiltNow, tiltTarget, step);
  panServo.writeMicroseconds(1500 + (int)((PAN_CENTER - 90.0 + panNow) * 10.0));
  tiltServo.writeMicroseconds(1500 + (int)((TILT_CENTER - 90.0 + tiltNow) * 10.0));
}
