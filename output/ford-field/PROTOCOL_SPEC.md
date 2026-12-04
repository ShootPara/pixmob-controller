# Ford Field wristband protocol · FF01

**Specimen-confirmed visible-light subset specification.** The 18 archived Detroit show recordings establish a decodable OOK lighting frame and a receiver tuning setting of 915.000 MHz. Bench evidence is listed below. Exact carrier frequency, wristband sensitivity peak and timing tolerance remain unmeasured. [Corpus measurements](../../runs/ford-field/corpus/summary.json)

## Specimen and instruments

The owner identifies the wristbands as Ford Field souvenirs and reports fresh AAA batteries. The photographed Tourmaline V0.5.0 is model W-4-RGB-009A-AA-1-1, lot VN-2505-4824, with crystal marking 26.1522. The assignment of that label to an individual tested band requires a physical check. [Teardown and label](../../README.md)

The primary red recipe met the two-block criterion at 915.000 MHz. Its matching empty-box playback and silent trials remained dark. This establishes a working setting for the individually identified wristband.

The following predeclared color predictions tested the lighting subset at the primary working setting. Each recipe had a separate empty-box control with the same waveform and requested frequency.

| Secondary prediction | Powered cue hits / valid | Powered sham hits / valid | Powered / empty records |
| --- | ---: | ---: | --- |
| blue-quick → blue | 2 / 2 | 0 / 1 | [Powered](../../runs/ford-field/20261204T122646Z-6cf65d8e/plan.json) / [empty](../../runs/ford-field/20261204T122021Z-4df77608/plan.json) |
| detroit-blue → blue | 2 / 2 | 0 / 1 | [Powered](../../runs/ford-field/20261204T122757Z-a3002f64/plan.json) / [empty](../../runs/ford-field/20261204T122133Z-dc0fd404/plan.json) |

Separate sessions with multiple powered wristbands established the group response. The individual results below use the FF01 session records. [FF-GROUP cohort report](units/FF-GROUP/PROTOCOL_SPEC.md)

The Mega/APDS9960 fixture calibration passed with 1,956 samples, a median interval of 50 ms and 5/5 correct held-out phase medians. Dark threshold was 5 clear counts. The four fixture LEDs supplied these calibration colors. [Calibration](../../runs/ford-field/rig-qualification/calibration.json)

The latest recorded Flipper qualification passed device identity, menu and SD checks. [Device check](../../runs/ford-field/flipper-qualification/doctor-1796386145571967000.json)

The owner confirmed there is no separate RF instrument available. The Windows inventory recorded the Flipper transmitter and the Mega optical fixture. The working frequencies below are requested transmitter settings. The emitted carrier and wristband sensitivity curve remain unmeasured. [RF equipment availability record](../../runs/ford-field/rf-metrology/20261204T124236Z/availability.json)

## Frequency evidence

| Quantity | Result |
| --- | --- |
| Detroit capture receiver tuning | 915,000,000 Hz in all 18 headers |
| Candidate bench settings | 915,000,000 Hz and 915,327,000 Hz |
| Settings with scored local cue trials | 915,000,000 Hz, 915,100,000 Hz, 915,200,000 Hz, 915,327,000 Hz |
| Specimen-confirmed working settings | 915,000,000 Hz |
| Independently measured emitter frequency and receiver peak | Unknown |

## Frame representation

Across 15,520 CRC-valid Detroit occurrences, the decoder recovered 306 distinct bodies. The median cell duration was 511.8444 µs across 9,241 frames with compatible terminal edges. Quiet gaps sit outside the 90-cell frame. [Per-file counts and timing](../../runs/ford-field/corpus/summary.json) · [Per-frame pulse offsets and symbols](../../runs/ford-field/corpus/frames.jsonl)

```text
Cell      0..............15 16..17  18..25  26..33  34..41  42..49  50..57  58..65  66..73  74..81  82..89
Field     1010101010101010    01    CRC lo   mode    green    red     blue   atk/rnd rel/hold  group   CRC hi
```

Each eight-cell codeword represents six bits. Carrier-on is 1. Read time-ordered codeword bytes MSB first. Initialize the 12-bit CRC register to 0xC69. For each bit of the seven encoded body symbols in transmission order, XOR the input bit with the low register bit, shift the register right, then XOR 0x8F3 when the feedback bit is one. Encode the lower and upper six CRC bits separately. The machine profile contains the 64-entry symbol table.

The Detroit BlueFades example at source pulse 164 starts at 136,868 µs. Its fields are `00 15 09 2f 25 22 00`. Its nine on-air symbol bytes are `31 84 29 6a b5 99 a9 84 66`, including CRC 0x12A. For an ideal 510 µs cell the complete signed runs in microseconds are shown below. The linked excerpt preserves the original measured timings. [Recorded excerpt](vectors/detroit-blue-915000000.sub)

```text
510 -510 510 -510 510 -510 510 -510 510 -510 510 -510 510 -510 510 -1020 510 -1020 1020 -1530 1020 -2040 510 -2040 510 -510 510 -1020 510 -510 1020 -510 510 -510 510 -510 510 -510 1020 -510 510 -510 1020 -1020 1020 -1020 1020 -510 510 -510 510 -1020 1020 -2040 510 -1530 1020 -1020 1020 -510
```

Mode, color and envelope labels follow related published lighting implementations. Direct color uses green, red, blue order. Attack/random and release/hold each combine two three-bit values. Every Detroit group field is zero. Nonzero-group selection, timing tolerance, wake after long idle, maximum unattended hold time and individual LED control remain open. [Field interpretation and limits](../../research/agents/RF_PROTOCOL.md)

| Time-ordered field | Distinct values in Detroit | Lowest / highest observed (hex) |
| --- | ---: | --- |
| mode | 2 | 00 / 10 |
| green | 63 | 00 / 3F |
| red | 61 | 00 / 3F |
| blue | 64 | 00 / 3F |
| attack_random | 13 | 00 / 37 |
| release_hold | 9 | 07 / 33 |
| group | 1 | 00 / 00 |

