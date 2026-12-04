# PixMob hacking and protocol research dossier

Public-source review completed November 28, 2026. Local bench results updated December 4, 2026.

## Start here

**The Flipper controls both tested Ford Field wristbands at its 915.000 MHz setting.** The optical fixture recorded repeatable red and blue on each band, green, dim red and timed pulses on FF01, and the expected yellow and purple mixtures on FF02. An OFF command returned a lit band to darkness. The photographed teardown board's label has yet to be matched to either individually tested band. [Lighting capability table](bench/README.md#lighting-capabilities) · [FF01 measurements](output/ford-field/PROTOCOL_SPEC.md) · [FF02 replication](output/ford-field/units/FF02/PROTOCOL_SPEC.md)

The November review covers infrared, Bluetooth LE and sub-GHz RF families. Its RF framing and CRC checks supplied the starting point for the December bench trials. The project decoded 15,520 CRC-valid frame occurrences from 18 Detroit recordings. The controller generates new RGB cues and reproduces recorded examples. [Corpus measurements](runs/ford-field/corpus/summary.json) · [RF source review](research/agents/RF_PROTOCOL.md) · [Flipper controls](bench/README.md#set-a-wristband-color)

This is a broad, reviewed public-source collection, **not a claim to have scraped the entire internet**. It records inaccessible material, search-only leads, forks, partial demonstrations, and unresolved contradictions rather than silently treating them as established knowledge. Private Discord history, unindexed/deleted posts, and unavailable video transcripts remain outside the collected evidence.

The final index contains **197 qualified source records covering 171 distinct URLs**, plus a separate **190-repository discovery inventory** and **150 outbound link leads**. These sets overlap; neither forks nor repeated reports are counted as independent experiments. Forty-eight README snapshots and the key protocol/capture inputs can be restored from pinned sources. [Exact inventory counts](research/data/catalog-stats.json).

## Knowledge-base map

| Resource | What it answers |
|---|---|
| [RF protocol and evidence](research/agents/RF_PROTOCOL.md) | Tourmaline/CEMENT/Wave2 signaling, frequency disputes, frame format, line code, CRC, wake, effect parameters, captures and offline checks |
| [Infrared, BLE and software ecosystem](research/agents/IR_ECOSYSTEM.md) | Historical failures, firmware analysis, IR codec, EEPROM, phone/Arduino/Flipper/Broadlink/MQTT/Pi/MIDI tools, separate BLE branch |
| [International community research](research/agents/INTERNATIONAL_COMMUNITY.md) | Multilingual first-person reports, translations, regional differences, forum/video evidence limits |
| [What worked and what failed](research/OUTCOME_MATRIX.md) | Condensed outcome ledger with reasons, model scope and evidence links |
| [Manufacturer, patent and hardware references](research/AUTHORITATIVE_REFERENCES.md) | Product families, receiver/transceiver datasheets, patent clues, training material and RF transmitter filings |
| [Source index](research/SOURCE_INDEX.md) | Source URLs, language, retrieval status, findings and caveats |
| [Repository catalog](research/REPOSITORY_CATALOG.md) | All 63 non-fork GitHub search matches and 127 fork metadata records; unrelated matches explicitly excluded from technical evidence |
| [Outbound resource leads](research/OUTBOUND_LINKS.md) | Links extracted from repository READMEs, including media, tools, community hubs and follow-up leads |
| [Research method and search coverage](research/RESEARCH_METHOD.md) | Search strategy, agent roles, access failures, stopping criteria and archive limitations |
| [Supervisor review and corrections](research/REVIEW_LOG.md) | Claims checked, corrections issued, final verification and remaining uncertainties |
| [Machine-readable source registry](research/data/all_sources.json) | Searchable source records, retaining source-specific evidence grades |

## The target and what transfers

The [local teardown record](README.md) identifies model `W-4-RGB-009A-AA-1-1`, PCB `TOURMALINE V0.5.0`, crystal marking `26.1522`, two AAA cells and four RGB-style packages. U2 remains unmarked. U3 resembles a CMT2210LH-class OOK receiver; its exact identity and hidden wiring are not fully verified.

| Evidence | What it establishes | What it does not establish |
|---|---|---|
| [Tourmaline issue #59](https://github.com/danielweidman/pixmob-ir-reverse-engineering/issues/59) | Americas identification plus a later contributor's European reception and RFM95 control experiment | The opening unit is a related `-1-2` SKU, not our complete `-1-1` SKU; European success is not an Americas bench test |
| [Wave2/Tourmaline issue #2](https://github.com/weeknds/pixmob-wave2-flipper-zero/issues/2) | Further color, wake and framing work with downloadable artifacts | Source-file naming/comments do not override the tester's stated board revision; regional transfer remains unproven |
| [sueppchen RF implementation](https://github.com/sueppchen/PixMob_waveband) | CEMENT encoding/checksum and effect/state behavior | Every mode or nonvolatile write working on Tourmaline |
| [915 MHz ESPHome project](https://github.com/bharvey88/esphome-pixmob) | First-person control on a US CEMENT V1.1 sample and implementation details | Verified control of this Tourmaline or universal sustained-color semantics |
| [IR firmware work](https://github.com/jamesw343/PixMob_IR) | Deep protocol recovery on identified IR boards | MCU identity, firmware dump method or programming voltage for the RF target |

## Findings that prevent wasted effort

1. **Choose the transport from the hardware.** An IR phone app cannot reach an RF-only board. A Bluetooth-to-IR controller does not mean the wristband itself uses Bluetooth. The BLE research is a distinct generation. [Family comparison and examples](research/agents/IR_ECOSYSTEM.md).
2. **Use the 915.000 MHz Flipper setting for the Ford Field presets.** Both individual bands responded there. FF01 also produced red in short trials at 915.100, 915.200 and 915.327 MHz. The exact emitted carrier and receiver sensitivity peak still require RF measurements. [Local frequency results](output/ford-field/PROTOCOL_SPEC.md#frequency-evidence) · [Frequency analysis](research/agents/RF_PROTOCOL.md)
3. **The RF checksum is not universally unknown.** The established CEMENT-style codec combines 6-bit fields, 6b/8b symbols and a reversed CRC-12. The offline review matches public single-frame captures and a large brute-force dataset. An older project's unsuccessful CRC guesses remain useful failure history, not the current ceiling of knowledge. [RF analysis and checks](research/agents/RF_PROTOCOL.md).
4. **Receive, decode, and visibly act are different milestones.** A recovered square wave proves a radio path; a valid checksum proves a property of recorded data; a dark LED can reflect sleep, addressing, state, configuration or an ineffective optical test. Only controlled observation establishes the unit's actual response. [Existing instrument plan](CONTROL_INSTRUMENT_PLAN.md).
5. **Raw files can contain mistakes or omit idle time.** Offline IR checking found four checksum mismatches among 84 main presets; RF captures sometimes omit trailing low cells. Name labels such as red/white are not calibrated RGB measurements. [IR preset review](research/agents/IR_ECOSYSTEM.md), [RF parser review](research/agents/RF_PROTOCOL.md).
6. **Wake and persistence vary.** Reports of repeated bursts, background-color modes, automatic fades and power-on listening windows must stay attached to their tested model and mode. A refresh workaround on one band is not proof that all PixMob firmware requires continuous transmission. [RF report](research/agents/RF_PROTOCOL.md), [outcome ledger](research/OUTCOME_MATRIX.md).
7. **Hardware/software setup failures matter.** Documented causes include wrong transmitter module matching, battery sag, ESP32 boot-strapping/SPI pin problems, old library APIs, timing alignment and format conversion. Several failures were fixed without changing the protocol. Others remain unexplained. [Community report](research/agents/INTERNATIONAL_COMMUNITY.md).
8. **Factory pads are not a programmer specification.** Historical ABOV reflashing and Nyquest IR firmware reads succeeded on identified hardware. Tourmaline SDA/SCL markings and one unrelated I2C ACK report do not establish a safe flashing route or an LED-register interface. [Failure history](research/agents/IR_ECOSYSTEM.md), [RF pad experiments](research/agents/RF_PROTOCOL.md).

## Open questions after the Ford Field trials

- Exact emitted carrier, receiver sensitivity versus frequency and operating range outside the bench geometry.
- Accepted timing tolerances, wake from long idle, brightness curves, individual fade and hold durations, and power-on behavior.
- Whether all four LED packages share channels and which published commands affect them.
- The exact U2/U3 identities and programming/debug interfaces.
- Which CEMENT/Tourmaline protocol modes, group commands and persistent settings transfer without change.

The December tests used the Flipper transmitter and the Mega optical sensor. The original receiver-DATA probe and calibrated RF measurements remain separate hardware investigations. [Instrument plan](CONTROL_INSTRUMENT_PLAN.md) · [Ford Field bench plan](FORD_FIELD_RESEARCH_TOOL_PLAN.md)

## How to use this dossier for later questions

For a claim about a command or failed approach, keep five items together: **board/model, signal medium and region, exact source/version, observed outcome, and confidence limit**. Begin with the specialist report, follow the source link or retained artifact, and consult the review log for superseded claims. Searchable JSON is in `research/data`. The [source retrieval guide](research/README.md) explains how to restore authorized local copies of upstream snapshots under `research/sources`. See each publisher’s terms for its materials.
