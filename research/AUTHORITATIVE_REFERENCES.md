# Manufacturer documents, patents, and hardware reference material

Collected 2026-11-28. These sources constrain interpretation; they are not a published specification for the project specimen.

## Product families

PixMob's own [Waveband](https://pixmob.com/products/led-wristbands/waveband) and [Waveband 4](https://pixmob.com/products/led-wristbands/waveband4) pages identify RF products. Product-family names, event branding, PCB revisions, and full model suffixes must be recorded separately. Marketing photographs and a concert name cannot establish a decoder or hardware revision. The project has its own [local identification record](../README.md); its four LED packages do not conflict with the different two-LED Waveband product listing.

## Receiver and transmitter components

The [HopeRF CMT2210LH v0.7 datasheet](https://www.hoperf.com/uploads/CMT2210LH_Datasheet_EN-V0.7-250915_1757984208.pdf) is recorded in the [source manifest](sources/vendor-manifest.json). Consult the application circuit, pin table, and crystal-frequency table. It specifies OOK and pairs a 26.1522 MHz crystal with nominal 915 MHz. This supports a band hypothesis for the local specimen, whose U3 identity is still probable. It does not verify our board's hidden traces, programming pads, or precise tuning. The frequently repeated crystal-times-35 shortcut is not a universally exact frequency law; see the RF report's offset/frequency discussion.

The [TI CC1101](https://www.ti.com/product/CC1101) supports OOK/ASK and a high band covering 779–928 MHz. A module advertised with all chip bands can still have a matching network for only one band. The separate [SX1276 specification](https://www.semtech.com/products/wireless-rf/lora-connect/sx1276) lists OOK as well as LoRa. Thus a successful RFM95/SX127x transmitter can operate in OOK mode without making the wristband a LoRa receiver. Part numbers and module variants need their own datasheets; some hobby README mappings are loose.

## Patent clues

[US10863607B2, Projection systems for distributed manifestation and related methods](https://patents.google.com/patent/US10863607B2/en), assigned in the record to Eski, is a useful IR research lead. The paragraph associated with Figure 4 gives an illustrative 38 kHz optical carrier and derives 694.44 microseconds per bit from 1,440 bit/s. The following section explains why long uninterrupted runs can undermine reception and motivates constrained coding. These passages help explain the IR literature's timing and line code, but do not prove every shipping product uses that timing, and do not define Tourmaline RF framing or checksums. This dossier makes no legal-status or freedom-to-operate assessment.

## Official training and fixture documents

- [PixMob School: PM Protocol slides](https://academy.uat.pixmob.com/app/uploads/2022/05/2.PixMob-School-Intro-to-PixMob-Part-2-PM-Protocol-Reduce.pdf): indexed excerpt describes a command-based light-pulse model and shows a June 16, 2020 revision. Direct retrieval failed through both web and ordinary HTTP access. Treat as a discovered source with a readable excerpt, not a fully inspected manual.
- [WASH 3.5 user guide](https://fccid.io/m/dc1f57eee54c9f2431a92cb856890f91ffcec19eb17ce9b400a5278abdf024dc.pdf): search-indexed Auto/Pro2 configuration instructions. Useful fixture vocabulary; full PDF not reviewed.
- [PixMob controllers brochure](https://exhibitorsearch.messefrankfurt.com/images/original/mics/10000005202401/0015034692/1705949668189_1320080405.pdf): search-indexed manufacturer material distinguishes IR wash, moving-head, and RF node controllers. DMX-side operation is not the over-the-air packet format.

## Regulatory filing pointers

These are manufacturer filings served by a third-party mirror, not measurements of this wristband. Index pages were read; most exhibits were not downloaded. Metadata-only confidential schematics are not available evidence.

| Filing | Frequency listed | Most useful pointers | Limit |
|---|---:|---|---|
| [WaveNode](https://fccid.io/2ADS4WAVENODE) | 915 MHz | Manual, internal photos, test report | Separate transmitter |
| [Adjustable Wave Node](https://fccid.io/2ADS4-ADJWAVENODE) | 915.2 MHz | [Manual](https://fccid.io/2ADS4-ADJWAVENODE/User-Manual/Users-Manual-6586277), [test report](https://fccid.io/2ADS4-ADJWAVENODE/Test-Report/Test-Report-6586273) | Separate transmitter |
| [WaveNode Gen 2](https://fccid.io/2ADS4WAVENODEG2) | 922.3 MHz | Internal photos, manual, antenna report | Does not identify target as 922 MHz |

## Similar-looking devices are not interchangeable

[Wristbandito](https://fkfd.me/projects/wristbandito/) is a first-person investigation of a **CrowdSync** wristband. The search-visible teardown mentions CMT2210LH and a 27.1412 MHz crystal. It is an adjacent hardware lead, not a PixMob decoder or evidence that a shared receiver IC implies a shared packet protocol. Likewise, keep Xylobands and K-pop lightsticks separate unless a source explicitly establishes the hardware and signaling relationship.

Source access details are in [supervisor_sources.json](data/supervisor_sources.json).
