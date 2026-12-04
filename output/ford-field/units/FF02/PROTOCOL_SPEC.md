# Ford Field wristband protocol · FF02

**Specimen-confirmed visible-light subset specification.** The 18 archived Detroit show recordings establish a decodable OOK lighting frame and a receiver tuning setting of 915.000 MHz. Bench evidence is listed below. Exact carrier frequency, wristband sensitivity peak and timing tolerance remain unmeasured. [Corpus measurements](../../../../runs/ford-field/corpus/summary.json)

## Specimen and instruments

The owner identifies the wristbands as Ford Field souvenirs and reports fresh AAA batteries. The photographed Tourmaline V0.5.0 is model W-4-RGB-009A-AA-1-1, lot VN-2505-4824, with crystal marking 26.1522. The assignment of that label to an individual tested band requires a physical check. [Teardown and label](../../../../README.md)

Independent second-band replication of first-light red and selected blue lighting cues. Separate optical trials measured yellow and purple against the band's RGB primaries. The recorded frequencies, colors and effects below are specific to FF02's own powered trials.

The setup record identifies FF02 as the single powered wristband, with the lid closed and geometry ID `owner-shoebox-01`. [FF02 setup](../../../../runs/ford-field/20261204T124046Z-aa83761c/setup.json)

The empty controls are separate sessions with the wristbands removed or unpowered. The comparison uses the same fixture geometry, requested frequency and lighting-file hash as the corresponding FF02 trial. The local trial table labels these sessions EMPTY.

The primary red recipe met the two-block criterion at 915.000 MHz. Its matching empty-box playback and silent trials remained dark. This establishes a working setting for the individually identified wristband.

The following predeclared color predictions tested the lighting subset at the primary working setting. Each recipe had a separate empty-box control with the same waveform and requested frequency.

| Secondary prediction | Powered cue hits / valid | Powered sham hits / valid | Powered / empty records |
| --- | ---: | ---: | --- |
| blue-quick → blue | 2 / 2 | 0 / 1 | [Powered](../../../../runs/ford-field/20261204T124557Z-2360d4cb/plan.json) / [empty](../../../../runs/ford-field/20261204T122021Z-4df77608/plan.json) |

The Mega/APDS9960 fixture calibration passed with 1,956 samples, a median interval of 50 ms and 5/5 correct held-out phase medians. Dark threshold was 5 clear counts. The four fixture LEDs supplied these calibration colors. [Calibration](../../../../runs/ford-field/rig-qualification/calibration.json)

The latest recorded Flipper qualification passed device identity, menu and SD checks. [Device check](../../../../runs/ford-field/flipper-qualification/doctor-1796386145571967000.json)

The owner confirmed there is no separate RF instrument available. The Windows inventory recorded the Flipper transmitter and the Mega optical fixture. The working frequencies below are requested transmitter settings. The emitted carrier and wristband sensitivity curve remain unmeasured. [RF equipment availability record](../../../../runs/ford-field/rf-metrology/20261204T124236Z/availability.json)

## Frequency evidence