## Local lighting trials

| Session / experiment | Cue | Requested Hz | Cue hits / valid | Sham hits / valid | Invalid / incomplete / unstarted |
| --- | --- | ---: | ---: | ---: | ---: |
| [20261204T115559Z-2d7f022b](../../runs/ford-field/20261204T115559Z-2d7f022b/plan.json) / FF01 first-light | red-quick | 915,000,000 | 0 / 0 | 0 / 0 | 0 / 0 / 3 |
| [20261204T115559Z-2d7f022b](../../runs/ford-field/20261204T115559Z-2d7f022b/plan.json) / FF01 first-light | red-quick | 915,327,000 | 0 / 0 | 0 / 0 | 0 / 0 / 3 |
| [20261204T122228Z-73b62d22](../../runs/ford-field/20261204T122228Z-73b62d22/plan.json) / FF01 confirm | red-quick | 915,000,000 | 5 / 5 | 0 / 5 | 0 / 0 / 0 |
| [20261204T122453Z-6e48d865](../../runs/ford-field/20261204T122453Z-6e48d865/plan.json) / FF01 confirm | red-quick | 915,000,000 | 5 / 5 | 0 / 5 | 0 / 0 / 0 |
| [20261204T122646Z-6cf65d8e](../../runs/ford-field/20261204T122646Z-6cf65d8e/plan.json) / FF01 direct-blue | blue-quick | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T122722Z-5ae6ff47](../../runs/ford-field/20261204T122722Z-5ae6ff47/plan.json) / FF01 detroit-white | detroit-white | 915,000,000 | 1 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T122757Z-a3002f64](../../runs/ford-field/20261204T122757Z-a3002f64/plan.json) / FF01 detroit-blue | detroit-blue | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T122833Z-efa79ecb](../../runs/ford-field/20261204T122833Z-efa79ecb/plan.json) / FF01 first-light | red-quick | 915,327,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T122909Z-26a57542](../../runs/ford-field/20261204T122909Z-26a57542/plan.json) / FF01 frequency | red-quick | 915,200,000 | 0 / 0 | 0 / 1 | 0 / 0 / 2 |
| [20261204T122909Z-26a57542](../../runs/ford-field/20261204T122909Z-26a57542/plan.json) / FF01 frequency | red-quick | 914,800,000 | 0 / 0 | 0 / 0 | 1 / 0 / 2 |
| [20261204T122909Z-26a57542](../../runs/ford-field/20261204T122909Z-26a57542/plan.json) / FF01 frequency | red-quick | 914,900,000 | 0 / 0 | 0 / 0 | 0 / 0 / 3 |
| [20261204T122909Z-26a57542](../../runs/ford-field/20261204T122909Z-26a57542/plan.json) / FF01 frequency | red-quick | 915,000,000 | 0 / 0 | 0 / 0 | 0 / 0 / 3 |
| [20261204T122909Z-26a57542](../../runs/ford-field/20261204T122909Z-26a57542/plan.json) / FF01 frequency | red-quick | 915,100,000 | 0 / 0 | 0 / 0 | 0 / 0 / 3 |
| [20261204T123005Z-273f4aa1](../../runs/ford-field/20261204T123005Z-273f4aa1/plan.json) / FF01 frequency | red-quick | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T123005Z-273f4aa1](../../runs/ford-field/20261204T123005Z-273f4aa1/plan.json) / FF01 frequency | red-quick | 915,200,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T123005Z-273f4aa1](../../runs/ford-field/20261204T123005Z-273f4aa1/plan.json) / FF01 frequency | red-quick | 915,100,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T123148Z-0ce98523](../../runs/ford-field/20261204T123148Z-0ce98523/plan.json) / FF01 effects | red-quick | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T123148Z-0ce98523](../../runs/ford-field/20261204T123148Z-0ce98523/plan.json) / FF01 effects | red-hold-long | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T123148Z-0ce98523](../../runs/ford-field/20261204T123148Z-0ce98523/plan.json) / FF01 effects | red-hold-short | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T123148Z-0ce98523](../../runs/ford-field/20261204T123148Z-0ce98523/plan.json) / FF01 effects | dim-red | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T123405Z-969b7836](../../runs/ford-field/20261204T123405Z-969b7836/plan.json) / FF01 direct-green | green-quick | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T131636Z-9e2b0f19](../../runs/ford-field/20261204T131636Z-9e2b0f19/plan.json) / FF01 timing | red-fade-in | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T131636Z-9e2b0f19](../../runs/ford-field/20261204T131636Z-9e2b0f19/plan.json) / FF01 timing | red-fade-out | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T131636Z-9e2b0f19](../../runs/ford-field/20261204T131636Z-9e2b0f19/plan.json) / FF01 timing | red-hold-short | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T131636Z-9e2b0f19](../../runs/ford-field/20261204T131636Z-9e2b0f19/plan.json) / FF01 timing | red-hold-long | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T132346Z-21eeb83a](../../runs/ford-field/20261204T132346Z-21eeb83a/plan.json) / FF01 steady-minute | red-quick | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T132701Z-6536fb6e](../../runs/ford-field/20261204T132701Z-6536fb6e/plan.json) / FF01 fade-map | red-release-6 | 915,000,000 | 2 / 2 | 0 / 0 | 0 / 0 / 0 |
| [20261204T132701Z-6536fb6e](../../runs/ford-field/20261204T132701Z-6536fb6e/plan.json) / FF01 fade-map | red-attack-2 | 915,000,000 | 2 / 2 | 0 / 0 | 0 / 0 / 0 |
| [20261204T132701Z-6536fb6e](../../runs/ford-field/20261204T132701Z-6536fb6e/plan.json) / FF01 fade-map | red-hold-long | 915,000,000 | 2 / 2 | 0 / 2 | 0 / 0 / 0 |
| [20261204T132701Z-6536fb6e](../../runs/ford-field/20261204T132701Z-6536fb6e/plan.json) / FF01 fade-map | red-release-1 | 915,000,000 | 2 / 2 | 0 / 0 | 0 / 0 / 0 |
| [20261204T132701Z-6536fb6e](../../runs/ford-field/20261204T132701Z-6536fb6e/plan.json) / FF01 fade-map | red-attack-4 | 915,000,000 | 2 / 2 | 0 / 0 | 0 / 0 / 0 |
| [20261204T132701Z-6536fb6e](../../runs/ford-field/20261204T132701Z-6536fb6e/plan.json) / FF01 fade-map | red-attack-1 | 915,000,000 | 2 / 2 | 0 / 0 | 0 / 0 / 0 |
| [20261204T132701Z-6536fb6e](../../runs/ford-field/20261204T132701Z-6536fb6e/plan.json) / FF01 fade-map | red-attack-6 | 915,000,000 | 2 / 2 | 0 / 0 | 0 / 0 / 0 |
| [20261204T132701Z-6536fb6e](../../runs/ford-field/20261204T132701Z-6536fb6e/plan.json) / FF01 fade-map | red-release-4 | 915,000,000 | 2 / 2 | 0 / 0 | 0 / 0 / 0 |
| [20261204T132701Z-8d268529](../../runs/ford-field/20261204T132701Z-8d268529/plan.json) / FF01 frame-count | red-hold-short-1f | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T132701Z-8d268529](../../runs/ford-field/20261204T132701Z-8d268529/plan.json) / FF01 frame-count | red-hold-short-5f | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T132701Z-8d268529](../../runs/ford-field/20261204T132701Z-8d268529/plan.json) / FF01 frame-count | red-hold-short | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T132701Z-8d268529](../../runs/ford-field/20261204T132701Z-8d268529/plan.json) / FF01 frame-count | red-hold-long-5f | 915,000,000 | 2 / 2 | 0 / 0 | 0 / 0 / 0 |
| [20261204T132701Z-8d268529](../../runs/ford-field/20261204T132701Z-8d268529/plan.json) / FF01 frame-count | red-hold-long | 915,000,000 | 2 / 2 | 0 / 0 | 0 / 0 / 0 |
| [20261204T132701Z-8d268529](../../runs/ford-field/20261204T132701Z-8d268529/plan.json) / FF01 frame-count | red-hold-long-1f | 915,000,000 | 2 / 2 | 0 / 0 | 0 / 0 / 0 |
| [20261204T132701Z-bbf6abd6](../../runs/ford-field/20261204T132701Z-bbf6abd6/plan.json) / FF01 brightness-map | red-level-48 | 915,000,000 | 2 / 2 | 0 / 0 | 0 / 0 / 0 |
| [20261204T132701Z-bbf6abd6](../../runs/ford-field/20261204T132701Z-bbf6abd6/plan.json) / FF01 brightness-map | red-quick | 915,000,000 | 2 / 2 | 0 / 0 | 0 / 0 / 0 |
| [20261204T132701Z-bbf6abd6](../../runs/ford-field/20261204T132701Z-bbf6abd6/plan.json) / FF01 brightness-map | red-level-56 | 915,000,000 | 2 / 2 | 0 / 0 | 0 / 0 / 0 |
| [20261204T132701Z-bbf6abd6](../../runs/ford-field/20261204T132701Z-bbf6abd6/plan.json) / FF01 brightness-map | red-level-8 | 915,000,000 | 2 / 2 | 0 / 2 | 0 / 0 / 0 |
| [20261204T132701Z-bbf6abd6](../../runs/ford-field/20261204T132701Z-bbf6abd6/plan.json) / FF01 brightness-map | dim-red | 915,000,000 | 2 / 2 | 0 / 0 | 0 / 0 / 0 |
| [20261204T132701Z-bbf6abd6](../../runs/ford-field/20261204T132701Z-bbf6abd6/plan.json) / FF01 brightness-map | red-level-32 | 915,000,000 | 2 / 2 | 0 / 0 | 0 / 0 / 0 |
| [20261204T132701Z-bbf6abd6](../../runs/ford-field/20261204T132701Z-bbf6abd6/plan.json) / FF01 brightness-map | red-level-40 | 915,000,000 | 2 / 2 | 0 / 0 | 0 / 0 / 0 |
| [20261204T132701Z-bbf6abd6](../../runs/ford-field/20261204T132701Z-bbf6abd6/plan.json) / FF01 brightness-map | red-level-16 | 915,000,000 | 2 / 2 | 0 / 0 | 0 / 0 / 0 |
| [20261204T133935Z-c3bb0068](../../runs/ford-field/20261204T133935Z-c3bb0068/plan.json) / FF01 color-switch | alternate-400ms | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T133935Z-c3bb0068](../../runs/ford-field/20261204T133935Z-c3bb0068/plan.json) / FF01 color-switch | alternate-200ms | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T133935Z-c3bb0068](../../runs/ford-field/20261204T133935Z-c3bb0068/plan.json) / FF01 color-switch | alternate-100ms | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T133935Z-c3bb0068](../../runs/ford-field/20261204T133935Z-c3bb0068/plan.json) / FF01 color-switch | alternate-75ms | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T133935Z-c3bb0068](../../runs/ford-field/20261204T133935Z-c3bb0068/plan.json) / FF01 color-switch | alternate-50ms | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T134554Z-4fa47269](../../runs/ford-field/20261204T134554Z-4fa47269/plan.json) / FF01 rgb-chase | rgb-chase-200ms | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T121424Z-daefbf75](../../runs/ford-field/20261204T121424Z-daefbf75/plan.json) / EMPTY first-light | red-quick | 915,000,000 | 0 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T121945Z-6451ac1a](../../runs/ford-field/20261204T121945Z-6451ac1a/plan.json) / EMPTY first-light | red-quick | 915,327,000 | 0 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T122021Z-4df77608](../../runs/ford-field/20261204T122021Z-4df77608/plan.json) / EMPTY direct-blue | blue-quick | 915,000,000 | 0 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T122057Z-8871fbba](../../runs/ford-field/20261204T122057Z-8871fbba/plan.json) / EMPTY detroit-white | detroit-white | 915,000,000 | 0 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T122133Z-dc0fd404](../../runs/ford-field/20261204T122133Z-dc0fd404/plan.json) / EMPTY detroit-blue | detroit-blue | 915,000,000 | 0 / 2 | 0 / 1 | 0 / 0 / 0 |

