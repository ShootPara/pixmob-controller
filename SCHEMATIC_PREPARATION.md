# Tourmaline V0.5.0 schematic evidence and drawing contract

Reviewed: November 28, 2026. Applies to the photographed `W-4-RGB-009A-AA-1-1`, lot `VN-2505-4824`, PCB `PIXMOB TOURMALINE V0.5.0`.

## Readiness decision

The owner subsequently requested a connected circuit with likely wiring and clearly identified guesses. [Hypothesis H1](output/connected-hypothesis/HYPOTHESIS_NOTES.md) fulfills that request as a separate proposal. It may show speculative electrical nets and candidate symbol functions when marked as such. The strict evidence-only drawing rules below continue to apply to revision A and the verified register; they do not prohibit this expressly requested hypothesis layer. H1 does not establish physical pin mappings or change any measurement status.

Revision A has now been drawn: [PDF](output/schematic/tourmaline-v0.5.0-partial-schematic.pdf), [editable sources and previews](output/schematic/README.md). The three sheets include every reference in this register. The generated terminal inventory lists unresolved endpoints; it is not a traced electrical netlist. The [instrument decision record](CONTROL_INSTRUMENT_PLAN.md) captures the approved direction for gathering the missing electrical and behavioral evidence.

**Ready for a labeled component map and a partial schematic explicitly showing unresolved areas. Not ready for a complete verified electrical schematic.**

The source evidence consists of the descriptive README, 39 teardown photographs and the owner's direct observations. There is no manufacturer schematic, traced netlist, continuity log, measured voltage record or measured passive-value record. Covered traces and unidentified parts prevent a unique reconstruction. Additional wording cannot supply missing electrical evidence.

This document controls schematic preparation where the README's functional narrative is less precise. It must travel with any preliminary drawing. Do not call a drawing “accurate complete schematic” while the electrical blockers below remain open.

## Evidence and notation

- **PHOTO:** visible package, silkscreen or marking on this unit; does not establish hidden connectivity.
- **OWNER OBSERVATION:** direct inspection reported by the owner; preserve the reported marking without treating it as a decoded part identity. On November 28, 2026, the owner reported U1 has a logo and reads `W8XU`, and confirmed U2 has no marking.
- **DECODED:** nominal value inferred from a readable component code; not a measurement or proof of tolerance/rating.
- **CANDIDATE:** plausible identity, function, value or connection; must remain explicitly qualified.
- **MEASURED:** reserved for a recorded measurement on this unit. No entries currently qualify.
- **UNKNOWN:** not established. This is different from zero, absent, open circuit or intentionally unconnected.
- **NOT FITTED:** footprint visibly empty in the photographed condition; does not prove the original assembly history.

Do not use confidence in the overall architecture to upgrade a particular wire, pin number or value to confirmed. Do not borrow another revision's netlist or a datasheet reference circuit as this board's wiring.

## Photo index used for component identification

| ID | Evidence |
| --- | --- |
| P11 | [Whole component side](<Teardown Photos/11-removed-pcb-component-side.jpg>): placement, reference designators and the edge-on views of folded LED1/LED4 |
| P19 | [Underside at contacts](<Teardown Photos/19-underside-sw1-pads-and-contacts.jpg>): SW1 and empty R10 |
| P20 | [SW1 outline](<Teardown Photos/20-underside-sw1-contact-outline.jpg>): two circular contacts, nearby R10 |
| P23 | [Power area](<Teardown Photos/23-macro-led2-power-section-second-pass.jpg>): R1, C1, L1, U1, LED2 |
| P24 | [Controller left](<Teardown Photos/24-macro-u2-controller-led2-second-pass.jpg>): Q3, R2, R5, R11, R12 |
| P25 | [Controller center/right](<Teardown Photos/25-macro-u2-controller-test-pads-closeup.jpg>): Q1, Q2, R3, R6, R7, R9 |
| P27 | [Receiver area](<Teardown Photos/27-macro-u3-led3-crystal-straight-on.jpg>): RF passives and R4 |
| P28 | [Lit receiver macro](<Teardown Photos/28-illuminated-u3-led3-crystal.jpg>): Y1 marking, U3 marking and R8 |
| P29 | [Lit controller macro](<Teardown Photos/29-illuminated-u2-led2-test-pads.jpg>): resistor codes, C2/C3 placement, Q3 |
| P30 | [Lit power macro](<Teardown Photos/30-illuminated-led2-power-section.jpg>): R1, L1, U1 |
| P31 | [Receiver marking macro](<Teardown Photos/31-macro-u3-marking-y1-led3.jpg>): U3 marking `004 / 2344dQ1095`, Y1 `26.1522` marking and LED3 |
| P35 | [Unfolded LED4](<Teardown Photos/35-macro-unfolded-led4-face-and-label.jpg>): `LED4` designator, six terminals and RGB-style package face |
| P36 | [Unfolded LED1](<Teardown Photos/36-macro-unfolded-led1-face-and-label.jpg>): `LED1` designator, six terminals and folded-tab construction |
| P37 | [U3/RF pin area](<Teardown Photos/37-macro-u3-pins-c6-c7-rf-passives.jpg>): U3 terminals and nearby C6/C7 area |
| P38 | [U3 marking close-up](<Teardown Photos/38-macro-u3-marking-y1-closeup.jpg>): alternate U3 marking angle and Y1 area |
| P39 | [Controller/driver close-up](<Teardown Photos/39-macro-u2-led3-test-pads-closeup.jpg>): U2, Q1/Q2, LED3, factory-pad area and clear R9 `472` marking |