| Quantity | Result |
| --- | --- |
| Detroit capture receiver tuning | 915,000,000 Hz in all 18 headers |
| Candidate bench settings | 915,000,000 Hz and 915,327,000 Hz |
| Settings with scored local cue trials | 915,000,000 Hz |
| Specimen-confirmed working settings | 915,000,000 Hz |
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
| [20261204T124046Z-aa83761c](../../../../runs/ford-field/20261204T124046Z-aa83761c/plan.json) / FF02 confirm | red-quick | 915,000,000 | 5 / 5 | 0 / 5 | 0 / 0 / 0 |
| [20261204T124404Z-85eaf677](../../../../runs/ford-field/20261204T124404Z-85eaf677/plan.json) / FF02 confirm | red-quick | 915,000,000 | 5 / 5 | 0 / 5 | 0 / 0 / 0 |
| [20261204T124557Z-2360d4cb](../../../../runs/ford-field/20261204T124557Z-2360d4cb/plan.json) / FF02 direct-blue | blue-quick | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T124634Z-c3696e92](../../../../runs/ford-field/20261204T124634Z-c3696e92/plan.json) / FF02 detroit-blue | detroit-blue | 915,000,000 | 1 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T124722Z-c04183b9](../../../../runs/ford-field/20261204T124722Z-c04183b9/plan.json) / FF02 confirm | detroit-blue | 915,000,000 | 5 / 5 | 0 / 5 | 0 / 0 / 0 |
| [20261204T130752Z-c9b2bf97](../../../../runs/ford-field/20261204T130752Z-c9b2bf97/plan.json) / FF02 effects | red-hold-long | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T130752Z-c9b2bf97](../../../../runs/ford-field/20261204T130752Z-c9b2bf97/plan.json) / FF02 effects | dim-red | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T130752Z-c9b2bf97](../../../../runs/ford-field/20261204T130752Z-c9b2bf97/plan.json) / FF02 effects | red-hold-short | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T130752Z-c9b2bf97](../../../../runs/ford-field/20261204T130752Z-c9b2bf97/plan.json) / FF02 effects | red-quick | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T131025Z-011a73ed](../../../../runs/ford-field/20261204T131025Z-011a73ed/plan.json) / FF02 timing | red-hold-long | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T131025Z-011a73ed](../../../../runs/ford-field/20261204T131025Z-011a73ed/plan.json) / FF02 timing | red-fade-out | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T131025Z-011a73ed](../../../../runs/ford-field/20261204T131025Z-011a73ed/plan.json) / FF02 timing | red-hold-short | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T131025Z-011a73ed](../../../../runs/ford-field/20261204T131025Z-011a73ed/plan.json) / FF02 timing | red-fade-in | 915,000,000 | 2 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T121424Z-daefbf75](../../../../runs/ford-field/20261204T121424Z-daefbf75/plan.json) / EMPTY first-light | red-quick | 915,000,000 | 0 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T122021Z-4df77608](../../../../runs/ford-field/20261204T122021Z-4df77608/plan.json) / EMPTY direct-blue | blue-quick | 915,000,000 | 0 / 2 | 0 / 1 | 0 / 0 / 0 |
| [20261204T122133Z-dc0fd404](../../../../runs/ford-field/20261204T122133Z-dc0fd404/plan.json) / EMPTY detroit-blue | detroit-blue | 915,000,000 | 0 / 2 | 0 / 1 | 0 / 0 / 0 |

### Tested lighting recipes

The first column opens the exact Flipper file. Field bytes are listed in mode, green, red, blue, attack/random, release/hold, group order. Scores count observed target colors. The evidence column opens one trial record. The profile includes every contributing trial ID.

| Lighting file | Seven fields (hex) | Requested Hz | Playback duration (s) | Optical score | Sessions with cue hits / scored | Passing 5 + 5 blocks | Evidence ID |
| --- | --- | ---: | ---: | --- | ---: | ---: | --- |
| [blue-quick](../../direct-colors/blue-quick-915000000.sub) | `11 00 00 3F 00 07 00` | 915,000,000 | 1.257150 | 2/2 cues, 0/1 shams | 1/1 | 0 | [4a9f8b52a8bf](../../../../runs/ford-field/20261204T124557Z-2360d4cb/4a9f8b52a8bf/result.json) |
| [detroit-blue](../../vectors/detroit-blue-915000000.sub) | `00 15 09 2F 25 22 00` | 915,000,000 | 1.001746 | 6/7 cues, 0/6 shams | 2/2 | 1 | [ca4c67d0abd0](../../../../runs/ford-field/20261204T124634Z-c3696e92/ca4c67d0abd0/result.json) |
| [dim-red](../../effects/dim-red-915000000.sub) | `11 00 18 00 00 07 00` | 915,000,000 | 1.257150 | 2/2 cues, 0/1 shams | 1/1 | 0 | [20e85cc396c1](../../../../runs/ford-field/20261204T130752Z-c9b2bf97/20e85cc396c1/result.json) |
| [off-reset](../../direct-colors/off-quick-915000000.sub) | `11 00 00 00 00 07 00` | 915,000,000 | 1.257150 | 15 lit→dark in 60 preparation playbacks, no lit-start sham | — | — | [fab2da8aa271](../../../../runs/ford-field/20261204T124046Z-aa83761c/fab2da8aa271/off-playback.json) |
| [red-fade-in](../../timing/red-fade-in-915000000.sub) | `00 00 2F 00 20 14 00` | 915,000,000 | 1.001674 | 2/2 cues, 0/1 shams | 1/1 | 0 | [3e29f886f6d7](../../../../runs/ford-field/20261204T131025Z-011a73ed/3e29f886f6d7/result.json) |
| [red-fade-out](../../timing/red-fade-out-915000000.sub) | `00 00 2F 00 00 24 00` | 915,000,000 | 1.001674 | 2/2 cues, 0/1 shams | 1/1 | 0 | [6145397fc054](../../../../runs/ford-field/20261204T131025Z-011a73ed/6145397fc054/result.json) |
| [red-hold-long](../../effects/red-hold-long-915000000.sub) | `00 00 2F 00 00 15 00` | 915,000,000 | 1.001674 | 4/4 cues, 0/2 shams | 2/2 | 0 | [e2d3970a092a](../../../../runs/ford-field/20261204T130752Z-c9b2bf97/e2d3970a092a/result.json) |
| [red-hold-short](../../effects/red-hold-short-915000000.sub) | `00 00 2F 00 00 14 00` | 915,000,000 | 1.001674 | 4/4 cues, 0/2 shams | 2/2 | 0 | [7905aaa81870](../../../../runs/ford-field/20261204T130752Z-c9b2bf97/7905aaa81870/result.json) |
| [red-quick](../../vectors/red-quick-915000000.sub) | `11 00 3F 00 00 07 00` | 915,000,000 | 1.257150 | 12/12 cues, 0/11 shams | 3/3 | 2 | [51259b021e1a](../../../../runs/ford-field/20261204T124046Z-aa83761c/51259b021e1a/result.json) |

