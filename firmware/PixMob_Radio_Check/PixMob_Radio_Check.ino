#include <SPI.h>
#include <Wire.h>
#include <Adafruit_APDS9960.h>

// CC1101 IDLE-only wiring/SPI check. No RF frequency setup, FIFO access,
// reception, transmission, or synthesizer calibration is implemented.
// TI SWRS061I: sections 10.2-10.4, 19.1.2 and 29.3.
// https://www.ti.com/lit/ds/symlink/cc1101.pdf
// Mega outputs CSN/SCK/MOSI require the fitted 1k/2k level dividers.
// D2/GDO0 and D50/MISO remain inputs WITHOUT the Mega's 5V pull-ups.
const uint8_t RADIO_CSN = 53;
const uint8_t RADIO_GDO0 = 2;
const uint8_t REG_PKTLEN = 0x06;
const uint8_t STATUS_PARTNUM = 0x30;
const uint8_t STATUS_VERSION = 0x31;
const uint8_t STATUS_MARCSTATE = 0x35;
const uint8_t CMD_RESET = 0x30;
const uint8_t CMD_IDLE = 0x36;
const uint32_t READY_TIMEOUT_US = 10000;
const SPISettings RADIO_SPI(125000, MSBFIRST, SPI_MODE0);

Adafruit_APDS9960 sensor;
const uint8_t LED_PINS[4] = {4, 5, 6, 7};
const char *const STATE_NAMES[5] = {"DARK", "RED", "GREEN", "BLUE", "WHITE"};
const uint32_t STATE_MS = 2000;
const uint32_t SAMPLE_MS = 50;
const uint32_t SETTLE_MS = 50;
uint8_t state = 0;
uint32_t stateStarted = 0;
uint32_t lastSample = 0;
bool sensorReady = false;

void printHex(uint8_t value) {
  Serial.print(F("0x"));
  if (value < 16) Serial.print('0');
  Serial.print(value, HEX);
}

bool waitRadioReady() {
  const uint32_t started = micros();
  while (digitalRead(MISO) != LOW) {
    if (micros() - started >= READY_TIMEOUT_US) return false;
  }
  return true;
}

void releaseRadio() {
  digitalWrite(RADIO_CSN, HIGH);
  SPI.endTransaction();
}

bool selectRadio() {
  SPI.beginTransaction(RADIO_SPI);
  digitalWrite(RADIO_CSN, LOW);
  if (waitRadioReady()) return true;
  releaseRadio();
  Serial.println(F("# radio_error=SO_ready_timeout"));
  return false;
}

// This is the only command-strobe path. Its allowlist excludes every
// command which starts RX, TX, calibration, WOR or the synthesizer.
bool strobeSelected(uint8_t command) {
  if (command != CMD_RESET && command != CMD_IDLE) return false;
  SPI.transfer(command);
  if (command == CMD_RESET) {
    delayMicroseconds(10);
    return waitRadioReady();
  }
  return true;
}

bool idleRadio() {
  if (!selectRadio()) return false;
  const bool ok = strobeSelected(CMD_IDLE);
  releaseRadio();
  delayMicroseconds(100);
  return ok;
}

bool resetRadio() {
  // SPI is not yet enabled: establish TI's manual power-up sequence.
  digitalWrite(SCK, HIGH);
  pinMode(SCK, OUTPUT);
  digitalWrite(MOSI, LOW);
  pinMode(MOSI, OUTPUT);
  digitalWrite(RADIO_CSN, LOW);
  delayMicroseconds(50);
  digitalWrite(RADIO_CSN, HIGH);
  delayMicroseconds(50);
  digitalWrite(RADIO_CSN, LOW);
  const bool ready = waitRadioReady();
  // SS is already an output, so SPI.begin does not raise CSn. Mode 0
  // lowers SCLK before the first positive edge of the SRES byte.
  SPI.begin();
  SPI.beginTransaction(RADIO_SPI);
  const bool resetOk = ready && strobeSelected(CMD_RESET);
  releaseRadio();
  if (!resetOk) Serial.println(F("# radio_error=reset_ready_timeout"));
  return resetOk;
}