The filenames' “illuminated” wording is not evidence that the board was powered or a particular LED die emitted light. Original photos are authoritative; rotated/cropped inspection copies do not add evidence.

## Orientation and terminal naming

Use P11 as the component-side orientation: `PIXMOB` text upright at the bottom, battery contacts and L1 on the left, U3 and the matching components on the right, factory pads along the top. Rotate macro views to match before assigning positions. Never transfer left/right directly from an underside view.

Until manufacturer numbering is established, use **physical location IDs**, not guessed pin numbers:

- U2: `U2.LEFT1` through `U2.LEFT4` from top to bottom; `U2.RIGHT1` through `U2.RIGHT4` from top to bottom.
- U3: `U3.TOP1` through `U3.TOP4` from left to right; `U3.BOTTOM1` through `U3.BOTTOM4` from left to right.
- U1: `U1.TOP_LEFT`, `U1.TOP_RIGHT`, `U1.BOTTOM` for the three visible terminals. Confirm no concealed extra terminal before freezing a footprint.
- Q1/Q2: `Qn.LEFT_TOP`, `Qn.LEFT_BOTTOM`, `Qn.RIGHT`; Q3: `Q3.LEFT`, `Q3.RIGHT_TOP`, `Q3.RIGHT_BOTTOM`.
- LED2/LED3: `LEDn.TOP1..TOP3` and `LEDn.BOTTOM1..BOTTOM3`, each row from left to right in P11. These are pad locations, not RGB or anode/cathode assignments.
- LED1: `LED1.P36_TOP1..TOP3` and `LED1.P36_BOTTOM1..BOTTOM3`, each row from left to right in P36. LED4 uses the corresponding `LED4.P35_*` names in P35. These photo-registered names avoid losing orientation when the end tabs are folded back into the installed position.
- Horizontal two-terminal passives: `.LEFT` and `.RIGHT`; vertical passives: `.TOP` and `.BOTTOM`, in the P11 orientation. Use a marked photo for any ambiguous placement before recording measurements.
- Four factory pads: `PAD_A`, `PAD_B`, `PAD_C`, `PAD_D`, left to right in P11. These are documentation aliases, not PCB designators. The spatial relationship of printed labels alone does not prove a one-to-one electrical mapping.
- SW1: `SW1.LARGE` and `SW1.SMALL`, referring to the circular contacts in P20, not manufacturer pin numbers.
- R10: use `R10.P20_LEFT` and `R10.P20_RIGHT` in the original P20 view until a registered underside map exists.
- Battery contacts: `BAT_CONTACT_UPPER` and `BAT_CONTACT_LOWER` in P11 until contact-to-cell polarity has been recorded. Keep the visible `VBAT+` marking in the drawing; do not infer the negative connection solely from the other contact's location.
- Folded-tab packages LED1 and LED4 are now confirmed as six-terminal RGB-style packages. Their flex-to-main-board routing still requires continuity tracing.

Record any eventual manufacturer pin number in a separate mapping column. A molded dot suggests an orientation but is not sufficient to identify an unknown IC's functions.

## Component register

This is an evidence inventory, not a procurement BOM. Package dimensions, tolerances and ratings remain unknown unless explicitly stated. All listed components are visibly populated except R10 and the absent SW1 mechanism. Every electrical terminal's net remains to be recorded.

### Semiconductors and lights