Frequency labels in this table are requested Flipper settings. Short-cue outcomes depend on the initial light and wake state. A null response at one setting cannot establish a passband edge.

The short red recipe contains 20 group-zero direct-color frames in 1.25715 s. Its decoded body is `11 00 3F 00 00 07 00` (mode, green, red, blue, attack/random, release/hold, group). It has no wake prefix. The scored red responses show that the short recipe can coincide with red light under the recorded starting conditions. The idle-band wake interval remains unknown. [Quick red fixture](../../vectors/red-quick-915000000.sub)

| Red trial starting condition | Requested Hz | Cue hits / valid | Sham hits / valid |
| --- | ---: | ---: | ---: |
| OFF before each trial | 915,000,000 | 12 / 12 | 0 / 11 |

### FF02 yellow and purple presets

At the 915.000 MHz setting, the RGBC sensor measured each mixture relative to this wristband’s red, green and blue primary references. The reported ratios are fixture measurements. Perceived color and spectral output were not measured.

| Flipper preset | Measured component ratio | Passing trials |
| --- | --- | ---: |
| [yellow](../../palette/yellow.sub) | red / green, 0.984–0.993 | 3 / 3 |
| [purple](../../palette/purple.sub) | red / blue, 0.197–0.206 | 3 / 3 |

All 3 silent trials stayed dark, and the final OFF returned the fixture to darkness. [Palette results](../../../../runs/ford-field/palette/20261204T125459Z-31b45d27/summary.json) · [Raw optical trace](../../../../runs/ford-field/palette/20261204T125459Z-31b45d27/optical.jsonl) · [Operator guide — Set a wristband color](../../../../bench/README.md)


### Detroit blue repeatability on FF02

One ten-trial follow-up retained the original waveform, setting, dark reset and optical classifier. The pooled line retains both blocks. [Follow-up decision](../../../../runs/ford-field/20261204T124722Z-c04183b9/followup.json)

| Block | Blue hits / valid cues | Blue hits / valid shams | Invalid | Incomplete or unstarted |
| --- | ---: | ---: | ---: | ---: |
| Original screen | 1 / 2 | 0 / 1 | 0 | 0 |
| Fixed follow-up | 5 / 5 | 0 / 5 | 0 | 0 |
| Pooled | 6 / 7 | 0 / 6 | 0 | 0 |

### OFF reset measurements

Across 60 logged OFF playbacks, 15 were preceded by sustained light and followed by sustained darkness, 36 already began dark, and 9 had other or incomplete windows. These counts compare the 300 ms before dispatch with the 450 ms after CLI completion using the locked session dark threshold. The reset was a preparation step. The dedicated OFF test uses matched lit-start shams to check for spontaneous fading.

The OFF frame precedes both the lighting cue and the silent sham in these blocks. Red responses after OFF characterize that prepared state. Testing red from long idle requires a separate cohort with a recorded idle duration.

For trial `fab2da8aa271`, median clear changed from 710 (6 samples) to 3 (9 samples), with threshold 5. The machine profile lists every OFF observation. [Reset playback evidence](../../../../runs/ford-field/20261204T124046Z-aa83761c/fab2da8aa271/off-playback.json)

### Brightness and effect duration

- dim-red produced dark-subtracted red plateau counts of 75, 75.5 during the 0.5–1.5 s window after CLI completion.
- red-quick produced dark-subtracted red plateau counts of 672, 669.5 during the 0.5–1.5 s window after CLI completion.
- The dim-to-full median plateau ratio was 0.112 in this sensor geometry.
- The red-hold-long optical envelope lasted 1.051–1.151 s, 1.000–1.100 s across the trials with resolved onset and return to dark.
- The red-hold-short optical envelope lasted 1.151–1.251 s across the trials with resolved onset and return to dark.

