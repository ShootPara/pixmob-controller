# pixmob-controller

Control Ford Field PixMob RF wristbands with a Flipper Zero. The **Windows Lighting Desk** provides a color wheel, intensity slider, solid color, fades, strobe, OFF and a one-minute demo. The **handheld controller** puts twelve ready-to-send lighting files in the stock Flipper Sub-GHz menu. Both use the working 915.000 MHz setting from this project.

![Windows Lighting Desk with color wheel, intensity control, playback buttons and demo](output/ford-field/lighting-desk.png)

### Windows Lighting Desk

Install Python 3.11 or newer with Tk, download or clone the repository, and open PowerShell in its root. Connect the Flipper with a USB data cable, return it to its home screen, and close other PC applications using its serial port.

```powershell
py -m pip install -r requirements.txt
py ".\PixMob Lighting Desk.pyw"
```

The lighting controls work with the Flipper alone. The Arduino and optical sensor were used to measure results. If the Windows panel says a handheld app is open, press **Back** on the Flipper until its home screen appears, then click **Reconnect Flipper**. For multiple connected devices, select the intended port. [Setup and operating guide](bench/README.md)

### Standalone Flipper

Copy the enclosed `Ford_Field` folder into `subghz` on the Flipper microSD card. Then open **Sub-GHz → Saved → Ford_Field → Demo → Send**. The same directory holds the individual colors, RGB chase and OFF. A PC is only needed for the installation. [Ready-to-copy folder](flipper/subghz/Ford_Field/) · [Handheld installation](flipper/README.md)

### Research and experiments

