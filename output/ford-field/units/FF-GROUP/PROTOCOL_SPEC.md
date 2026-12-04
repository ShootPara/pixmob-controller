# Ford Field wristband protocol · FF-GROUP

**Group-confirmed visible-light subset specification.** The 18 archived Detroit show recordings establish a decodable OOK lighting frame and a receiver tuning setting of 915.000 MHz. Bench evidence is listed below. Exact carrier frequency, wristband sensitivity peak and timing tolerance remain unmeasured. [Corpus measurements](../../../../runs/ford-field/corpus/summary.json)

## Specimen and instruments

The owner identifies the wristbands as Ford Field souvenirs and reports fresh AAA batteries. The photographed Tourmaline V0.5.0 is model W-4-RGB-009A-AA-1-1, lot VN-2505-4824, with crystal marking 26.1522. The assignment of that label to an individual tested band requires a physical check. [Teardown and label](../../../../README.md)

The owner recorded multiple powered wristbands inside the closed reflective shoebox. The exact count is unspecified. The APDS9960 integrates light from all bands. These trials measure the combined light. Individual brightness, color and response rate require an isolated-band trial. [Owner-reported setup](../../../../runs/ford-field/20261204T121724Z-a3c2f735/setup.json)

The primary red recipe met the two-block criterion at 915.000 MHz. Its matching empty-box playback and silent trials remained dark. This establishes a working setting for at least one wristband in the group.

The following predeclared color predictions tested the lighting subset at the primary working setting. Each recipe had a separate empty-box control with the same waveform and requested frequency.

| Secondary prediction | Powered cue hits / valid | Powered sham hits / valid | Powered / empty records |
| --- | ---: | ---: | --- |
| blue-quick → blue | 2 / 2 | 0 / 1 | [Powered](../../../../runs/ford-field/20261204T121534Z-f9d9ba0d/plan.json) / [empty](../../../../runs/ford-field/20261204T122021Z-4df77608/plan.json) |
| detroit-white → white | 2 / 2 | 0 / 1 | [Powered](../../../../runs/ford-field/20261204T121611Z-9acef3bd/plan.json) / [empty](../../../../runs/ford-field/20261204T122057Z-8871fbba/plan.json) |
| detroit-blue → blue | 2 / 2 | 0 / 1 | [Powered](../../../../runs/ford-field/20261204T121646Z-82d956dd/plan.json) / [empty](../../../../runs/ford-field/20261204T122133Z-dc0fd404/plan.json) |

The Mega/APDS9960 fixture calibration passed with 1,956 samples, a median interval of 50 ms and 5/5 correct held-out phase medians. Dark threshold was 5 clear counts. The four fixture LEDs supplied these calibration colors. [Calibration](../../../../runs/ford-field/rig-qualification/calibration.json)

The latest recorded Flipper qualification passed device identity, menu and SD checks. [Device check](../../../../runs/ford-field/flipper-qualification/doctor-1796386145571967000.json)

The owner confirmed there is no separate RF instrument available. The Windows inventory recorded the Flipper transmitter and the Mega optical fixture. The working frequencies below are requested transmitter settings. The emitted carrier and wristband sensitivity curve remain unmeasured. [RF equipment availability record](../../../../runs/ford-field/rf-metrology/20261204T124236Z/availability.json)

## Frequency evidence

| Quantity | Result |
| --- | --- |
| Detroit capture receiver tuning | 915,000,000 Hz in all 18 headers |
| Candidate bench settings | 915,000,000 Hz and 915,327,000 Hz |
| Settings with scored local cue trials | 915,000,000 Hz, 915,327,000 Hz |
| Group-confirmed working settings | 915,000,000 Hz |
| Independently measured emitter frequency and receiver peak | Unknown |

## Frame representation

Across 15,520 CRC-valid Detroit occurrences, the decoder recovered 306 distinct bodies. The median cell duration was 511.8444 µs across 9,241 frames with compatible terminal edges. Quiet gaps sit outside the 90-cell frame. [Per-file counts and timing](../../../../runs/ford-field/corpus/summary.json) · [Per-frame pulse offsets and symbols](../../../../runs/ford-field/corpus/frames.jsonl)

```text
Cell      0..............15 16..17  18..25  26..33  34..41  42..49  50..57  58..65  66..73  74..81  82..89
Field     1010101010101010    01    CRC lo   mode    green    red     blue   atk/rnd rel/hold  group   CRC hi
```

Each eight-cell codeword represents six bits. Carrier-on is 1. Read time-ordered codeword bytes MSB first. Initialize the 12-bit CRC register to 0xC69. For each bit of the seven encoded body symbols in transmission order, XOR the input bit with the low register bit, shift the register right, then XOR 0x8F3 when the feedback bit is one. Encode the lower and upper six CRC bits separately. The machine profile contains the 64-entry symbol table.