### Isolated wristband optical traces

![Red cue, matched silent trial and Detroit blue cue measured on FF01](optical-response.png)

These traces show the first valid trial of each indicated type in frozen order. The time origin is the host's dispatch or matched sham marker. [Plot source](../../bench/plot_response.py)


### Tested lighting recipes

The first column opens the exact Flipper file. Field bytes are listed in mode, green, red, blue, attack/random, release/hold, group order. Scores count observed target colors. The evidence column opens one trial record. The profile includes every contributing trial ID.

| Lighting file | Seven fields (hex) | Requested Hz | Playback duration (s) | Optical score | Sessions with cue hits / scored | Passing 5 + 5 blocks | Evidence ID |
| --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| [alternate-100ms](color-switch/alternate-100ms-915000000.sub) | `11 00 3F 00 00 07 00` / `11 00 00 3F 00 07 00` | 915,000,000 | 0.749900 | 2/2 cues, 0/1 shams | 1/1 | 0 | [6ebc2350e9ee](../../runs/ford-field/20261204T133935Z-c3bb0068/6ebc2350e9ee/result.json) |
| [alternate-200ms](color-switch/alternate-200ms-915000000.sub) | `11 00 3F 00 00 07 00` / `11 00 00 3F 00 07 00` | 915,000,000 | 1.449900 | 2/2 cues, 0/1 shams | 1/1 | 0 | [f81501299f6e](../../runs/ford-field/20261204T133935Z-c3bb0068/f81501299f6e/result.json) |
| [alternate-400ms](color-switch/alternate-400ms-915000000.sub) | `11 00 3F 00 00 07 00` / `11 00 00 3F 00 07 00` | 915,000,000 | 2.849900 | 2/2 cues, 0/1 shams | 1/1 | 0 | [3d9669c9f757](../../runs/ford-field/20261204T133935Z-c3bb0068/3d9669c9f757/result.json) |
| [alternate-50ms](color-switch/alternate-50ms-915000000.sub) | `11 00 3F 00 00 07 00` / `11 00 00 3F 00 07 00` | 915,000,000 | 0.399900 | 2/2 cues, 0/1 shams | 1/1 | 0 | [bceb36671a6b](../../runs/ford-field/20261204T133935Z-c3bb0068/bceb36671a6b/result.json) |
| [alternate-75ms](color-switch/alternate-75ms-915000000.sub) | `11 00 3F 00 00 07 00` / `11 00 00 3F 00 07 00` | 915,000,000 | 0.574900 | 2/2 cues, 0/1 shams | 1/1 | 0 | [cece0d733a5d](../../runs/ford-field/20261204T133935Z-c3bb0068/cece0d733a5d/result.json) |
| [blue-quick](direct-colors/blue-quick-915000000.sub) | `11 00 00 3F 00 07 00` | 915,000,000 | 1.257150 | 2/2 cues, 0/1 shams | 1/1 | 0 | [cc5cfa2873fc](../../runs/ford-field/20261204T122646Z-6cf65d8e/cc5cfa2873fc/result.json) |
| [detroit-blue](vectors/detroit-blue-915000000.sub) | `00 15 09 2F 25 22 00` | 915,000,000 | 1.001746 | 2/2 cues, 0/1 shams | 1/1 | 0 | [c9b58769fe6a](../../runs/ford-field/20261204T122757Z-a3002f64/c9b58769fe6a/result.json) |
| [detroit-white](vectors/detroit-white-915000000.sub) | `00 2F 2F 2F 09 19 00` | 915,000,000 | 1.001674 | 1/2 cues, 0/1 shams | 1/1 | 0 | [82586baa1b67](../../runs/ford-field/20261204T122722Z-5ae6ff47/82586baa1b67/result.json) |
| [dim-red](effects/dim-red-915000000.sub) | `11 00 18 00 00 07 00` | 915,000,000 | 1.257150 | 4/4 cues, 0/1 shams | 2/2 | 0 | [2b7dcdbe6a0d](../../runs/ford-field/20261204T123148Z-0ce98523/2b7dcdbe6a0d/result.json) |
| [green-quick](direct-colors/green-quick-915000000.sub) | `11 3F 00 00 00 07 00` | 915,000,000 | 1.257150 | 2/2 cues, 0/1 shams | 1/1 | 0 | [189c90a87050](../../runs/ford-field/20261204T123405Z-969b7836/189c90a87050/result.json) |
| [off-from-lit](direct-colors/off-quick-915000000.sub) | `11 00 00 00 00 07 00` | 915,000,000 | 1.257150 | 2/2 OFF reached dark, 0/2 silent shams reached dark | 1 | — | [trial-2](../../runs/ford-field/off-validation/20261204T123441Z-1ab0deef/trial-2/result.json) |
| [off-reset](direct-colors/off-quick-915000000.sub) | `11 00 00 00 00 07 00` | 915,000,000 | 1.257150 | 43 lit→dark in 142 preparation playbacks, no lit-start sham | — | — | [65541aef8527](../../runs/ford-field/20261204T122228Z-73b62d22/65541aef8527/off-playback.json) |
| [red-attack-1](sweep/red-attack-1-915000000.sub) | `00 00 2F 00 08 15 00` | 915,000,000 | 1.001674 | 2/2 cues, 0/0 shams | 1/1 | 0 | [20a4f7b6b813](../../runs/ford-field/20261204T132701Z-6536fb6e/20a4f7b6b813/result.json) |
| [red-attack-2](sweep/red-attack-2-915000000.sub) | `00 00 2F 00 10 15 00` | 915,000,000 | 1.001674 | 2/2 cues, 0/0 shams | 1/1 | 0 | [e2ba2de70360](../../runs/ford-field/20261204T132701Z-6536fb6e/e2ba2de70360/result.json) |
| [red-attack-4](sweep/red-attack-4-915000000.sub) | `00 00 2F 00 20 15 00` | 915,000,000 | 1.001674 | 2/2 cues, 0/0 shams | 1/1 | 0 | [65c5526ebb62](../../runs/ford-field/20261204T132701Z-6536fb6e/65c5526ebb62/result.json) |
| [red-attack-6](sweep/red-attack-6-915000000.sub) | `00 00 2F 00 30 15 00` | 915,000,000 | 1.001674 | 2/2 cues, 0/0 shams | 1/1 | 0 | [720770e7200c](../../runs/ford-field/20261204T132701Z-6536fb6e/720770e7200c/result.json) |
| [red-fade-in](timing/red-fade-in-915000000.sub) | `00 00 2F 00 20 14 00` | 915,000,000 | 1.001674 | 2/2 cues, 0/1 shams | 1/1 | 0 | [88b42749e242](../../runs/ford-field/20261204T131636Z-9e2b0f19/88b42749e242/result.json) |
| [red-fade-out](timing/red-fade-out-915000000.sub) | `00 00 2F 00 00 24 00` | 915,000,000 | 1.001674 | 2/2 cues, 0/1 shams | 1/1 | 0 | [7c7593263f7e](../../runs/ford-field/20261204T131636Z-9e2b0f19/7c7593263f7e/result.json) |
| [red-hold-long-1f](sweep/red-hold-long-1f-915000000.sub) | `00 00 2F 00 00 15 00` | 915,000,000 | 0.050086 | 2/2 cues, 0/0 shams | 1/1 | 0 | [47d575752dfd](../../runs/ford-field/20261204T132701Z-8d268529/47d575752dfd/result.json) |
| [red-hold-long-5f](sweep/red-hold-long-5f-915000000.sub) | `00 00 2F 00 00 15 00` | 915,000,000 | 0.250398 | 2/2 cues, 0/0 shams | 1/1 | 0 | [373f8cccfdd0](../../runs/ford-field/20261204T132701Z-8d268529/373f8cccfdd0/result.json) |
| [red-hold-long](effects/red-hold-long-915000000.sub) | `00 00 2F 00 00 15 00` | 915,000,000 | 1.001674 | 8/8 cues, 0/4 shams | 4/4 | 0 | [63a69ec99ef5](../../runs/ford-field/20261204T123148Z-0ce98523/63a69ec99ef5/result.json) |
| [red-hold-short-1f](sweep/red-hold-short-1f-915000000.sub) | `00 00 2F 00 00 14 00` | 915,000,000 | 0.050086 | 2/2 cues, 0/1 shams | 1/1 | 0 | [13bc90c9f3cc](../../runs/ford-field/20261204T132701Z-8d268529/13bc90c9f3cc/result.json) |
| [red-hold-short-5f](sweep/red-hold-short-5f-915000000.sub) | `00 00 2F 00 00 14 00` | 915,000,000 | 0.250398 | 2/2 cues, 0/1 shams | 1/1 | 0 | [36aa11f30ac4](../../runs/ford-field/20261204T132701Z-8d268529/36aa11f30ac4/result.json) |
| [red-hold-short](effects/red-hold-short-915000000.sub) | `00 00 2F 00 00 14 00` | 915,000,000 | 1.001674 | 6/6 cues, 0/3 shams | 3/3 | 0 | [7ed0de2e7b61](../../runs/ford-field/20261204T123148Z-0ce98523/7ed0de2e7b61/result.json) |
| [red-level-16](sweep/red-level-16-915000000.sub) | `11 00 10 00 00 07 00` | 915,000,000 | 1.257150 | 2/2 cues, 0/0 shams | 1/1 | 0 | [e1ad9e33519a](../../runs/ford-field/20261204T132701Z-bbf6abd6/e1ad9e33519a/result.json) |
| [red-level-32](sweep/red-level-32-915000000.sub) | `11 00 20 00 00 07 00` | 915,000,000 | 1.257150 | 2/2 cues, 0/0 shams | 1/1 | 0 | [669e06a37150](../../runs/ford-field/20261204T132701Z-bbf6abd6/669e06a37150/result.json) |
| [red-level-40](sweep/red-level-40-915000000.sub) | `11 00 28 00 00 07 00` | 915,000,000 | 1.257150 | 2/2 cues, 0/0 shams | 1/1 | 0 | [38f36516befa](../../runs/ford-field/20261204T132701Z-bbf6abd6/38f36516befa/result.json) |
| [red-level-48](sweep/red-level-48-915000000.sub) | `11 00 30 00 00 07 00` | 915,000,000 | 1.257150 | 2/2 cues, 0/0 shams | 1/1 | 0 | [561d2c916a5f](../../runs/ford-field/20261204T132701Z-bbf6abd6/561d2c916a5f/result.json) |
| [red-level-56](sweep/red-level-56-915000000.sub) | `11 00 38 00 00 07 00` | 915,000,000 | 1.257150 | 2/2 cues, 0/0 shams | 1/1 | 0 | [5eaf6876e508](../../runs/ford-field/20261204T132701Z-bbf6abd6/5eaf6876e508/result.json) |
| [red-level-8](sweep/red-level-8-915000000.sub) | `11 00 08 00 00 07 00` | 915,000,000 | 1.257150 | 2/2 cues, 0/2 shams | 1/1 | 0 | [ece35c72de78](../../runs/ford-field/20261204T132701Z-bbf6abd6/ece35c72de78/result.json) |
| [red-quick](vectors/red-quick-915000000.sub) | `11 00 3F 00 00 07 00` | 915,000,000 | 1.257150 | 18/18 cues, 0/13 shams | 6/6 | 2 | [dbd7eca49b5b](../../runs/ford-field/20261204T122228Z-73b62d22/dbd7eca49b5b/result.json) |
| [red-quick](direct-colors/red-quick-915100000.sub) | `11 00 3F 00 00 07 00` | 915,100,000 | 1.257150 | 2/2 cues, 0/1 shams | 1/1 | 0 | [19b587f74517](../../runs/ford-field/20261204T123005Z-273f4aa1/19b587f74517/result.json) |
| [red-quick](direct-colors/red-quick-915200000.sub) | `11 00 3F 00 00 07 00` | 915,200,000 | 1.257150 | 2/2 cues, 0/2 shams | 1/1 | 0 | [54d7401d58fd](../../runs/ford-field/20261204T123005Z-273f4aa1/54d7401d58fd/result.json) |
| [red-quick](vectors/red-quick-915327000.sub) | `11 00 3F 00 00 07 00` | 915,327,000 | 1.257150 | 2/2 cues, 0/1 shams | 1/1 | 0 | [2db1d6cbef73](../../runs/ford-field/20261204T122833Z-efa79ecb/2db1d6cbef73/result.json) |
| [red-release-1](sweep/red-release-1-915000000.sub) | `00 00 2F 00 00 0D 00` | 915,000,000 | 1.001674 | 2/2 cues, 0/0 shams | 1/1 | 0 | [3c4d4b571166](../../runs/ford-field/20261204T132701Z-6536fb6e/3c4d4b571166/result.json) |
| [red-release-4](sweep/red-release-4-915000000.sub) | `00 00 2F 00 00 25 00` | 915,000,000 | 1.001674 | 2/2 cues, 0/0 shams | 1/1 | 0 | [d207c18b11df](../../runs/ford-field/20261204T132701Z-6536fb6e/d207c18b11df/result.json) |
| [red-release-6](sweep/red-release-6-915000000.sub) | `00 00 2F 00 00 35 00` | 915,000,000 | 1.001674 | 2/2 cues, 0/0 shams | 1/1 | 0 | [79a0ae92a76d](../../runs/ford-field/20261204T132701Z-6536fb6e/79a0ae92a76d/result.json) |
| [rgb-chase-200ms](rgb-chase/rgb-chase-200ms-915000000.sub) | `11 00 3F 00 00 07 00` / `11 3F 00 00 00 07 00` / `11 00 00 3F 00 07 00` | 915,000,000 | 1.649900 | 2/2 cues, 0/1 shams | 1/1 | 0 | [a891cc7a0a6e](../../runs/ford-field/20261204T134554Z-4fa47269/a891cc7a0a6e/result.json) |

