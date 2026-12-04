# Automated radio-control investigation

For handheld color controls and custom RGB, use the [bench operator guide](bench/README.md). The [Ford Field research plan](FORD_FIELD_RESEARCH_TOOL_PLAN.md#results-and-remaining-work) tracks completed trials and remaining measurements.

Decision recorded: November 28, 2026.

## Decision and purpose

Proceed with a data collection instrument and a computer-controlled RF transmitter. The instrument will observe the PixMob receiver's digital output and the LEDs while software varies transmitted signals and compares the resulting measurements. The objective is reliable control of this Americas Tourmaline V0.5.0, followed by a tested implementation and documentation of its supported protocol behavior.

Flipper transmissions at the 915.000 MHz setting produced repeatable optical responses on two individually tested Ford Field wristbands. The external CC1101 remains outside the measurement path. Receiver digital output, actual emitted carrier and receiver sensitivity peak remain unmeasured. [FF01 measurements](output/ford-field/PROTOCOL_SPEC.md) · [FF02 replication](output/ford-field/units/FF02/PROTOCOL_SPEC.md)

## Current bench status — December 4, 2026

The following USB assignments were observed on this bench. Run `python -m bench discover` at the beginning of a new session, because Windows may reassign ports.

| Device | Observed port | Identification and verified behavior |
| --- | --- | --- |
| Arduino Mega 2560 | `COM4`, 115200 baud, 8N1 | USB VID `2341`, PID `0042`. Fresh optical CSV readings received at approximately 20 samples/second. |
| Flipper Zero | `COM5`, USB CLI opened at 115200 baud, 8N1 | USB VID `0483`, PID `5740`, interface `MI_00`. CLI identifies official firmware `1.3.4`, commit `ad2a8004`, build April 22, 2025, provisioned region `US`. `device_info` and `help` both returned successfully. |

- **Rediscover ports before opening either device in a new session or after unplugging, reconnecting, rebooting, or changing USB sockets. Windows may reassign COM numbers. Never assume COM4 is the Mega or COM5 is the Flipper.** Enumerate devices, match USB identity (including the Mega serial), then confirm the expected protocol response. If identity is ambiguous, stop before sending device-specific commands. Do not probe unrelated serial devices.
- The installed [optical sketch](firmware/PixMob_Light_Rig/PixMob_Light_Rig.ino) boots into observation mode with the fixture LEDs off. Opening the Mega with DTR can reset it. The closed-box qualification recorded 1,956 samples with a median interval of 50 ms and correctly classified all five held-out reference phases. [Upload record](runs/ford-field/rig-qualification/upload.txt) · [Calibration](runs/ford-field/rig-qualification/calibration.json)
- The earlier [15-second Arduino capture](logs/light-rig-serial-20261204T113000585Z.log) used the previous sketch and fixture LEDs. Its startup diagnostic reported `SO_ready_timeout` for the external CC1101. The owner left the module connected. The current instrument uses the Flipper's internal radio.
- The existing optical fixture uses APDS9960 SDA D20/SCL D21, VIN 5V and common ground, with resistor-limited test LEDs on D4–D7. Physical wiring has not been reinspected on December 4. Do not infer that the subsequently discussed level shifter was installed.
- The stock Flipper played finite RAW files while the Mega recorded light. At the 915.000 MHz setting, each individual band produced red on 10/10 confirmation cues and 0/10 silent controls. Matched empty-box trials stayed dark. The Flipper also holds ten handheld presets under `Sub-GHz → Saved → Ford_Field`. [FF01 results](output/ford-field/PROTOCOL_SPEC.md) · [FF02 results](output/ford-field/units/FF02/PROTOCOL_SPEC.md) · [SD readback receipt](runs/ford-field/palette-install/receipt.json)
- The foil-lid sensor records combined light. Independent RF metrology, a receiver-data probe and per-LED measurements remain open. Timing uses host and Mega markers. The project has no separate calibrated 915 MHz receiver. [RF equipment record](runs/ford-field/rf-metrology/20261204T124236Z/availability.json)

## Historical bench status — November 30, 2026

- Windows bench PC with a Mega 2560 on `COM4`. Arduino CLI 1.6.0, AVR 1.8.8, Adafruit APDS9960 1.3.1 and BusIO 1.17.4 were installed during setup.
- The optical sketch remains at `firmware/PixMob_Light_Rig/PixMob_Light_Rig.ino`, using 64x gain and 11.12 ms reported integration. Sensor wiring is VIN to 5V, SDA to D20, SCL to D21, common ground; resistor-limited LEDs use D4–D7. Both November 30 captures contain 468 valid post-header CSV rows and responses in all four illuminated states. These are optical bench LED measurements, not PixMob RF responses.
- User reports an E07-M1101D V2.0 module wired with 1k/2k signal dividers: GDO0 to D2, CSN to D53, SCK to D52, MOSI to D51; MISO directly to D50; VCC to 3.3V, common ground, GDO2 unconnected. Physical pin orientation, rail voltage and actual resistor connections remain unverified. Original supplied 433 MHz antenna remains attached.
- Two independently reviewed diagnostic sketches compiled and uploaded with verification: `firmware/PixMob_Radio_Check` (125 kHz hardware SPI) and `firmware/PixMob_Radio_Check_Slow` (nominal 10 kHz software SPI). Both restrict radio strobes to SRES/SIDLE, keep D2/D50 inputs without pullups, and gate reversible PKTLEN scratch writes on valid identity/IDLE checks. Neither attempted RF transmission, reception, frequency configuration or calibration.
- **Radio SPI check failed.** The [hardware SPI capture](logs/light-rig-serial-20261130T211839690Z.log) returned PARTNUM `0x80`, VERSION `0x03`, MARCSTATE `0xFC`, then final MARCSTATE `0x03`; these do not establish a valid identity or IDLE state. The [slow SPI capture](logs/light-rig-serial-20261130T212135801Z.log) timed out waiting for ready. No scratch writes were reached in either run. A reported ready-low handshake is not proof that reset executed.
- The slow diagnostic was installed at the end of the November 30 session. It performed one startup diagnostic and continued the optical cycle. Its [optical analysis](logs/light-rig-serial-20261130T212135801Z.analysis.json) is retained separately. GDO0's signal path and RF performance remain untested.
- Historical next action (superseded December 4; do not pursue unless requested): with USB unplugged, inspect a clear photo of both sides of the radio header and the divider/Mega connections; verify pin orientation, common ground, supply and D50–D53 paths before further tests. No further automatic SPI retries are planned until that physical check supplies new evidence.

## Background from the discussion

1. The initial goal was an accurate labeled schematic. Photo review established four six-terminal RGB-style packages, LED1 through LED4, including two mounted on folded flex tabs. Resistor codes and the crystal marking were recorded; hidden wiring remains unresolved.
2. Direct inspection supplied U1's logo and `W8XU` marking and confirmed that U2 is unmarked. Neither observation identifies an exact controller or programming method.
3. We separated schematic completeness from radio-control readiness. The existing firmware can potentially accept commands without replacing or identifying U2. Frequency selects the receiving channel; the encoded message selects color and effects.
4. Published European Tourmaline experiments provide candidate packet encoding, checksums, timing, wake behavior and color commands. They are a starting point for this Americas unit, not measurements of it.
5. Factory-pad access and reflashing were considered. SDA/SCL labels do not establish the protocol, programming voltage, controller identity, writable memory or a supported flashing procedure. Reflashing is not the selected first route.
6. The owner proposed observing both emitted light and the receiver waveform while software changes the radio transmission. This was adopted as the next step: a repeatable transmit, capture, analyze and refine loop.

## System boundary

```text
Host experiment software
  |-- settings + finite waveform --> programmable OOK transmitter
  |                                      |
  |                                      RF
  |                                      v
  |                              PixMob antenna / U3 / U2 / LEDs
  |                                      |            |
  |-- arm capture -----------------------|------------|
  |                                      v            v
  |                                digital capture   optical capture
  |                                      |            |
  |<--------------- trial ID + timestamps + raw recordings
  |
  `-- comparison, repeat tests, next bounded experiment, protocol report
```

The host chooses settings and analyzes results. Local firmware or suitable instruments generate precise pulse timing and capture signals; chat or USB-message timing must not generate individual radio bits. A transmitter command being accepted by its software is not proof of the actual emitted waveform.

## Instrument requirements

| Capability | Requirement and reason |
| --- | --- |
| Programmable transmitter | Host-selectable frequency, output level and finite raw OOK pulse sequence; explicit transmit completion and stop control. Hardware and antenna must cover the intended test band. A frequency-only carrier generator is insufficient for protocol trials. |
| Receiver-output capture | Timestamped digital edges or raw samples from the verified receiver-data node. Use an input compatible with the measured logic level and avoid loading the node. No probe pin is assigned until board ground and the signal are established. |
| Optical capture | Record color channels and brightness over time. Resolve each LED package separately if testing independent behavior. Fix sensor geometry, shield ambient light and record a dark baseline; do not clip/saturate the sensor. |
| PWM versus visible effect | A color sensor or camera may measure effect envelopes but need not resolve LED PWM. If PWM frequency/duty cycle is a target, provide sufficiently fast photodiode/analog capture or verified electrical driver measurements. Record the actual bandwidth and sampling rate. |
| Synchronization | Record a common trigger in the acquisition stream and a hardware transmit marker when available. Retain pre-trigger data, full transmission and post-transmission response. Measure channel offsets instead of assuming USB clocks agree. |
| Power state | Record supply voltage; current capture is desirable for sleep/wake diagnosis. A repeatable power-cycle mechanism is desirable. It must not back-power the board through measurement leads. |
| Host interface | Documented USB serial, network API or command-line interface for configuration, arming, starting, stopping and exporting raw data. All instruments must be usable without manual button presses for each trial. |
| Recovery | Finite trial duration, bounded settings, stop on capture failure, and a known safe idle state. Communication loss must not leave a continuous transmission running. |

Acquisition settings will be selected for the actual sensors and hypotheses. For perspective, the published approximately 510 us radio bit interval gives about 510 samples per bit at 1 MS/s; that arithmetic is not a claim that 1 MS/s also resolves all LED PWM behavior.

## Original instrument experiment sequence

### 1. Establish the measurement baseline

Confirm board power and probe ground, record dark/no-transmission data, establish sensor saturation limits, verify synchronization and observe startup and idle behavior. Receiver-data activity alone is not evidence of a command: demodulated noise can look like random bits.

### 2. Find reproducible RF reception

With receiver-data capture available, compare recovered edges to a finite OOK template under a fixed wake state, power and geometry. Record match quality, missed transitions and timing errors. FF01 produced red in 2/2 cues at the requested 915.327 MHz setting. Locating the sensitivity peak still requires verified carrier frequency and calibrated signal levels. [Frequency results](output/ford-field/PROTOCOL_SPEC.md#tested-lighting-recipes)

### 3. Demonstrate one accepted command

Use a documented color or off command with correct encoding/checksum, starting after a repeatable power-up. Observe whether the waveform arrived before diagnosing packet rejection. Then test wake sequences separately. Distinguish RECEIVED_PATTERN from VISIBLE_COMMAND_RESPONSE in the logs; neither label substitutes for the other.

### 4. Map behavior

Starting from a working baseline, vary one parameter at a time: RGB intensity, effect mode, fade/hold settings, repetition or group. Recompute the checksum when changing payload fields. Repeat trials and interleave the known-working baseline and no-transmission controls. Test order should avoid confounding elapsed time, battery voltage or retained state with the parameter under investigation.

### 5. Validate and publish locally

Publish the encoder, decoder, known-response vectors and measured timing with an evidence-linked protocol description. Preserve independent tests of fresh predictions. FF02 served as the second unit for red, blue and the mixed-color trials. Its own report records which FF01 results were repeated. [Second-band report](output/ford-field/units/FF02/PROTOCOL_SPEC.md)

Configuration or nonvolatile-write commands belong in a separate test phase with explicit state tracking. Power cycling may not undo them. This plan does not authorize blind firmware erasure or arbitrary programming-voltage experiments.

## Trial data contract

Each trial gets a unique ID linking the request, acknowledged transmitter settings, synchronization markers, raw captures and analysis. Use machine-readable JSON metadata plus the acquisition system's lossless waveform files; do not retain only screenshots or a yes/no result.

Required metadata:

- Unit ID, PCB revision, physical setup, instrument identifiers, firmware/software revisions and experiment hypothesis.
- Requested and reported frequency, power setting, modulation, exact payload bytes, encoded bits/pulse sequence, checksum method, repetition count, inter-frame gaps and wake procedure.
- Power-up/reset time, supply measurements, previously applied configuration, starting LED state and whether sleep state is known or inferred.
- Capture sample rates, thresholds, optical calibration, trigger IDs, timestamp units and clock relationships.
- Raw-file paths, capture completeness/overflow flags, received-pattern match score, response latency, per-package color/brightness traces and notes.
- Result classification and confidence: capture failed, no matching RF pattern, RF pattern recovered, visible response, or ambiguous. A silent configuration change cannot be inferred from no light response.

## What success means

The original dual-channel goal calls for timestamped receiver-data and optical traces. The delivered optical bench established repeatable command acceptance and color control on FF01 and FF02. A synchronized receiver-data trace remains an open instrumentation goal. FF01 held red for five minutes without a refresh. Both bands accepted groups 0 and 1. All four FF02 LEDs visibly changed together with ordinary red, blue and OFF commands. The physical LED wiring remains open. [Measured results](FORD_FIELD_RESEARCH_TOOL_PLAN.md#results-and-remaining-work)

## Sources and scope

- [Tourmaline receiver and Arduino/RFM95 investigation](https://github.com/danielweidman/pixmob-ir-reverse-engineering/issues/59): European receiver-output experiments and a working command example.
- [Tourmaline Flipper investigation](https://github.com/weeknds/pixmob-wave2-flipper-zero/issues/2): European color/wake tests, packet decoding and an explicit untested-Americas limitation.
- [Waveband field definitions](https://github.com/sueppchen/PixMob_waveband/wiki/mode): related protocol documentation; confirm applicable behavior experimentally.
- [Earlier PixMob custom-firmware project](https://jg.sn.sg/ndp-pixmob-1/): evidence that a different PixMob generation was reflashed, not a programmer specification for this board.
- [Schematic evidence register](SCHEMATIC_PREPARATION.md): current component markings and unresolved electrical connections.

The [Ford Field implementation plan](FORD_FIELD_RESEARCH_TOOL_PLAN.md#results-and-remaining-work) records the subsequent build, Detroit decoding, completed wristband trials and outstanding measurements.
