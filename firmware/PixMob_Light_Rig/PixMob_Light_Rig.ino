#include <Wire.h>
#include <Adafruit_APDS9960.h>
#include <ctype.h>

Adafruit_APDS9960 sensor;
const byte LEDS[] = {4,5,6,7};
const char *const COLORS[] = {"DARK","RED","GREEN","BLUE","WHITE"};
const unsigned long SAMPLE_MS = 50;
char input[64];
byte used = 0;
bool overflow = false, sensorOK = false;
int8_t color = -1;
unsigned long calStart, calDuration, sequence, lastSample, settledAt;

void setMode(int8_t next) {
  for (byte i=0; i<4; ++i) digitalWrite(LEDS[i], LOW);
  if (next > 0) digitalWrite(LEDS[next-1], HIGH);
  color = next;
  settledAt = millis();
}

void info() {
  Serial.print(F("INFO,PIXMOB_RIG_V1,gain=64,integration_ms="));
  Serial.print(sensorOK ? sensor.getADCIntegrationTime() : 0, 2);
  Serial.print(F(",interval_ms=50,sensor_ok="));
  Serial.println(sensorOK ? 1 : 0);
}

void processLine() {
  char *save = NULL;
  char *op = strtok_r(input, " ", &save);
  char *arg = strtok_r(NULL, " ", &save);
  char *duration = strtok_r(NULL, " ", &save);
  if (!op) return;
  if (!strcmp(op,"INFO") && !arg) { info(); return; }
  if (!strcmp(op,"OBSERVE") && !arg) {
    setMode(-1); Serial.println(F("ACK,OBSERVE")); return;
  }
  if (!strcmp(op,"MARK") && arg && !duration && strlen(arg)<=24) {
    for (char *p=arg; *p; ++p) if (!isalnum(*p) && *p!='_' && *p!='-') {
      Serial.println(F("ERR,MARK")); return;
    }
    Serial.print(F("MARK,")); Serial.print(arg); Serial.print(',');
    Serial.print(sequence); Serial.print(','); Serial.println(millis()); return;
  }
  if (!strcmp(op,"CAL") && arg && duration && !strtok_r(NULL," ",&save) && sensorOK) {
    char *end;
    long ms = strtol(duration, &end, 10);
    if (!*end && ms>=100 && ms<=5000) {
      for (byte i=0; i<5; ++i) if (!strcmp(arg,COLORS[i])) {
        setMode(i); calStart=millis(); calDuration=ms;
        Serial.print(F("ACK,CAL,")); Serial.println(COLORS[i]); return;
      }
    }
  }
  Serial.println(F("ERR,COMMAND"));
}

void setup() {
  for (byte pin : LEDS) { digitalWrite(pin, LOW); pinMode(pin, OUTPUT); }
  Serial.begin(115200);
  Serial.println(F("BOOT,PIXMOB_RIG_V1"));
  sensorOK = sensor.begin(10,APDS9960_AGAIN_64X);
  if (sensorOK) {
    sensor.enableGesture(false); sensor.enableProximity(false); sensor.enableColor(true);
  }
  Wire.setWireTimeout(10000, true);
  info();
}

void loop() {
  for (byte budget=0; budget<32 && Serial.available(); ++budget) {
    char c=Serial.read();
    if (c=='\n' || c=='\r') {
      if (overflow) Serial.println(F("ERR,LENGTH"));
      else if (used) { input[used]='\0'; processLine(); }
      used=0; overflow=false;
    } else if (used+1 < sizeof(input)) input[used++]=c;
    else overflow=true;
  }
  unsigned long now=millis();
  if (color>=0 && now-calStart>=calDuration) setMode(-1);
  if (now-lastSample<SAMPLE_MS) return;
  lastSample=now;
  uint16_t r=0,g=0,b=0,c=0;
  const char *status="SENSOR_ERROR";
  if (sensorOK && sensor.colorDataReady()) {
    sensor.getColorData(&r,&g,&b,&c);
    status=millis()-settledAt<50 ? "SETTLING" : "OK";
  } else if (sensorOK) status="NO_DATA";
  if (Wire.getWireTimeoutFlag()) { status="I2C_ERROR"; Wire.clearWireTimeoutFlag(); }
  Serial.print(F("S,")); Serial.print(sequence++); Serial.print(','); Serial.print(now);
  Serial.print(','); Serial.print(color<0 ? "OBSERVE" : COLORS[color]);
  Serial.print(','); Serial.print(r); Serial.print(','); Serial.print(g);
  Serial.print(','); Serial.print(b); Serial.print(','); Serial.print(c);
  Serial.print(','); Serial.println(status);
}