| PCB reference | Observed detail | Permitted drawing label / unresolved detail | Evidence |
| --- | --- | --- | --- |
| U1 | Small three-terminal package beside L1; owner reports logo and `W8XU` marking | `U1 — marked W8XU; unidentified probable power IC`. Manufacturer/logo identity unresolved. Do not assign VIN/GND/SW or select a regulator symbol with a guessed pinout | P23/P30; owner direct inspection, November 28, 2026 |
| U2 | Eight-terminal IC; owner confirms no marking | `U2 — unmarked unidentified controller (probable MCU)`. Physical pad IDs only; further marking photographs are not required | P11/P24/P25/P29; owner direct inspection, November 28, 2026 |
| U3 | Eight-terminal IC marked `004` on the first line and `2344dQ1095` on the second | `U3 — unidentified OOK receiver; CMT2210LH candidate`. Do not rename it definitively until the marking is decoded or the pinout is electrically verified | P11/P28/P31/P38 |
| Q1 | Three-terminal package; marking appears `7002` | `Q1 — marked 7002; 2N7002-family candidate`. Manufacturer and G/S/D mapping unverified | P25 |
| Q2 | Three-terminal package; `7002` marking | `Q2 — marked 7002; 2N7002-family candidate`. Manufacturer and G/S/D mapping unverified | P25 |
| Q3 | Three-terminal package; `7002` marking | `Q3 — marked 7002; 2N7002-family candidate`. Manufacturer and G/S/D mapping unverified | P24 |
| LED1 | Six-terminal RGB-style package on a folded end tab; reference visible face-on | `LED1 — RGB-style, pad/color/polarity map unknown`; no assumed common anode/cathode | P11/P36 |
| LED2 | Six-terminal RGB-style package lying flat on the main board | `LED2 — RGB-style, pad/color/polarity map unknown`; no assumed common anode/cathode | P23/P24/P29 |
| LED3 | Six-terminal RGB-style package lying flat on the main board | `LED3 — RGB-style, pad/color/polarity map unknown`; no assumed common anode/cathode | P27/P28/P39 |
| LED4 | Six-terminal RGB-style package on the opposite folded end tab; reference visible face-on | `LED4 — RGB-style, pad/color/polarity map unknown`; no assumed common anode/cathode | P11/P35 |

There are four confirmed six-terminal RGB-style packages, LED1 through LED4. LED1 and LED4 appeared smaller only because their flex tabs were folded and the packages were viewed edge-on. Neither the three transistor count nor the resistor values proves that all four share channels, are wired in parallel or display identical colors.

### Resistors

Standard numeric decoding is recorded separately from the observed code. These are nominal interpretations, not measured resistance. Functions and endpoints remain UNKNOWN for every resistor.

| Reference | Readable marking | Decoded nominal value | Evidence / qualification |
| --- | --- | --- | --- |
| R1 | `560` | 56 ohm | P23/P30 |
| R2 | `560` | 56 ohm | P24/P29 |
| R3 | `560` | 56 ohm | P25/P27 |
| R4 | `560` | 56 ohm | P27/P28 |
| R5 | `9R10` | 9.10 ohm | P24/P29 |
| R6 | `120` | 12 ohm | P25; marking is upside down in the upright board view |
| R7 | `104` | 100 kohm | P25; vertical resistor immediately right of U2, below R9 |
| R8 | `153` | 15 kohm | P28; above/right of U3 |
| R9 | `472` | 4.7 kohm | P39 resolves the softer P25 marking; nominal value decoded from the code, not electrically measured |
| R10 | No component fitted | NOT FITTED; intended value UNKNOWN | P19/P20; retain footprint, do not replace with a zero-ohm link |
| R11 | `104` | 100 kohm | P24/P29; right of the R11/R12 pair |
| R12 | `104` | 100 kohm | P24/P29; left of the R11/R12 pair |

`560` is not 560 ohm; `120` is not 120 ohm. Do not turn these low values into color assignments or specific LED branches without tracing.

### Inductors, capacitors and crystal