Frequency labels in this table are requested Flipper settings. Short-cue outcomes depend on the initial light and wake state. A null response at one setting cannot establish a passband edge.

The short red recipe contains 20 group-zero direct-color frames in 1.25715 s. Its decoded body is `11 00 3F 00 00 07 00` (mode, green, red, blue, attack/random, release/hold, group). It has no wake prefix. The scored red responses show that the short recipe can coincide with red light under the recorded starting conditions. The idle-band wake interval remains unknown. [Quick red fixture](vectors/red-quick-915000000.sub)

| Red trial starting condition | Requested Hz | Cue hits / valid | Sham hits / valid |
| --- | ---: | ---: | ---: |
| OFF before each trial | 915,000,000 | 18 / 18 | 0 / 13 |
| OFF before each trial | 915,100,000 | 2 / 2 | 0 / 1 |
| OFF before each trial | 915,200,000 | 2 / 2 | 0 / 2 |
| OFF before each trial | 915,327,000 | 2 / 2 | 0 / 1 |

### OFF reset measurements

Across 142 logged OFF playbacks, 43 were preceded by sustained light and followed by sustained darkness, 70 already began dark, and 29 had other or incomplete windows. These counts compare the 300 ms before dispatch with the 450 ms after CLI completion using the locked session dark threshold. The reset was a preparation step. The dedicated OFF test uses matched lit-start shams to check for spontaneous fading.