Sustained red occurred in 0 effect shams. Envelope brackets include all repeated frames, rise and decay. Optical counts measure this fixture's light response. A firmware timer value and radiometric brightness would require independent measurements. [Per-trial optical measurements](../../../../runs/ford-field/20261204T130752Z-c9b2bf97/effect-measurements.json)


### Red optical phase measurements

Each entry bounds the time between threshold crossings on one active trial. Thresholds are 10% and 90% of that trial’s baseline-corrected red peak. A zero lower bound means the samples do not establish a positive minimum duration. The middle column measures time near peak. Multiple peaks can make one dwell duration ambiguous.

[effects session 20261204T130752Z-c9b2bf97](../../../../runs/ford-field/20261204T130752Z-c9b2bf97/phase-measurements.json) · [Session calibration (dark threshold 9 counts)](../../../../runs/ford-field/20261204T130752Z-c9b2bf97/calibration.json)

| Recipe | 10–90% rise (ms) | Near peak (ms) | 90–10% decay (ms) | Dark shams |
| --- | --- | --- | --- | --- |
| dim-red | 0–50, 0–50 | right censored, right censored | right censored, right censored | 1/1 |
| red-hold-long | 0–100, 0–50 | 901–1001, 950–1050 | 50–150, 0–100 | 1/1 |
| red-hold-short | ambiguous, 0–50 | ambiguous, ambiguous | ambiguous, 0–100 | 1/1 |
| red-quick | 0–100, 0–50 | right censored, right censored | right censored, right censored | 1/1 |

[timing session 20261204T131025Z-011a73ed](../../../../runs/ford-field/20261204T131025Z-011a73ed/phase-measurements.json) · [Session calibration (dark threshold 9 counts)](../../../../runs/ford-field/20261204T131025Z-011a73ed/calibration.json)

| Recipe | 10–90% rise (ms) | Near peak (ms) | 90–10% decay (ms) | Dark shams |
| --- | --- | --- | --- | --- |
| red-fade-in | 300–400, 301–401 | 451–551, 500–600 | 0–100, 0–100 | 1/1 |
| red-fade-out | 0–50, 0–50 | 501–601, 450–550 | 250–350, 300–400 | 1/1 |
| red-hold-long | 0–100, 0–50 | 900–1000, 950–1050 | 50–150, 50–150 | 1/1 |
| red-hold-short | 0–50, 0–100 | ambiguous, ambiguous | 0–100, 50–151 | 1/1 |

Across both repeats, red-fade-in had a longer rise and red-fade-out had a longer decay than the red-hold-short reference.

The timing comparison uses the two active repeats and one silent trial for each recipe. The EMPTY rows in the local lighting trials table identify the waveforms used in the separate fixture checks.

![Active and silent trials for the four red timing settings](timing-20261204T131025Z-011a73ed.png)


### RGB chase on the Flipper

The installation recorded byte-for-byte SD readback of the 200 ms RGB chase at `Ford_Field/rgb-chase.sub`. [Installation receipt](../../../../runs/ford-field/palette-install/chase-20261204T135219Z.json) · [Verified fixture](../../rgb-chase/rgb-chase-200ms-915000000.sub)


### Direct-color group screen

Each trial started from verified red. The blue cue varied the five-bit group field at a requested 915.000 MHz.

FF02 switched to blue on 1/31 nonzero group values. Blue appeared for 1. It stayed red at 30/31. All four group-zero controls switched to blue, and the silent trial stayed red. The follow-up trials were 1 → blue, 18 → red, 0 → blue. Final OFF returned the fixture to darkness. [Group screen summary](../../../../runs/ford-field/direct-groups/20261204T140312Z-770d738c/summary.json) · [Individual trials](../../../../runs/ford-field/direct-groups/20261204T140312Z-770d738c/trials.json)

These results apply to this specimen’s response to the direct blue cue. Its stored group and addressing rules remain unmeasured.


### Visible LED packages

The operator watched FF02 during red → blue → off. Operator observation: “All four visibly changed together”. [Observation and playback receipts](../../../../runs/ford-field/visual-observation/20261204T140131Z/observation.json)

A hit requires the predicted aggregate color to pass the calibrated detector. A dark-band sham follows the same observation window. Null outcomes alone do not identify a failure in the power, radio, decoder or optical path.

## Reproduction

From the project root, run `python -m bench corpus --set detroit`, then `python -m bench report --unit FF02`. The profile links to sessions and the content-addressed evidence index records raw hashes. The source archive and derived fixtures can be verified offline. [Machine profile](profile.json) · [Evidence index](evidence-index.json) · [Fixture provenance](../../vectors/manifest.json)

**Next experiment.** The individual group comparisons are complete. See the measured results in the local protocol reports. [Bench procedure](../../../../FORD_FIELD_RESEARCH_TOOL_PLAN.md)