| Reference | Observation / position in upright component view | Permitted value |
| --- | --- | --- |
| L1 | Large shielded part marked `150`, left of U1, P11/P30 | Candidate 15 uH; marking convention and actual inductance unverified |
| L2 | Leftmost of the three vertical parts at lower-right RF area, P27/P28 | UNKNOWN |
| L3 | Rightmost of that three-part group, P27/P28 | UNKNOWN |
| C1 | Horizontal ceramic-looking part near VBAT+ and R1, P23/P30 | UNKNOWN |
| C2 | First vertical capacitor to the right of U1, P29 | UNKNOWN |
| C3 | Second vertical capacitor to the right of U1, nearer the 3V6 label, P29 | UNKNOWN |
| C4 | Middle part between L2 and L3, P27/P28 | UNKNOWN |
| C5 | Horizontal part immediately below U3, P27/P28 | UNKNOWN |
| C6 | One of two horizontal parts at far lower-right edge, P27/P28 | UNKNOWN; exact C6/C7 placement association remains to be confirmed |
| C7 | Other horizontal part at far lower-right edge, P27/P28 | UNKNOWN; exact C6/C7 placement association remains to be confirmed |
| C8 | Horizontal part above U3, between Y1 and R8, P27/P28 | UNKNOWN |
| Y1 | Metal crystal can clearly marked `26.1522`, above LED3/left of U3, P28/P31 | 26.1522 MHz marking interpretation; terminal and case-ground map UNKNOWN |

Do not assign 100 nF to an unmarked capacitor because it appears to be decoupling. Do not copy RF component values from the receiver's typical circuit: the antenna, layout, regional tuning and board reference designators may differ.

### Contacts and non-component features

| Feature | Observation | Required representation |
| --- | --- | --- |
| Battery assembly | Two LR03/AAA cells and series bridge described in README | Preserve 2 x 1.5 V series pack; trace which physical board contact is positive/negative |
| Factory interface | Four copper pads, labels 3V6/SDA/SCL/GND in the same area | Show physical aliases and the printed labels; pad-to-label and endpoint mapping pending |
| SW1 | Two circular plated contacts and outline; no switch mechanism visible | `SW1 — footprint/contact pair; mechanism absent in photos`. Do not imply a fitted pushbutton or a known normally-open electrical circuit |
| Antenna structure | Covered folded conductors in flex tail | Functional antenna block with feed/ground topology UNKNOWN; no invented geometric RF model |

Do not add PCB designators `BT1`, `TP1` or `ANT1` as if they were observed. If a CAD tool requires them, explicitly mark them as drawing-assigned aliases in the register.

## Receiver datasheet caution