The OFF frame precedes both the lighting cue and the silent sham in these blocks. Red responses after OFF characterize that prepared state. Testing red from long idle requires a separate cohort with a recorded idle duration.

For trial `65541aef8527`, median clear changed from 338 (6 samples) to 3 (9 samples), with threshold 5. The machine profile lists every OFF observation. [Reset playback evidence](../../runs/ford-field/20261204T122228Z-73b62d22/65541aef8527/off-playback.json)

### OFF from steady red

At 915.000 MHz the isolated wristband reached steady darkness in 2/2 randomized OFF trials. It stayed steady red in 2/2 matched silent trials. Each trial began with a measured steady red pre-window. The final cleanup OFF also returned the sensor to its dark range. [Completed OFF trial records](../../runs/ford-field/off-validation/20261204T123441Z-1ab0deef/summary.json) · [Raw evidence hashes](../../runs/ford-field/off-validation/20261204T123441Z-1ab0deef/hashes.json)


### Frequency response in the shoebox

| Requested Flipper setting (MHz) | Red hits / valid cue trials | Red hits / valid shams |
| ---: | ---: | ---: |
| 915.000 | 2 / 2 | 0 / 1 |
| 915.100 | 2 / 2 | 0 / 1 |
| 915.200 | 2 / 2 | 0 / 1 |