- [Project history](PROJECT_HISTORY.md) follows the teardown, hardware diagnostics, failed approaches, controlled experiments and app development in order.
- [Research dossier](PIXMOB_DOSSIER.md) and [source archive guide](research/README.md) cover the published RF, IR and BLE work, with board-specific qualifications and upstream provenance.
- [Bench results and measurements](FORD_FIELD_RESEARCH_TOOL_PLAN.md#results-and-remaining-work) link to the two individual bands, combined tests, negative controls, measurements and complete trial records.
- [Firmware](firmware/), [instrument plan](CONTROL_INSTRUMENT_PLAN.md) and [schematic preparation notes](SCHEMATIC_PREPARATION.md) document how the fixture and drawings were made.

The public release retains all 39 teardown views, annotated reports, diagrams, derived lighting vectors and the privacy-edited bench archive. The optional source retrieval tool restores third-party material from its publishers for full offline research replay. [Research reproduction workflow](research/README.md)

## Ford Field lighting controls

Open [PixMob Lighting Desk](<PixMob Lighting Desk.pyw>) on Windows with the Flipper connected over USB, or run `python -m bench.panel` from this folder. The panel controls the bands together. Release the color wheel or intensity slider to apply a change. **Fade in** rises to the selected level, **Fade out** darkens the current color, and **Strobe** repeats short bursts until you change the cue. **Demo** plays a 60-second color and light show at the selected intensity and ends dark. At 0:32–0:38, red on group 0 alternates with blue on group 1 every half-second for six cycles. Both tested bands respond to both groups. Press **OFF** or **Esc** to stop early. [Panel preview](output/ford-field/lighting-desk.png)

On the prepared Flipper, open **Sub-GHz → Saved → Ford_Field** and select **Demo**, then press **Send** to play the full one-minute show without a computer. It finishes dark. You can also choose a color or **rgb-chase**. [Demo SD readback](runs/ford-field/palette-install/demo-groups-20261204T145158Z.json) The chase plays red, green and blue three times at 200 ms per color and ends on blue. Send **off** to darken the band. The ten color/OFF presets and the chase were read back from the card. [Color controls](bench/README.md#set-a-wristband-color) · [Color installation receipt](runs/ford-field/palette-install/receipt.json) · [Chase installation receipt](runs/ford-field/palette-install/chase-20261204T135219Z.json)

Both individually tested Ford Field wristbands responded to red and blue at the **915.000 MHz** Flipper setting. Both produced dim red at about 11% of their own full-red reading. On FF02 yellow and purple each passed three out of three trials. On both bands, raising attack from 0 to 4 slowed the red rise, and raising release from 2 to 4 slowed the decay. The measured fade intervals spanned roughly a quarter to four tenths of a second. [Lighting capabilities](bench/README.md#lighting-capabilities) · [Side-by-side timing results](FORD_FIELD_RESEARCH_TOOL_PLAN.md#results-and-remaining-work)

On FF01, one frame produced a roughly 0.6-second red pulse at hold 4 or a 1.05-second pulse at hold 5. Fade setting 6 took about 1.6 seconds in either direction. Quick red worked 7 min 3 s after OFF and held for at least five minutes without refresh. Blue then took over. [Idle and hold test](runs/ford-field/idle-hold/20261204T135332Z-04cf2168/result.json) The measured eight-level red curve gives practical controller settings for dimming. [Single-frame and repeated pulses](output/ford-field/PROTOCOL_SPEC.md#frame-repetition-and-pulse-shape) · [Brightness settings](output/ford-field/PROTOCOL_SPEC.md#red-brightness-settings)

FF01 also played four red–blue pairs in order at up to 10 full cycles per second in the tested files. For slower, individually visible changes, the 200 ms file gives 2.5 cycles per second. [Switching evidence](output/ford-field/PROTOCOL_SPEC.md#red-and-blue-switching-speed) · [200 ms playback file](output/ford-field/color-switch/alternate-200ms-915000000.sub)

The [Ford Field group protocol spec](output/ford-field/units/FF-GROUP/PROTOCOL_SPEC.md) contains the live shoebox results, tested lighting files and Detroit recording evidence. For trials on individual wristbands, see the [FF01 protocol spec](output/ford-field/PROTOCOL_SPEC.md) and the [FF02 replication report](output/ford-field/units/FF02/PROTOCOL_SPEC.md). The [bench operator guide](bench/README.md) covers calibration, controlled trials and offline reproduction.

The research tool and its experiment procedures are documented in the [Ford Field implementation plan](FORD_FIELD_RESEARCH_TOOL_PLAN.md).

This project documents a PixMob **Tourmaline V0.5.0** battery-powered RF crowd-lighting module. The device is designed to mount in a wristband or similar wearable. During a concert or event, a central transmitter broadcasts commands that make many modules display synchronized colors, flashes, fades and grouped effects.

## Schematic preparation status — November 28, 2026

**Connected circuit proposal:** [Hypothesis H1 PDF](output/connected-hypothesis/tourmaline-connected-hypothesis.pdf) now shows a possible fully connected power, receiver, controller and LED circuit. [View the images, editable SVGs and connection-by-connection guess ledger](output/connected-hypothesis/HYPOTHESIS_NOTES.md). Amber dashed wires are guesses; purple dotted branches are especially uncertain assignments. This version was explicitly requested to make the proposed topology visible.

Revision A is available as a [three-sheet schematic PDF](output/schematic/tourmaline-v0.5.0-partial-schematic.pdf), with [editable SVG sheets, PNG previews and a terminal inventory](output/schematic/README.md). It includes all 35 recorded PCB references and explicitly marks unresolved terminals, identities and values. The drawing preserves the evidence limits below; it is not a completed pin-to-pin netlist.

The December 4 lighting trials used the Flipper Zero as the transmitter and the Mega/APDS9960 as the optical sensor at 64× gain and about 20 samples per second. The rig ran without the external CC1101, whose startup diagnostic failed. The Mega and Flipper appeared as COM4 and COM5 respectively during qualification. Rediscover them after reconnecting. [Instrument configuration and history](CONTROL_INSTRUMENT_PLAN.md)

Read [SCHEMATIC_PREPARATION.md](SCHEMATIC_PREPARATION.md) before drawing the circuit. It records the component inventory, readable markings, physical terminal conventions, evidence limits, unresolved connections and drawing acceptance criteria. This README describes probable operation; its functional arrows are **not a verified netlist**.

The available photographs support a labeled component map and a partial reconstruction with explicit unknowns. They do **not** yet support a complete, electrically verified schematic. No continuity, component-value or operating-voltage measurement log is present. In particular, a `3V6` label is not a measurement of 3.6 V.

The preparation review found an omission in the earlier description: the board has four six-terminal RGB-style packages labeled `LED1` through `LED4`. `LED1` and `LED4` sit on folded end tabs and therefore appeared edge-on in the first whole-board photographs; the new face-on views in photos 35 and 36 confirm their designators and package construction. Their die-to-pad assignments and electrical connections remain unresolved.

## Identification

The product label shows:

- Model: `W-4-RGB-009A-AA-1-1`
- Lot: `VN-2505-4824`
- Manufacturing location: Vietnam
- Supply: `3 V — LR03 1.5 V × 2`
- PCB revision: `PIXMOB TOURMALINE V0.5.0`

The lot code probably represents a May 2025 production batch, although that encoding is not formally documented. See the [model-label photograph](<Teardown Photos/01-assembled-rear-model-label.jpg>).

## Functional architecture

This is a hypothesis about functional blocks. Connections and shared channels shown below have not been verified pin by pin.

```text
Two AAA cells in series
        |
        `-- Board power network
                +-- U1 + L1 probable boost/power circuit
                |       `-- Rail associated with the 3V6 test pad
                +-- U2 controller (exact supply path untraced)
                `-- U3 receiver (exact supply path untraced)

RF antenna -- RF matching -- U3 receiver -- U2 controller
                                               |
Central switch/input --------------------------+
                                               |
                                  Probable RGB PWM channels
                              through Q1 / Q2 / Q3 switches
                                (color assignment unknown)
                                               |
                                    LED1 through LED4
                                  (routing not yet traced)
                                               |
                                      Diffusing cover
```

The evidence supports a receiver, controller and RGB light source. No Bluetooth, Wi-Fi, charging or transmitting circuitry has been identified in the photographs.

## Mechanical construction

The enclosure is approximately 65–70 mm long and roughly 30 mm wide, based on the ruler in the [opened-device photograph](<Teardown Photos/09-opened-device-pcb-and-batteries-with-ruler.jpg>).

It consists of two molded plastic halves:

- A translucent front cover that serves as an optical diffuser.
- A rear chassis that holds the batteries, PCB, contacts and wristband attachment features.
- Molded perimeter ribs and latches that align the two halves.
- Four projecting exterior structures that probably retain or route the fabric wristband.
- Internal diffuser ribs and a central molded actuator or support peg.

The seam is not designed as a normal battery door. It appears snap-closed, heat-staked, ultrasonically joined or assembled using some combination of those methods. The [inside of the front cover](<Teardown Photos/08-removed-front-cover-interior.jpg>) shows no separate lens assembly: the entire milky-white shell acts as the light mixer.

## Power system

### Batteries and contacts

The device uses two LR03/AAA alkaline cells connected in series:

```text
Cell 1 negative -- Cell 1 -- end bridge -- Cell 2 -- Cell 2 positive
```

The pack produces approximately 3.0–3.2 V with fresh alkaline cells and about 2.0–2.6 V as the cells become depleted under load.

A metal bridge at one end joins the cells in series. At the other end, two broad spring contacts carry the resulting pack positive and negative to the PCB. The positive connection is explicitly marked `VBAT+`. The contacts are stamped spring metal rather than wires, allowing the PCB, contact system and battery holder to form one compact assembly.

### Power conversion

Near the battery input are:

- `U1`: a small power-control or regulator IC. Direct inspection reported by the owner on November 28, 2026 identifies a logo and the marking `W8XU`; the manufacturer and exact part number remain unidentified.
- `L1`: a shielded inductor marked `150`, probably 15 µH.
- `C1`, `C2` and `C3`: input/output filtering and energy-storage capacitors.
- A production test point marked `3V6`.

Together, these strongly indicate a boost converter producing approximately 3.6 V. That boosted rail is particularly useful for the blue and green LED dice, whose forward voltage can approach or exceed a partially discharged two-cell battery pack. Boosting the LED supply maintains brightness and color balance as the batteries fall below 3 V.

The microcontroller and receiver may run directly from the battery rail or from a separately switched part of the regulated rail. The photographs do not expose enough traces to establish that division definitively. A power-optimized design would normally keep the logic on the lowest practical voltage and energize the high-current LED rail only when needed.

## Circuit board

The electronics are built on a thin flexible printed circuit with a white coverlay or solder mask. The populated portion is stiff enough for surface-mount assembly, while the unpopulated tail carries the printed radio structure.

Visible markings include:

- `PIXMOB TOURMALINE V0.5.0`: product and PCB revision.
- `94V-0`: PCB material flammability classification.
- `3TEK` and a UL-recognition symbol: likely board-fabricator or laminate certification.
- Reference designators for the ICs, LEDs, transistors, inductors, resistors, capacitors, crystal and switch.

The underside macro photographs show several long, roughly parallel covered conductors, including rounded hairpin turns near the free end. This establishes a folded or meandered layout rather than a single solid rectangular copper area. The opaque coverlay and shallow photographic contrast do not reveal every junction or via, so the complete electrical path still cannot be reconstructed from the images alone.

The flexible construction integrates the component board, battery contacts, folded antenna, factory test pads and an unpopulated switch footprint without needing a separate antenna wire or rigid daughterboard.

## Main controller: U2

`U2`, the unmarked eight-pin IC near the center, is almost certainly the main microcontroller. Its likely responsibilities are:

- Reading the demodulated data stream from the RF receiver.
- Recognizing valid PixMob packets.
- Checking group or addressing information.
- Decoding requested RGB values and animation parameters.
- Producing PWM signals for red, green and blue.
- Managing fades, flashes, attack/hold/release timing and persistent colors.
- Controlling sleep and receiver wake intervals.
- Reading the optional central switch.
- Retaining firmware and possibly configuration data in internal nonvolatile memory.

The owner confirmed by direct inspection on November 28, 2026 that U2 has no marking. Its exact part number remains unidentified; further photographs are not expected to recover an absent marking.

The four large copper production pads near the labels `3V6`, `SDA`, `SCL` and `GND` are probably used for manufacturing programming, configuration or automated testing. Individual pad-to-label mapping and electrical destinations remain unverified. `SDA` and `SCL` normally mean serial data and serial clock, although here they may be reused as a programming interface rather than a normal runtime I²C bus. Their labels do not establish which IC they connect to.

No clearly separate EEPROM is present, so the controller probably contains its firmware and effect state internally.

## RF receiver: U3

`U3`, the eight-pin IC near the right end, is the radio receiver. Its package, connections, nearby crystal and RF matching network closely match a HopeRF/CMOSTEK `CMT2210LH` or a compatible/custom-marked equivalent.

The U3 package marking is:

```text
004
2344dQ1095
```

This may include a device code plus production or lot information, but the marking alone has not been decoded to an orderable part number. `CMT2210LH` therefore remains a topology-and-crystal-based candidate rather than a confirmed identity.

The CMT2210LH is a stand-alone OOK receiver with:

- A single RF input.
- A demodulated digital data output.
- An external frequency-setting crystal.
- No register interface required during normal reception.
- Support for the 868 and 915 MHz ISM bands.
- A 2.0–3.6 V low-voltage operating mode.

Its documented pins are ground, RF input, supply-selection pins, digital data output and crystal input, matching the circuit topology visible here. See the [HopeRF CMT2210LH datasheet](https://www.hoperf.com/uploads/CMT2210LH_Datasheet_EN-V0.7-250915_1757984208.pdf).

Because this is a receiver-only IC and there is no visible transmitter power amplifier or transmit/receive switching network, the module does not appear capable of transmitting anything back to the show system.

### Crystal and likely receive band

`Y1`, the metal crystal adjacent to U3, is marked `26.1522`. The CMT2210LH datasheet lists that exact crystal value for its nominal 915 MHz configuration, so the board is very likely an Americas 915 MHz-band variant.

Community work on Tourmaline boards uses an approximate 35-times-crystal relationship and therefore proposes **915.327 MHz** as a test frequency:

```text
26.1522 MHz × 35 = 915.327 MHz
```

Use **915.000 MHz** for the saved controls. Both bands responded at that setting. FF01 also responded in two red trials each at 915.100, 915.200 and 915.327 MHz. These are Flipper settings with optical evidence. The exact transmitted carrier and the band’s peak receive frequency remain unmeasured. [Frequency trials](output/ford-field/PROTOCOL_SPEC.md#frequency-evidence)

A European Tourmaline uses a 24.8117 MHz crystal and has been experimentally confirmed near 868.4 MHz. Reverse engineers have also confirmed the receiver's OOK data output and corresponding Tourmaline signaling on that regional version. See the [same-board Tourmaline investigation](https://github.com/danielweidman/pixmob-ir-reverse-engineering/issues/59).

A later implementation notes that photographs of the Americas board show `26.1522` and proposes approximately 915.327 MHz, but explicitly says the Americas version was not radio-tested. See the [Tourmaline protocol investigation](https://github.com/weeknds/pixmob-wave2-flipper-zero/issues/2).

### FCC context

No FCC ID appears on this wristband's label, and no public FCC certification grant was found for model `W-4-RGB-009A-AA-1-1`. This is a receiver-only product; under [47 CFR 15.101](https://www.ecfr.gov/current/title-47/chapter-I/subchapter-A/part-15/subpart-B/section-15.101), an ordinary Part 15 receiver may be authorized through a Supplier's Declaration of Conformity rather than an FCC certification grant, so the absence of an FCC ID is not surprising.

PixMob's legal entity, Eski Inc., does have public grants for related event transmitters: the [WaveNode at 915 MHz](https://fccid.io/2ADS4WAVENODE), the [Adjustable Wave Node at 915.2 MHz](https://fccid.io/2ADS4ADJWAVENODE) and the [WaveNode Gen 2 at 922.3 MHz](https://fccid.io/2ADS4WAVENODEG2). These filings show that PixMob operates equipment in the U.S. 902–928 MHz band and make a 915 MHz Americas receiver plausible. They do not establish the exact center frequency of this Tourmaline board. Both 915 MHz and the proposed 915.327 MHz value fall within the 902–928 MHz band covered by [47 CFR 15.249](https://www.ecfr.gov/current/title-47/chapter-I/subchapter-A/part-15/subpart-C/section-15.249).

### Antenna and matching network

The otherwise empty PCB tail contains several long parallel conductors that reverse direction in rounded hairpin turns. Together with their location beside the RF matching network, this is strong evidence for a folded or meandered printed antenna. Folding the conductor provides useful electrical length while fitting inside the small housing. The photos do not show enough contrast to identify the exact feed point, ground relationship or total electrical length.

Around U3 are components labeled `L2`, `L3` and `C4` through `C8`. This area likely includes RF matching, filtering and receiver supply decoupling. Proximity alone does not establish which capacitors belong to which function. Possible functions include:

- Transforming the antenna impedance toward the receiver's required input impedance.
- Tuning the antenna/receiver combination for the regional frequency.
- Suppressing out-of-band energy.
- Isolating the sensitive receiver input from board noise.
- Coupling the antenna efficiently despite the small enclosure.

The exact component values cannot be read reliably from the photographs.

## RGB light system

The board contains four six-terminal RGB-style LED packages labeled `LED1`, `LED2`, `LED3` and `LED4`. `LED2` and `LED3` lie flat on the main populated section. `LED1` and `LED4` are mounted on narrow flex tabs folded approximately perpendicular to the main board, which is why they looked like smaller edge packages in the original views. Photos 35 and 36 show those tabs unfolded and establish that the end devices use the same general six-terminal, multi-die construction. Individual die colors, polarity and pad assignments have not been measured. Mixing RGB brightness produces the displayed color:

- Red + green = yellow.
- Red + blue = magenta.
- Green + blue = cyan.
- Red + green + blue = white.

The LEDs illuminate the translucent housing, which spreads their light across the visible face.

### LED switching

`Q1`, `Q2` and `Q3` are three small transistor packages located around the controller and LEDs. Photos 24 and 25 show `7002` markings consistent with 2N7002-family MOSFETs, although the exact manufacturer, pinout and circuit role remain unverified. Three color-channel switches are a plausible interpretation:

```text
Controller RGB PWM -- Q1 / Q2 / Q3 -- probable color channels
                                         |
                                  LED1 through LED4
                                   (routing unknown)
```

The exact transistor-to-color assignment cannot be determined without continuity measurements, so the diagram deliberately does not map Q1, Q2 or Q3 to red, green or blue.

All four RGB-style packages may share three color channels. Three visible transistors make that plausible, but do not prove parallel wiring, equal intensity or the absence of additional direct controller drive. The folded tabs explain the physical orientation of LED1 and LED4, not their electrical routing.

Nearby resistors likely provide some combination of LED current limiting, transistor drive, biasing and rail sensing. Their readable markings are now recorded individually in the schematic preparation document. A resistor's location or value does not by itself establish its function. PWM from U2 is a likely means of brightness and color control.

## Switch or central actuator

The underside of the flexible PCB has a clearly marked `SW1` footprint with two circular plated contacts of different sizes. Separate covered traces appear to leave the contacts, but no switch body, metal dome or conductive overlay remains on the photographed board. The nearby two-pad `R10` footprint is also unpopulated. Together with the front cover's central molded actuator, this supports an optional two-terminal pressure or membrane-switch function more strongly than a capacitive-touch electrode. Possible uses include:

- Factory testing.
- Manual wake-up.
- Mode selection.
- Demonstration behavior.
- A reusable-event feature.

The photographs establish the footprint and contacts, but not the missing contact mechanism or firmware behavior. It could have been closed by a separate dome, conductive membrane or assembly-time fixture, or it may never have been populated in this model. Its electrical destination is probably one of U2's inputs, but the covered traces cannot be followed far enough to prove that connection. `R10` could provide optional biasing or configuration for the input, but that is also unverified.

## Factory test and programming interface

The copper pads near labels `3V6`, `SDA`, `SCL` and `GND` appear intended for a pogo-pin production fixture. The mapping from each printed label to each physical pad and the destinations of those pads still need verification. Possible manufacturing uses include:

- Power the board without installed batteries.
- Program the controller.
- Write regional or event configuration.
- Select a group or address.
- Verify RGB output.
- Test receiver operation.
- Measure current consumption.

These are test pads, not a consumer connector.

## Operating sequence

The likely operating sequence is:

1. Two AAA cells provide the raw 3 V battery supply.
2. U2 starts and initializes its stored settings.
3. U3 listens for OOK radio traffic in the 915 MHz band; 915.327 MHz is an unverified candidate center frequency.
4. U3 converts the received RF envelope into a digital bitstream.
5. U2 validates and decodes the incoming PixMob packet.
6. If the packet applies to this device or its programmed group, U2 extracts the requested color and effect.
7. U2 generates three PWM signals for the red, green and blue switching transistors.
8. The LED drive network illuminates LED1 through LED4; their shared or independent connections have not been traced.
9. The translucent housing blends the light into a large glowing surface.
10. After an activity window, the controller reduces power and periodically wakes the receiver to check for new commands.

Measurements from the European Tourmaline board family found that it remains active for about two minutes after power-up, then periodically enables its receiver for roughly 250 ms every 30 seconds. That behavior extends battery life but means a sleeping band needs a sufficiently long wake transmission. This was measured on the European variant, so it should be treated as relevant board-family behavior rather than a guaranteed measurement of this exact Americas unit.

## Signaling characteristics

### Control readiness versus schematic readiness

The bench demonstrated lighting control on two Ford Field wristbands running their original firmware. Eighteen archived Detroit recordings yielded 306 distinct message bodies with valid checksums. The Flipper sent direct-color commands and replayed a recorded Detroit blue cue that produced blue on both bands. Long-idle wake timing, pin assignments and independent control of the four LED packages remain open. [FF01 protocol and traces](output/ford-field/PROTOCOL_SPEC.md) · [FF02 replication](output/ford-field/units/FF02/PROTOCOL_SPEC.md)

### Reported protocol properties

Work on the same board family indicates:

- OOK/ASK radio modulation.
- About 1,960 bits per second.
- Approximately 510 µs per bit.
- Fixed command frames containing color, mode, group, timing and integrity information.
- Persistent colors and an explicit off or black command.
- A wake sequence required after the device enters deep sleep.
- One-way broadcast control rather than pairing with each wristband.

The microcontroller performs packet decoding. U3 only converts the radio waveform into logic-level data.

## Components not present

The photographs show no evidence of:

- An infrared photodiode or dark IR window.
- Bluetooth or Wi-Fi hardware.
- A USB port.
- Charging circuitry.
- A rechargeable cell.
- A microphone.
- A speaker or buzzer.
- An accelerometer.
- A display.
- A user-accessible firmware connector.
- A radio transmitter stage.

This is therefore a deliberately minimal, low-cost, one-way RF lighting node: batteries, receiver, controller, RGB drivers, LEDs and diffuser.

## Confidence and unresolved details

Directly established from the device:

- Model, lot, battery type and supply voltage.
- Tourmaline V0.5.0 PCB revision.
- Two AAA cells.
- Four six-terminal RGB-style packages labeled `LED1` through `LED4`; LED1 and LED4 are mounted on folded end tabs.
- Three transistor-designated packages Q1/Q2/Q3.
- U1, an inductor marked `150`, nearby capacitors and a printed `3V6` label; actual rail voltage and topology are unmeasured.
- U2 and U3 eight-pin packages, Y1 crystal, small passives near U3 and production pads; their functional identifications are inferences below.
- A two-contact `SW1` footprint, an unpopulated `R10` footprint and folded/meandered covered conductors on the PCB tail.

Functional identifications and hypotheses:

- U3 is likely an OOK receiver; CMT2210LH compatibility is a candidate identification, not a confirmed part number or pinout.
- The crystal and receiver datasheet identify this as a 915 MHz-band variant; 915.327 MHz is a plausible but unmeasured candidate center frequency.
- U2 is the main controller; a shared three-channel PWM LED drive is plausible but remains untraced.
- U1 and L1 likely form a boost supply; the output rail and loads remain untraced.

Not conclusively established without electrical probing:

- Exact U1 and U2 part numbers.
- Complete pin-to-pin connectivity and physical pin numbering for the unidentified parts.
- LED1–LED4 die colors, polarity, pad assignments and shared-versus-independent channel routing.
- Capacitor and RF inductor values; component tolerances, ratings and exact packages.
- Exact Q1/Q2/Q3 color assignments.
- Actual voltage at the pad labeled `3V6`, and whether the logic uses that net, `VBAT` or another switched supply.
- The missing contact mechanism and firmware role of `SW1`, and the function of adjacent `R10`.
- The antenna feed/ground relationship, total electrical length and matching-component values.
- Whether the `-1-1` suffix changes firmware, grouping or another event-specific option.

## Teardown photographs

The complete labeled photo sequence is in [Teardown Photos](<Teardown Photos/>). The most useful images for following the covered conductors are the [SW1/contact close-up](<Teardown Photos/20-underside-sw1-contact-outline.jpg>), [center trace view](<Teardown Photos/21-underside-flex-traces-center.jpg>) and [tail-end hairpin view](<Teardown Photos/22-underside-flex-traces-end.jpg>).

Photos 23–30 provide the first component close-up pass. Particularly useful are [Q3 and resistor markings](<Teardown Photos/24-macro-u2-controller-led2-second-pass.jpg>), [Q1/Q2 and controller-area resistors](<Teardown Photos/25-macro-u2-controller-test-pads-closeup.jpg>), [Y1, U3 and the receiver area](<Teardown Photos/28-illuminated-u3-led3-crystal.jpg>) and [R2, R5, R11 and R12](<Teardown Photos/29-illuminated-u2-led2-test-pads.jpg>). “Illuminated” in these filenames describes the photographic lighting, not a recorded powered LED test.

Photos 31–39 are ordered by capture time. They add a clearer [U3/Y1 view](<Teardown Photos/31-macro-u3-marking-y1-led3.jpg>), face-on confirmation of the folded [LED4](<Teardown Photos/35-macro-unfolded-led4-face-and-label.jpg>) and [LED1](<Teardown Photos/36-macro-unfolded-led1-face-and-label.jpg>) packages, a closer [U3/RF-passive view](<Teardown Photos/37-macro-u3-pins-c6-c7-rf-passives.jpg>) and another [controller/driver view](<Teardown Photos/39-macro-u2-led3-test-pads-closeup.jpg>).