bool readRadio(uint8_t address, uint8_t &value) {
  uint8_t header;
  if (address == REG_PKTLEN) {
    header = address | 0x80;
  } else if (address == STATUS_PARTNUM || address == STATUS_VERSION ||
             address == STATUS_MARCSTATE) {
    // Status registers MUST have both READ and BURST set, individually.
    // E.g. MARCSTATE is read with 0xF5; 0x35/0xB5 would command TX.
    header = address | 0xC0;
  } else {
    return false;
  }
  if (!selectRadio()) return false;
  const uint8_t status = SPI.transfer(header);
  value = SPI.transfer(0);
  releaseRadio();
  return (status & 0x80) == 0;
}

// Restrict all configuration writes to the packet-length scratch register.
bool writePacketLength(uint8_t value) {
  if (!selectRadio()) return false;
  const uint8_t status = SPI.transfer(REG_PKTLEN);
  SPI.transfer(value);
  releaseRadio();
  return (status & 0x80) == 0;
}

bool readIdle(uint8_t &marcState) {
  return readRadio(STATUS_MARCSTATE, marcState) && (marcState & 0x1F) == 1;
}

bool checkRadioRegisters() {
  if (!resetRadio()) return false;
  if (!idleRadio()) return false;
  Serial.println(F("# radio_reset=PASS; allowed_strobes=SRES,SIDLE; spi_hz=125000; spi_mode=0"));
  uint8_t referencePart = 0xFF;
  uint8_t referenceVersion = 0xFF;
  bool identityOk = true;
  for (uint8_t round = 0; round < 10; ++round) {
    uint8_t part = 0xFF, version = 0xFF, marc = 0xFF;
    const bool partOk = readRadio(STATUS_PARTNUM, part);
    const bool versionOk = readRadio(STATUS_VERSION, version);
    const bool idleOk = readIdle(marc);
    if (round == 0) { referencePart = part; referenceVersion = version; }
    const bool ok = partOk && versionOk && idleOk && part == 0 &&
        version != 0 && version != 0xFF && part == referencePart &&
        version == referenceVersion;
    identityOk = identityOk && ok;
    Serial.print(F("# radio_identity round=")); Serial.print(round + 1);
    Serial.print(F(" partnum=")); printHex(part);
    Serial.print(F(" version=")); printHex(version);
    Serial.print(F(" marcstate=")); printHex(marc);
    Serial.print(F(" result=")); Serial.println(ok ? F("PASS") : F("FAIL"));
    if (!ok) break;
  }
  // Stable, plausible IDs plus writable readback establish SPI operation;
  // they do not authenticate the module or establish its usable RF band.
  if (!identityOk) return false;
  uint8_t original = 0;
  if (!readRadio(REG_PKTLEN, original)) return false;
  Serial.print(F("# radio_pktlen_original=")); printHex(original); Serial.println();
  bool scratchOk = true;
  for (uint8_t round = 0; round < 10; ++round) {
    const uint8_t pattern = (round & 1) ? 0xAA : 0x55;
    uint8_t before = 0, observed = 0, restored = 0, marc = 0xFF;
    const bool beforeOk = readRadio(REG_PKTLEN, before) && before == original;
    const bool idleBefore = readIdle(marc);
    if (!beforeOk || !idleBefore) {
      Serial.println(F("# radio_error=scratch_precondition_failed"));
      scratchOk = false;
      break;
    }
    const bool writeOk = writePacketLength(pattern);
    const bool readOk = readRadio(REG_PKTLEN, observed);
    // Restore even if write/read reported failure: a failed status does not
    // prove that the write was ignored. Never short-circuit restoration.
    const bool restoreWriteOk = writePacketLength(original);
    const bool restoreReadOk = readRadio(REG_PKTLEN, restored);
    const bool idleAfter = readIdle(marc);
    const bool ok = writeOk && readOk && observed == pattern &&
        restoreWriteOk && restoreReadOk && restored == original && idleAfter;
    Serial.print(F("# radio_scratch round=")); Serial.print(round + 1);
    Serial.print(F(" before=")); printHex(before);
    Serial.print(F(" wrote=")); printHex(pattern);
    Serial.print(F(" read=")); printHex(observed);
    Serial.print(F(" restored=")); printHex(restored);
    Serial.print(F(" marcstate=")); printHex(marc);
    Serial.print(F(" result=")); Serial.println(ok ? F("PASS") : F("FAIL"));
    if (!ok) { scratchOk = false; break; }
  }
  // Final independent readback verifies exact restoration on the success path.
  uint8_t finalValue = 0;
  const bool finalRestoreOk = readRadio(REG_PKTLEN, finalValue) && finalValue == original;
  Serial.print(F("# radio_pktlen_final=")); printHex(finalValue);
  Serial.print(F(" restored=")); Serial.println(finalRestoreOk ? F("PASS") : F("FAIL"));
  return scratchOk && finalRestoreOk;
}