The Detroit BlueFades example at source pulse 164 starts at 136,868 µs. Its fields are `00 15 09 2f 25 22 00`. Its nine on-air symbol bytes are `31 84 29 6a b5 99 a9 84 66`, including CRC 0x12A. For an ideal 510 µs cell the complete signed runs in microseconds are shown below. The linked excerpt preserves the original measured timings. [Recorded excerpt](../../vectors/detroit-blue-915000000.sub)

```text
510 -510 510 -510 510 -510 510 -510 510 -510 510 -510 510 -510 510 -1020 510 -1020 1020 -1530 1020 -2040 510 -2040 510 -510 510 -1020 510 -510 1020 -510 510 -510 510 -510 510 -510 1020 -510 510 -510 1020 -1020 1020 -1020 1020 -510 510 -510 510 -1020 1020 -2040 510 -1530 1020 -1020 1020 -510
```

Mode, color and envelope labels follow related published lighting implementations. Direct color uses green, red, blue order. Attack/random and release/hold each combine two three-bit values. Every Detroit group field is zero. Nonzero-group selection, timing tolerance, wake after long idle, maximum unattended hold time and individual LED control remain open. [Field interpretation and limits](../../../../research/agents/RF_PROTOCOL.md)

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
| [20261204T120029Z-58dfe01b](../../../../runs/ford-field/20261204T120029Z-58dfe01b/plan.json) / FF-GROUP first-light | red-quick | 915,327,000 | 0 / 1 | 0 / 0 | 2 / 0 / 0 |
| [20261204T120029Z-58dfe01b](../../../../runs/ford-field/20261204T120029Z-58dfe01b/plan.json) / FF-GROUP first-light | red-quick | 915,000,000 | 1 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T121059Z-8dd47463](../../../../runs/ford-field/20261204T121059Z-8dd47463/plan.json) / FF-GROUP confirm | red-quick | 915,000,000 | 0 / 0 | 0 / 0 | 0 / 0 / 10 |
| [20261204T121146Z-59cbf431](../../../../runs/ford-field/20261204T121146Z-59cbf431/plan.json) / FF-GROUP confirm | red-quick | 915,000,000 | 5 / 5 | 0 / 5 | 0 / 0 / 0 |
| [20261204T121341Z-ceeb08f0](../../../../runs/ford-field/20261204T121341Z-ceeb08f0/plan.json) / FF-GROUP confirm | red-quick | 915,000,000 | 5 / 5 | 0 / 5 | 0 / 0 / 0 |
| [20261204T121534Z-f9d9ba0d](../../../../runs/ford-field/20261204T121534Z-f9d9ba0d/plan.json) / FF-GROUP direct-blue | blue-quick | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T121611Z-9acef3bd](../../../../runs/ford-field/20261204T121611Z-9acef3bd/plan.json) / FF-GROUP detroit-white | detroit-white | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T121646Z-82d956dd](../../../../runs/ford-field/20261204T121646Z-82d956dd/plan.json) / FF-GROUP detroit-blue | detroit-blue | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T121724Z-a3c2f735](../../../../runs/ford-field/20261204T121724Z-a3c2f735/plan.json) / FF-GROUP first-light | red-quick | 915,327,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T121424Z-daefbf75](../../../../runs/ford-field/20261204T121424Z-daefbf75/plan.json) / EMPTY first-light | red-quick | 915,000,000 | 0 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T121945Z-6451ac1a](../../../../runs/ford-field/20261204T121945Z-6451ac1a/plan.json) / EMPTY first-light | red-quick | 915,327,000 | 0 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T122021Z-4df77608](../../../../runs/ford-field/20261204T122021Z-4df77608/plan.json) / EMPTY direct-blue | blue-quick | 915,000,000 | 0 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T122057Z-8871fbba](../../../../runs/ford-field/20261204T122057Z-8871fbba/plan.json) / EMPTY detroit-white | detroit-white | 915,000,000 | 0 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T122133Z-dc0fd404](../../../../runs/ford-field/20261204T122133Z-dc0fd404/plan.json) / EMPTY detroit-blue | detroit-blue | 915,000,000 | 0 / 2 | 0 / 1 | 0 / 0 / 0 |

### Tested lighting recipes

The first column opens the exact Flipper file. Field bytes are listed in mode, green, red, blue, attack/random, release/hold, group order. Scores count observed target colors. The evidence column opens one trial record. The profile includes every contributing trial ID.