The lowest tested setting with a red response and clean shams was 915.000 MHz. The highest was 915.200 MHz. The measurements apply to the listed settings and fixture geometry. The emitted carrier, sensitivity peak and continuous passband edges remain unmeasured. [Frozen frequency trial plan](../../runs/ford-field/20261204T123005Z-273f4aa1/plan.json)


### Lower-frequency test coverage

- The stock Flipper refused transmission at 914.800 MHz under its regional settings. Trial `6c1bd54395e5` produced no RF-response measurement. [Session error journal](../../runs/ford-field/20261204T122909Z-26a57542/events.jsonl)
- The aborted session also listed 914.900 MHz. That setting has no completed cue trial. [Session journal](../../runs/ford-field/20261204T122909Z-26a57542/events.jsonl)

Both cases leave the wristband's response at those settings unknown.

### Brightness and effect duration

- red-quick produced dark-subtracted red plateau counts of 314, 316 during the 0.5–1.5 s window after CLI completion.
- dim-red produced dark-subtracted red plateau counts of 35, 35 during the 0.5–1.5 s window after CLI completion.
- The dim-to-full median plateau ratio was 0.111 in this sensor geometry.
- The red-hold-short optical envelope lasted 1.151–1.251 s, 1.151–1.251 s across the trials with resolved onset and return to dark.
- The red-hold-long optical envelope lasted 1.050–1.150 s, 1.000–1.100 s across the trials with resolved onset and return to dark.
- Changing the release/hold field from 0x14 to 0x15 produced a shorter measured envelope in both trials. The predicted increase in duration failed this comparison.