void applyState() {
  for (uint8_t i = 0; i < 4; ++i) digitalWrite(LED_PINS[i], LOW);
  if (state > 0) digitalWrite(LED_PINS[state - 1], HIGH);
}

void setup() {
  pinMode(RADIO_GDO0, INPUT);
  digitalWrite(RADIO_GDO0, LOW);
  pinMode(MISO, INPUT);
  digitalWrite(MISO, LOW);
  digitalWrite(RADIO_CSN, HIGH);
  pinMode(RADIO_CSN, OUTPUT);
  for (uint8_t i = 0; i < 4; ++i) {
    digitalWrite(LED_PINS[i], LOW);
    pinMode(LED_PINS[i], OUTPUT);
  }
  Serial.begin(115200);
  Serial.println(F("# PixMob CC1101 IDLE-only SPI check; RF commands disabled"));
  Serial.println(F("# GDO0_D2=input_no_pullup; MISO_D50=input_no_pullup; GDO0_not_tested"));
  const bool registersOk = checkRadioRegisters();
  const bool idleCommandOk = idleRadio();
  uint8_t finalMarc = 0xFF;
  const bool finalIdleOk = readIdle(finalMarc);
  Serial.print(F("# radio_final_marcstate=")); printHex(finalMarc);
  Serial.print(F(" idle=")); Serial.println(idleCommandOk && finalIdleOk ? F("PASS") : F("UNCONFIRMED"));
  Serial.print(F("# radio_spi_check="));
  Serial.println(registersOk && idleCommandOk && finalIdleOk ? F("PASS") : F("FAIL"));
  digitalWrite(RADIO_CSN, HIGH);
  // Radio diagnostics are finished. No further SPI accesses in loop().

  Wire.begin();
  Wire.setWireTimeout(25000, true);
  sensorReady = sensor.begin(10, APDS9960_AGAIN_64X);
  if (!sensorReady) {
    Serial.println(F("# ERROR: APDS9960 not found. Check VIN, GND, SDA20, SCL21."));
    return;
  }
  sensor.enableGesture(false);
  sensor.enableProximity(false);
  sensor.enableColor(true);
  Serial.println(F("# PixMob optical bench test; fixed gain 64x"));
  Serial.print(F("# actual_integration_ms="));
  Serial.println(sensor.getADCIntegrationTime(), 2);
  Serial.println(F("milliseconds,state,red,green,blue,clear"));
  applyState();
  stateStarted = millis();
  lastSample = stateStarted;
}

void loop() {
  if (!sensorReady) { delay(10); return; }
  const uint32_t now = millis();
  if (now - stateStarted >= STATE_MS) {
    state = (state + 1) % 5;
    applyState();
    stateStarted = now;
  }
  if (now - stateStarted < SETTLE_MS || now - lastSample < SAMPLE_MS) return;
  if (!sensor.colorDataReady()) return;
  uint16_t red, green, blue, clear;
  sensor.getColorData(&red, &green, &blue, &clear);
  lastSample = now;
  Serial.print(now); Serial.print(',');
  Serial.print(STATE_NAMES[state]); Serial.print(',');
  Serial.print(red); Serial.print(',');
  Serial.print(green); Serial.print(',');
  Serial.print(blue); Serial.print(',');
  Serial.println(clear);
}
