# RF search, access and verification log

Research completed 28 November 2026 in the America/New_York time zone. All reading and capture analysis were offline or read-only HTTPS/GitHub operations. No radio, wristband, SDR, programming interface, antenna or firmware was operated. The [protocol chapter](RF_PROTOCOL.md) reports the conclusions and [42-entry source registry](rf_sources.json) records claim-level scope and limitations.

## Search coverage and access

| Search route | Queries or sources followed | Result and qualification |
|---|---|---|
| Web search | `Pixmob RF Tourmaline Wave2 RF weeknds The weeknd issue 2 protocol Pixmob 915 FSK`, `Pixmob RF WaveBand sueppchen protocol DHG effects RF FCC waveband Mayhem GitHub Tourmaline`, and `Pixmob RF Everbright Tourmaline issue 59 Pixmob-weidman confirmed RF wave2 RGB LED receptions reverse engineering` | Identified the original #59, European Wave2 release, Cement wiki, official product pages and mixed IR/RF results. Product marketing does not disclose usable packet framing. |
| GitHub issue search | `pixmob tourmaline`, `PixMob waveband`, `"W-4-RGB"` | The first returned the two Tourmaline issues and the crucial Cement CRC-correction #9. The quoted model fragment created many substring false positives. Read #59 comments, #2 issue body and comment inventory, Cement #4/#6/#7/#9/#10, and early main-repo #24/#43/#45. #2 had no comments at access. Retrieved full issue data via public REST when a connector call had an argument-name mismatch. [Exact issue metadata](../sources/rf-evidence/issue-evidence.json) |
| Repository discovery | Parent repository search returned 63 results. Screened the RF repositories, relevant general-purpose repositories and named related ports. [Shared search output](../data/github-repository-search.json) | Source was cloned to temporary directories for search and comparison. A README claiming an unknown checksum was checked against its own stored pulses. A recent general “playground” turned out to be IR-only. Dates when comparing repositories and issues refer to different snapshots. |
| Primary handoffs and language coverage | Original North American RF folder, German-origin Cement project in English, French `My5t3r10us` CEMENT investigation and `Atomik31` Wave2 bridge, Spanish concert owner’s English issue, Malaysia controller logs with some Chinese field notes | Read original French reports and source. “Trame” means a frame; the French replay source’s 72 repetitions are an implementation choice. English summaries of other sources are not counted as additional hardware trials. |
| Attachments | #2 links to a generated ZIP, generator and unit test outside the upstream Wave2 repository | All three fetched, hashed and inspected. The ZIP was decoded as data without installing it, extracting binaries or executing third-party scripts. [Attachment URL and hash manifest](../sources/rf-evidence/manifest.json) |
| Related sites | Hackster reusing Waveband guide | HTTP 403 in web fetch. The author’s contemporary GitHub report and primary source code are accessible, sufficient to identify OOK and the 915.0 MHz setting. The inaccessible page was not relied upon. [Author report](https://github.com/danielweidman/pixmob-ir-reverse-engineering/issues/43#issuecomment-1769797180) · [Source](https://github.com/MajedAbouhatab/Reusing-PIXMOB-Waveband-Without-Flipper-Zero/blob/695644e3f0d7762f0994c52ff48990f5f22d4829/main.cpp) |
| Receiver cross-check | HopeRF CMT2210LH V0.7 BOM, oscillator Table 5 and receiver-bandwidth notes | Nominal frequencies are manufacturer settings for a candidate chip. The datasheet’s 868.35 MHz example uses 26.3236 MHz, different from the 24.8117 measured on the European Tourmaline. [Manufacturer PDF](https://www.hoperf.com/uploads/CMT2210LH_Datasheet_EN-V0.7-250915_1757984208.pdf) |

The target board record and the measurement plan were consulted before evaluating external claims. [Teardown](../../README.md) · [Instrument plan](../../CONTROL_INSTRUMENT_PLAN.md)

## Pinned sources

| GitHub owner / repository | Revision inspected | Primary use |
|---|---|---|
| danielweidman/pixmob-ir-reverse-engineering | `b372420e1e1ff818a8d25ba50f0c71e97e62f138` | Edited payloads and original venue envelopes. |
| sueppchen/PixMob_waveband | `82f370d6db40da070f9b525e7914d0498a3fd638` | Cement library and empirical checksum data. |
| sueppchen/PixMob_waveband.wiki | `603c571750dc9ef5a4d43bd7851fa0f973a9e0a5` | Bit orientation, transmission, modes, hardware, EEPROM and CRC. The separate wiki Git repository has its own revision history. |
| weeknds/pixmob-wave2-flipper-zero | `74abc500488eed85fc02632726f4482cbba9be2a` | Wave2 generator, documentation and data encoding. |
| Guus245/pixmob-rf-controller | `5ad7716d36a2c146e75e52e2baba46694701257f` | Shakira replay report and 17 named waveform arrays. |
| bharvey88/esphome-pixmob | `f10f4d19ff2639eb4b1d13de38b4e5943bb51e74` | U.S. Cement comparison and encoding. |
| ximloke/pixmob-studio | `cbda0d6a214a8e1cf212e71cf3ff1d7c3eaf3425` | 922.36 MHz bench results and limitations. |
| My5t3r10us/rf-light-pixmob-waveband | `0932d73de89eb26fb8d1b6aa05417edd2b2605dc` | French 868 MHz replay tests and frequency comparison. |
| Atomik31/Pixmob-live | `9e48775374ea0221d7699ff9fa059cd6a1a2b9ca` | French Wave2 control bridge. |
| MajedAbouhatab/Reusing-PIXMOB-Waveband-Without-Flipper-Zero | `695644e3f0d7762f0994c52ff48990f5f22d4829` | OOK RadioLib port. |
| MajedAbouhatab/Controlling-PIXMOB-Waveband-with-WeMos-D1-Mini-and-CC1101 | `6d4475d3eacfb2bf72dca02d0962445a4d8c251c` | WeMos / Cement controls. |
| gijsn/esp32_pixmob_tx | `31ac70a262faffb17eff8ef7ddc288fd06017a8d` | EU Cement SX1276 port. |
| SkyThes/PixMob-bracelet-ESP32-C6-Controller | `dc025d9f03fb485edf8f31fb53bcc4fd96ec5795` | C6 Cement port. |
| lescai/pixmob-playground | `9ca68900b7291c24b70e16abc04053bf5e890d48` | Screened source and excluded IR-only implementation from RF evidence. |

## Offline reproduction

From the **PixMob project root**, run the following command with Python 3.10 or later. It only reads local files. Using the script's own directory as the input root also permits launching it from another directory.

```powershell
python research/sources/rf-evidence/verify_rf.py
```

The [104-record manifest](../sources/rf-evidence/manifest.json) records origin URL, Git commit where applicable, size and SHA-256 for locally retained input bytes. The [issue evidence index](../sources/rf-evidence/issue-evidence.json) preserves identifiers, authorship, timestamps, source-body hash and authored summaries of eight key posts. The issue attachments were retrieved as published. The retained Guus file consists solely of 17 arrays of signed durations extracted using Python AST literal parsing from the immutable source. It excludes two additional short arrays that appear in the “combo” category. README snapshots shared by the other researchers complement this selection. [Checker](../sources/rf-evidence/verify_rf.py) · [Reference output](../sources/rf-evidence/validation.txt)

The checker implements its own CRC recurrence using the published literal 6b/8b dictionary and checks saved bytes. The 63,917 response-labelled values supply a constrained corpus independent of the generator’s unit tests. The noisy-venue scan uses the stored duration signs, an alternating prefix candidate, approximately 510 µs quantization, a 218 µs interior run-error bound, legal dictionary symbols and CRC agreement. The detector can miss packets, particularly at bad signal-to-noise ratio, with glitches, incomplete first or last frames or different timing. Results do not estimate packet error rate, timing specification limits or the accuracy of the recording clock. Terminal-cell estimates exclude a run merging with a longer idle. A radio setting in a file header is not a measurement of the transmitted carrier. [Dataset method](https://github.com/sueppchen/PixMob_waveband/blob/82f370d6db40da070f9b525e7914d0498a3fd638/colorBrute/readme.md) · [RAW corpus](https://github.com/danielweidman/pixmob-ir-reverse-engineering/tree/b372420e1e1ff818a8d25ba50f0c71e97e62f138/rf/raw_wild_rf_captures)

**Two provenance details matter for interpreting the counts.** All 25 original Cleveland sightings of the EU gold vector occur in `RAW_20230415-180913.sub`, whose header specifies 915 MHz. One CRC-valid ordinary red fade in the same venue folder occurs in `RAW_20230415-180445.sub`, whose header specifies 433.920 MHz. One detection cannot establish operation at 433.92 MHz, and the source author says the non-915 captures did not yield functional replays. The other 5,355 valid frames in the April corpus occur under 915 MHz headers. [Original gold file](https://github.com/danielweidman/pixmob-ir-reverse-engineering/blob/b372420e1e1ff818a8d25ba50f0c71e97e62f138/rf/raw_wild_rf_captures/cavs_2023_playoffs_game_1_915Mhz/RAW_20230415-180913.sub) · [Replay log](https://github.com/danielweidman/pixmob-ir-reverse-engineering/blob/b372420e1e1ff818a8d25ba50f0c71e97e62f138/rf/raw_wild_rf_captures/cavs_2023_playoffs_game_1_915Mhz/README.md)

### Remaining evidence gaps

- No observed command outcome, sensitivity peak, receiver pin identification or accepted RF envelope on target W-4-RGB-009A-AA-1-1. A new result needs the specimen ID and synchronized optical/logic traces. [Instrument criteria](../../CONTROL_INSTRUMENT_PLAN.md)
- No known minimum inter-frame spacing, pause or wake sequence on the target. The Spanish Flipper experiments pooled bit-rate and wake-length changes but did isolate the existence of a beneficial pause in one comparison. [Experiment matrix](https://github.com/weeknds/pixmob-wave2-flipper-zero/issues/2)
- Four LEDs and the master/group fields do not establish independent package addressing. Nonzero group provisioning, settings persistence and dual flashes remain Cement leads. [Mode mapping](https://github.com/sueppchen/PixMob_waveband/wiki/mode)
- Source recurrence matters. The Tourmaline Flipper attachment imports the Wave2 encoder; numerous alternative controllers reuse the Cement library or U.S. recordings. Their reports cannot all be counted as independently discovered protocols. [Attached generator](https://github.com/user-attachments/files/34555763/tourmaline.py) · [US edited library](https://github.com/danielweidman/pixmob-ir-reverse-engineering/tree/b372420e1e1ff818a8d25ba50f0c71e97e62f138/rf/edited_rf_captures/915Mhz)