Sustained red occurred in 0 effect shams. Envelope brackets include all repeated frames, rise and decay. Optical counts measure this fixture's light response. A firmware timer value and radiometric brightness would require independent measurements. [Per-trial optical measurements](../../runs/ford-field/20261204T123148Z-0ce98523/effect-measurements.json)


### Red optical phase measurements

Each entry bounds the time between threshold crossings on one active trial. Thresholds are 10% and 90% of that trial’s baseline-corrected red peak. A zero lower bound means the samples do not establish a positive minimum duration. The middle column measures time near peak. Multiple peaks can make one dwell duration ambiguous.

[effects session 20261204T123148Z-0ce98523](../../runs/ford-field/20261204T123148Z-0ce98523/phase-measurements.json) · [Session calibration (dark threshold 5 counts)](../../runs/ford-field/20261204T123148Z-0ce98523/calibration.json)

| Recipe | 10–90% rise (ms) | Near peak (ms) | 90–10% decay (ms) | Dark shams |
| --- | --- | --- | --- | --- |
| dim-red | 0–50, 0–50 | right censored, right censored | right censored, right censored | 1/1 |
| red-hold-long | 0–50, 0–50 | 950–1050, 950–1050 | 0–100, 0–100 | 1/1 |
| red-hold-short | 0–100, 0–100 | ambiguous, ambiguous | 50–150, 50–150 | 1/1 |
| red-quick | 0–50, 0–50 | right censored, right censored | right censored, right censored | 1/1 |

[timing session 20261204T131636Z-9e2b0f19](../../runs/ford-field/20261204T131636Z-9e2b0f19/phase-measurements.json) · [Session calibration (dark threshold 9 counts)](../../runs/ford-field/20261204T131636Z-9e2b0f19/calibration.json)

| Recipe | 10–90% rise (ms) | Near peak (ms) | 90–10% decay (ms) | Dark shams |
| --- | --- | --- | --- | --- |
| red-fade-in | 250–350, 300–400 | 501–601, 501–601 | 0–100, 0–100 | 1/1 |
| red-fade-out | 0–50, 0–50 | 450–550, 451–551 | 300–400, 300–400 | 1/1 |
| red-hold-long | 0–50, 0–50 | 950–1051, 951–1051 | 50–151, 50–150 | 1/1 |
| red-hold-short | 0–50, 0–50 | ambiguous, ambiguous | 50–150, 0–101 | 1/1 |

Across both repeats, red-fade-in had a longer rise and red-fade-out had a longer decay than the red-hold-short reference.

The timing comparison uses the two active repeats and one silent trial for each recipe. The EMPTY rows in the local lighting trials table identify the waveforms used in the separate fixture checks.

![Active and silent trials for the four red timing settings](timing-20261204T131636Z-9e2b0f19.png)


### One minute without refresh

[Replayed measurements and trial records](../../runs/ford-field/20261204T132346Z-21eeb83a/persistence.json)

- Red cue `ad18a4d0b3b2` showed red in 1199/1199 samples and darkness in 0/1199 over 60 seconds.
- Red cue `368da2531db5` showed red in 1198/1198 samples and darkness in 0/1198 over 60 seconds.
- Silent control `76fce4ed2c95` showed red in 0/1199 samples and darkness in 1199/1199 over 60 seconds.

### Red fade settings

[Replayed measurements and trial records](../../runs/ford-field/20261204T132701Z-6536fb6e/sweep-measurements.json)

| Attack | Release | Red responses / valid | Typical rise | Typical decay |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 2 | 2/2 | ≤100 ms | ≤100 ms |
| 1 | 2 | 2/2 | ≤100 ms | ≤100 ms |
| 2 | 2 | 2/2 | about 100 ms | about 100 ms |
| 4 | 2 | 2/2 | about 350 ms | about 100 ms |
| 6 | 2 | 2/2 | about 1600 ms | ≤100 ms |
| 0 | 1 | 2/2 | ≤50 ms | ≤100 ms |
| 0 | 4 | 2/2 | ≤50 ms | about 300 ms |
| 0 | 6 | 2/2 | ≤50 ms | about 1600 ms |

2/2 silent trials stayed dark. Settings with the same playback duration shared silent controls. Values describe this sensor and fixture geometry.

![Red fade settings](fade-map-20261204T132701Z-6536fb6e.png)


### Frame repetition and pulse shape

[Replayed measurements and trial records](../../runs/ford-field/20261204T132701Z-8d268529/sweep-measurements.json)