| Lighting file | Seven fields (hex) | Requested Hz | Playback duration (s) | Optical score | Sessions with cue hits / scored | Passing 5 + 5 blocks | Evidence ID |
| --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| [blue-quick](../../direct-colors/blue-quick-915000000.sub) | `11 00 00 3F 00 07 00` | 915,000,000 | 1.257150 | 2/2 cues, 0/1 shams | 1/1 | 0 | [a2658b4abcf8](../../../../runs/ford-field/20261204T121534Z-f9d9ba0d/a2658b4abcf8/result.json) |
| [detroit-blue](../../vectors/detroit-blue-915000000.sub) | `00 15 09 2F 25 22 00` | 915,000,000 | 1.001746 | 2/2 cues, 0/1 shams | 1/1 | 0 | [17c4eb0d848e](../../../../runs/ford-field/20261204T121646Z-82d956dd/17c4eb0d848e/result.json) |
| [detroit-white](../../vectors/detroit-white-915000000.sub) | `00 2F 2F 2F 09 19 00` | 915,000,000 | 1.001674 | 2/2 cues, 0/1 shams | 1/1 | 0 | [e99085fa4dbf](../../../../runs/ford-field/20261204T121611Z-9acef3bd/e99085fa4dbf/result.json) |
| [off-reset](../../direct-colors/off-quick-915000000.sub) | `11 00 00 00 00 07 00` | 915,000,000 | 1.257150 | 10 lit→dark in 32 preparation playbacks, no lit-start sham | — | — | [b1903395ad95](../../../../runs/ford-field/20261204T121146Z-59cbf431/b1903395ad95/off-playback.json) |
| [red-quick](../../vectors/red-quick-915000000.sub) | `11 00 3F 00 00 07 00` | 915,000,000 | 1.257150 | 11/12 cues, 0/11 shams | 3/3 | 2 | [60c1d10f9714](../../../../runs/ford-field/20261204T120029Z-58dfe01b/60c1d10f9714/result.json) |
| [red-quick](../../vectors/red-quick-915327000.sub) | `11 00 3F 00 00 07 00` | 915,327,000 | 1.257150 | 2/3 cues, 0/1 shams | 1/2 | 0 | [625c8c07fcc5](../../../../runs/ford-field/20261204T121724Z-a3c2f735/625c8c07fcc5/result.json) |

Frequency labels in this table are requested Flipper settings. Short-cue outcomes depend on the initial light and wake state. A null response at one setting cannot establish a passband edge.

The short red recipe contains 20 group-zero direct-color frames in 1.25715 s. Its decoded body is `11 00 3F 00 00 07 00` (mode, green, red, blue, attack/random, release/hold, group). It has no wake prefix. The scored red responses show that the short recipe can coincide with red light under the recorded starting conditions. The idle-band wake interval remains unknown. [Quick red fixture](../../vectors/red-quick-915000000.sub)

| Red trial starting condition | Requested Hz | Cue hits / valid | Sham hits / valid |
| --- | ---: | ---: | ---: |
| OFF before each trial | 915,000,000 | 10 / 10 | 0 / 10 |
| as found | 915,000,000 | 1 / 2 | 0 / 1 |
| OFF before each trial | 915,327,000 | 2 / 2 | 0 / 1 |
| as found | 915,327,000 | 0 / 1 | 0 / 0 |

### OFF reset measurements

Across 32 logged OFF playbacks, 10 were preceded by sustained light and followed by sustained darkness, 13 already began dark, and 9 had other or incomplete windows. These counts compare the 300 ms before dispatch with the 450 ms after CLI completion using the locked session dark threshold. The reset was a preparation step. The dedicated OFF test uses matched lit-start shams to check for spontaneous fading.

The OFF frame precedes both the lighting cue and the silent sham in these blocks. Red responses after OFF characterize that prepared state. Testing red from long idle requires a separate cohort with a recorded idle duration.

For trial `b1903395ad95`, median clear changed from 790 (6 samples) to 3 (9 samples), with threshold 5. The machine profile lists every OFF observation. [Reset playback evidence](../../../../runs/ford-field/20261204T121146Z-59cbf431/b1903395ad95/off-playback.json)

### Two-band group screen

With FF01 and FF02 together, red appeared on groups [0, 1] and blue on groups [0, 1]. The operator's scoring convention assigns red to FF01 and blue to FF02. [Paired results](../../../../runs/ford-field/paired-groups/20261204T141138Z/summary.json)

A hit requires the predicted aggregate color to pass the calibrated detector. A dark-band sham follows the same observation window. Null outcomes alone do not identify a failure in the power, radio, decoder or optical path.

## Reproduction

From the project root, run `python -m bench corpus --set detroit`, then `python -m bench report --unit FF-GROUP`. The profile links to sessions and the content-addressed evidence index records raw hashes. The source archive and derived fixtures can be verified offline. [Machine profile](profile.json) · [Evidence index](evidence-index.json) · [Fixture provenance](../../vectors/manifest.json)

**Next experiment.** The group-level qualification is complete. For individual response and follow-up experiments, see [FF01](../../PROTOCOL_SPEC.md) and [FF02](../FF02/PROTOCOL_SPEC.md). [Bench procedure](../../../../FORD_FIELD_RESEARCH_TOOL_PLAN.md)