The [HopeRF CMT2210LH datasheet, version 0.7](https://www.hoperf.com/uploads/CMT2210LH_Datasheet_EN-V0.7-250915_1757984208.pdf) is a candidate reference, not proof of U3 identity. Its pin information is internally inconsistent: the page 10 arrangement shows pin 3 VDDL and pin 4 VDD5V, but Table 6 lists pin 3 VDD5V and pin 4 VDDL. Early diagrams label pins 6/7 NC; page 10 identifies SCL/CSB. Do not resolve these conflicts by guessing.

Candidate assignments without that supply-pin conflict are 1 GND, 2 RFIN, 5 DATA and 8 XOSC. They still require U3 identity/orientation and board-connection verification. Keep candidate functions separate from physical pad IDs. Table 1 lists 26.1522 MHz for nominal 915 MHz operation; that does not measure this board's actual tuned center frequency.

## Electrical blockers and completion evidence

All rows are OPEN as of this review. Better photographs can settle markings and visible layout; the covered connections generally require continuity tracing. Measurements must refer to this physical unit.

| ID | What must be established | Evidence needed to close it |
| --- | --- | --- |
| E01 | Complete component inventory and C6/C7 association | LED1/LED4 identities and six-terminal construction are now resolved photographically; reconcile the remaining fitted parts and empty footprints against the register |
| E02 | Battery positive, negative and GND relationship | Cell/contact identification and unpowered continuity to the physical factory pads; record which pad is actually GND |
| E03 | U1/L1/C1/C2/C3 power topology and rail destinations | Endpoint-to-endpoint trace including all three U1 terminals; identify U1 or preserve unidentified symbol; measure rail voltage separately |
| E04 | Every U2 terminal, its supply and control signals | Eight physical-pad mappings to parts/nets; identify part/pinout if available; unknown identity alone must not justify missing wires |
| E05 | U3 identity/orientation and all eight terminals | Marking or compatible-pinout evidence, resolution of datasheet inconsistency, actual supply/data/crystal/RF connections |
| E06 | Q1/Q2/Q3 terminal functions and color-channel assignments | Device identification or suitable electrical characterization; trace each terminal and confirm driven LED die/color |
| E07 | LED1–LED4 internal die polarity/pad maps and wiring | Isolated or otherwise unambiguous diode characterization plus endpoint mapping; record which parts share a net and which have individual series resistors |
| E08 | Every resistor's two endpoints | Continuity/resistance record accounting for parallel paths; retain photo-decoded nominal values separately. R9's `472` marking is now resolved by P39 |
| E09 | All capacitor/inductor values and endpoints | Connectivity plus component identification or suitable value measurement; in-circuit readings may be misleading |
| E10 | Y1 terminal map and RF/antenna feed/ground network | Trace physical pads and vias; distinguish series paths, shunt elements, DC continuity through inductors and actual common copper |
| E11 | Factory pad mapping, SW1 and R10 destinations | Trace each physical pad; document both R10 lands even though the resistor is not fitted |
| E12 | State-dependent supply behavior if drawing claims switched rails | Record voltage at pack, factory pads, U1, U2, U3 and LED supply nodes during startup, awake and sleep states |

Exact operating RF frequency, firmware behavior and lot-code meaning are not necessary to draw proven wiring; they can remain qualified annotations. A component of unknown value can appear on an accurate *partial* schematic as UNKNOWN. A missing connection cannot be replaced with a plausible wire.

## Measurement record contract

Before unpowered continuity, resistance or diode testing, remove both batteries and any external supply and allow stored charge to dissipate. Record actual readings and instrument mode; a continuity beep alone is insufficient because low-value resistors and inductors can also produce it. Do not short factory pads or inject power through 3V6/SDA/SCL based on their labels. Any powered measurements should use the normal battery connections after polarity is established.

For each observation record:

```text
Record ID | From physical terminal | To physical terminal | Board power state
Instrument/mode | Reading and units | Probe polarity if relevant
Photo/measurement evidence | Interpretation | Open alternatives
```

For each resulting net record:

```text
Net ID | Complete list of physical terminals | Supporting record IDs
Manufacturer pin aliases (if verified) | Assigned functional name (if verified)
```

For each device record its pin map separately from its identity. Do not equate a component-connected path with a single copper net. Every terminal must end in a supported net, an explicitly verified unused terminal, or UNKNOWN. An untested terminal is never `NC`.

## Drawing instructions for the next task

1. Preserve this exact unit/revision and all confirmed PCB references, including LED1 through LED4. Preserve the documented folded-tab orientation of LED1 and LED4 rather than redrawing them as unrelated edge emitters.
2. Use a deterministic electrical drawing format with editable source, preferably schematic CAD or structured SVG, plus a readable PDF/PNG export. Text and connections must be inspectable. Do not use a generative illustration as the authoritative electrical record.
3. Arrange sections as battery/power, controller/test pads, LED network, receiver/crystal/RF, and optional switch footprint. Placement on the page does not imply connectivity.
4. Label every component with reference, value or UNKNOWN, and identity confidence. For inferred values include the marking, for example `L1: marked 150; 15 uH candidate`.
5. Use solid electrical wires only for supported connections. Use junction dots for connections; crossings without dots do not connect. Never give separate unknown nodes the same net name: CAD tools may silently join them.
6. Put suggested functional relationships in a separate dashed functional overlay or inset with a legend. Dashed relationships are not electrical nets and must not enter the netlist.
7. Use unidentified device blocks with physical terminal IDs when pinouts are unknown. Do not select an N-MOSFET, common-anode LED, boost regulator or MCU symbol with unverified numbered pins and let the library imply a pinout.
8. Preserve NOT FITTED status for R10 and absence of the SW1 mechanism. Keep intended circuit function unknown until traced.
9. Include the component register and source references. The title block must say `Partial reverse-engineered reconstruction — unresolved connections marked` until the relevant blockers close.
10. Keep power rails separate until continuity proves they are the same. `3V6` is a printed label; `3.6 V measured` requires a dated reading and operating state. Do not assign U2/U3 supplies from the architecture narrative.

## Acceptance before calling a schematic complete

- Every observed component, including all four six-terminal LED packages and the unpopulated footprints, is represented or explicitly accounted for.
- Every physical terminal has a traceable disposition; no hidden unknowns or automatically connected power pins remain.
- All wires and net-name equivalences have evidence; component paths have not been mistaken for common copper.
- Values, markings, fitted status, device identity and pin mappings agree with the register; unresolved facts remain labeled.
- The drawing is compared visually against the photographs and electrically against the completed net record. CAD rule checks alone cannot validate reverse engineering.
- Exported labels, pin numbers, junctions and crossing wires are readable and match the editable source.
- Claiming a full value-and-part-number reproduction additionally requires all part identities, nominal values, relevant ratings and package/pinout details to be resolved.

Current conclusion: the documentation now gives explicit instructions for an honest partial drawing and a defined path to an exact reconstruction. The remaining information gap is physical electrical evidence, not artistic interpretation.