| Hold | Frames | Red responses / valid | Whole optical pulse per repeat (s) | Repeats with a dip and recovery |
| ---: | ---: | ---: | --- | ---: |
| 4 | 1 | 2/2 | 0.55–0.65, 0.55–0.65 | 0 |
| 4 | 5 | 2/2 | 0.50–0.60, 0.50–0.60 | 0 |
| 4 | 20 | 2/2 | 1.15–1.25, 1.15–1.25 | 2 |
| 5 | 1 | 2/2 | 1.00–1.10, 1.00–1.10 | 0 |
| 5 | 5 | 2/2 | 1.00–1.10, 1.05–1.15 | 0 |
| 5 | 20 | 2/2 | 1.05–1.15, 1.00–1.10 | 0 |

3/3 silent trials stayed dark. Settings with the same playback duration shared silent controls. Values describe this sensor and fixture geometry.

![Frame repetition and pulse shape](frame-count-20261204T132701Z-8d268529.png)


### Red brightness settings

[Replayed measurements and trial records](../../runs/ford-field/20261204T132701Z-bbf6abd6/sweep-measurements.json)

| Red code (0–63) | Red responses / valid | Plateau relative to full red |
| ---: | ---: | ---: |
| 8 | 2/2 | 2.5% |
| 16 | 2/2 | 6.0% |
| 24 | 2/2 | 11.0% |
| 32 | 2/2 | 20.6% |
| 40 | 2/2 | 34.2% |
| 48 | 2/2 | 52.0% |
| 56 | 2/2 | 75.1% |
| 63 | 2/2 | 100.0% |

2/2 silent trials stayed dark. Settings with the same playback duration shared silent controls. Values describe this sensor and fixture geometry.

Linear interpolation between neighboring measured levels gives these practical red settings. The RGB input column uses the controller’s 0–255 scale.

| Target sensor brightness | Red field (0–63) | Red input for `--rgb R 0 0` |
| ---: | ---: | ---: |
| 10% | 22 | 88 |
| 25% | 35 | 140 |
| 50% | 47 | 188 |
| 75% | 56 | 224 |

![Red brightness settings](brightness-map-20261204T132701Z-bbf6abd6.png)


### Red and blue switching speed

[Replayed measurements and trial records](../../runs/ford-field/20261204T133935Z-c3bb0068/switch-measurements.json)

Each playback schedules eight alternating red and blue frames. A complete trial resolves seven changes in order and ends blue. The third column adds the requirement of at least two consecutive sensor readings per color step.

| Nominal time per color | Complete sequences / valid | With two samples per step | Dark shams |
| ---: | ---: | ---: | ---: |
| 400 ms | 2/2 | 2/2 | 1/1 |
| 200 ms | 2/2 | 2/2 | 1/1 |
| 100 ms | 2/2 | 1/2 | 1/1 |
| 75 ms | 2/2 | 0/2 | 1/1 |
| 50 ms | 2/2 | 0/2 | 1/1 |

The optical sensor samples about every 50 ms. The nominal interval comes from decoded frame starts in each file. A full red–blue cycle spans two intervals.

![Red and blue switching speed](color-switch-20261204T133935Z-c3bb0068.png)


### Red, green and blue chase

[Replayed measurements and trial records](../../runs/ford-field/20261204T134554Z-4fa47269/switch-measurements.json)

Each playback schedules three red–green–blue cycles. A complete trial resolves all nine colors in order and ends blue. The third column adds the requirement of at least two consecutive sensor readings per color step.

| Nominal time per color | Complete sequences / valid | With two samples per step | Dark shams |
| ---: | ---: | ---: | ---: |
| 200 ms | 2/2 | 2/2 | 1/1 |

The optical sensor samples about every 50 ms. The nominal interval comes from decoded frame starts in each file. A full RGB cycle spans three intervals.

![Red, green and blue chase](rgb-chase-20261204T134554Z-4fa47269.png)


### RGB chase on the Flipper

The installation recorded byte-for-byte SD readback of the 200 ms RGB chase at `Ford_Field/rgb-chase.sub`. [Installation receipt](../../runs/ford-field/palette-install/chase-20261204T135219Z.json) · [Verified fixture](rgb-chase/rgb-chase-200ms-915000000.sub)


### Red after a host-timed idle interval

Quick red playback for FF01 started 423.4 s after the recorded OFF command completed. Red was still visible 300 s after red playback completed. The subsequent blue cue replaced retained red. The fixture was dark after final OFF. [Trial record](../../runs/ford-field/idle-hold/20261204T135332Z-04cf2168/result.json) · [Optical trace](../../runs/ford-field/idle-hold/20261204T135332Z-04cf2168/optical.csv)

The idle interval is host time between recorded commands. RF silence and the wristband’s internal sleep state were unmeasured.


### Direct-color group screen

Each trial started from verified red. The blue cue varied the five-bit group field at a requested 915.000 MHz.

FF01 switched to blue on 1/31 nonzero group values. Blue appeared for 1. It stayed red at 30/31. All four group-zero controls switched to blue, and the silent trial stayed red. The follow-up trials were 1 → blue, 18 → red, 0 → blue. Final OFF returned the fixture to darkness. [Group screen summary](../../runs/ford-field/direct-groups/20261204T135846Z-a72e1c57/summary.json) · [Individual trials](../../runs/ford-field/direct-groups/20261204T135846Z-a72e1c57/trials.json)

These results apply to this specimen’s response to the direct blue cue. Its stored group and addressing rules remain unmeasured.


A hit requires the predicted aggregate color to pass the calibrated detector. A dark-band sham follows the same observation window. Null outcomes alone do not identify a failure in the power, radio, decoder or optical path.

## Reproduction

From the project root, run `python -m bench corpus --set detroit`, then `python -m bench report --unit FF01`. The profile links to sessions and the content-addressed evidence index records raw hashes. The source archive and derived fixtures can be verified offline. [Machine profile](profile.json) · [Evidence index](evidence-index.json) · [Fixture provenance](vectors/manifest.json)

**Next experiment.** The individual group comparisons are complete. See the measured results in the local protocol reports. [Bench procedure](../../FORD_FIELD_RESEARCH_TOOL_PLAN.md)
