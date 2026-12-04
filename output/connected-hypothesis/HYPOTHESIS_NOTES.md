# Connected circuit hypothesis H1

Revision H1 presents candidate electrical connections with guesses clearly marked. It supplements the earlier component/terminal sheets and does not replace the evidence register with assumptions.

## Drawings

- [Connected two-sheet PDF](tourmaline-connected-hypothesis.pdf).
- Power, receiver, controller and interfaces: [PNG](connected-1.png) / [editable SVG](connected-1.svg).
- All four RGB packages and proposed shared switching: [PNG](connected-2.png) / [editable SVG](connected-2.svg).
- [Generator](../../scripts/build_connected_hypothesis.py).

These are actual proposed electrical connections, including net-label connections between sheets. They are not just functional arrows. Amber dashed wires are unverified hypotheses. Purple dotted wires identify especially weak or illustrative component-role assignments. Every named net ends with `?`. Matching names mean a connection in this proposed circuit only.

Black symbols record observed component types/markings; black does not validate their proposed wiring. The battery's two-cell series arrangement is documented. The grounded receiver, power IC terminal roles, LED polarity and transistor type/pin functions are hypotheses. No numbered physical pinout is asserted. An unconnected U3 SCL candidate remains explicitly unresolved.

## Connection ledger

| ID | Proposed connections | Basis and confidence | Alternative / decisive check |
| --- | --- | --- | --- |
| H01 | Battery positive to L1; L1 to U1.LX; U1.OUT to VBOOST; C1 across battery and C2 across boosted output; U1 ground to battery negative | Moderate architectural plausibility from inductor, three-terminal U1 and 3V6 label. U1's functional pin roles and internal rectifier are unverified | Identify W8XU/logo and trace the three terminals. No external diode is invented; if the proposed internal power path is wrong, revise the whole converter model |
| H02 | VBOOST supplies U2 and the LED anodes; C3 bypasses that logic rail; common GND returns to battery negative | Low confidence in which loads use the boosted rail. Decoupling is plausible, exact capacitor assignment is not established | U2 may use raw battery or another switched rail. Measure and trace supply nodes; do not equate a printed 3V6 label with measured voltage |
| H03 | U2 shares a logical SCL/RX_EN function with a GPIO-powered RX_PWR_SCL rail; U3 VDDL and VDD5V are tied to that rail | Low confidence. This is an eight-pin controller allocation that permits three PWM outputs, RX data and two factory-interface functions | Actual receiver power switching may differ, and GPIO current capacity is unknown. Trace the supplies and observe sleep transitions; do not implement this arrangement as a new design based on the drawing |
| H04 | LED1-LED4 contain three separately accessible dice. Their anodes receive VBOOST and their cathodes are switched by three N-channel MOSFET candidates to ground | Plausible shared low-side architecture given four six-terminal packages and three parts marked 7002. Polarity, channel sharing and exact G/S/D pad maps are not measured | Series strings, other polarity or different routing are possible. Q1=red, Q2=green, Q3=blue is an illustrative color assignment, not a discovered mapping |
| H05 | R1-R4 are individual red-branch limiters; R5 and R6 limit the aggregate green/blue cathode banks; R7/R11/R12 pull down Q1/Q2/Q3 gates | Low-confidence allocation chosen to account for four equal 56-ohm parts, two lower resistances and three 100-kohm parts. It is one consistent topology, not the only one | The 56-ohm parts may serve other LED branches or feeds. R5/R6 may exchange colors or have another role. Gate resistor assignments are also provisional. Trace every resistor endpoint |
| H06 | L2 and C4 shunt the antenna node to ground; L3 is series matching; C5 shunts RFIN; C6-C8 bypass the receiver supply | Low-confidence mapping of board references onto a plausible receiver reference topology. The actual L/C values remain unknown | L2/L3 or capacitor functions/order may differ. C6/C7 physical association is unresolved. Use continuity and component measurements; do not import reference-design values |
| H07 | Y1 connects U3.XOSC to ground | Candidate receiver's reference circuit uses this oscillator arrangement; application to this device is unverified | Verify oscillator-terminal and case-contact assignments. The drawing represents the resonator electrically, not the physical crystal-pad layout |
| H08 | R9 (4.7 kohm) lies in series between U3.DATA and U2.RX | Weak, illustrative placement of a resistor whose role is untraced. This branch is purple | R9 could instead be a pull resistor, factory-interface resistor or have another role. Continuity will decide |
| H09 | R8 (15 kohm) biases U3's candidate CSB function to receiver supply | Weak, illustrative placement. It is not derived from a decoded U3 identity or observed trace. This branch is purple | R8 may be unrelated to CSB. The datasheet also describes these pins differently across figures. Trace before use |
| H10 | Pads labeled 3V6/SDA/SCL/GND connect respectively to VBOOST/PROG_DATA/RX_PWR_SCL/GND; optional R10 and SW1 form an input-to-ground branch | Low confidence. Familiar labels suggest roles but do not establish them. Physical PAD_A-D mapping remains unresolved | Pads may serve another IC or test function. R10 is not fitted, so its proposed path is OPEN; SW1 has no visible contact mechanism. Neither is shown as a conducting switch or jumper |

The LED package boxes enclose the three proposed LED dice only; R1-R4 are external resistors. Parallel dice need not share current evenly. This hypothesis depicts a possible existing circuit, not a recommendation to build it without checking currents and device ratings.

## What changed from revision A

The earlier [partial schematic](../schematic/README.md) intentionally left all intercomponent endpoints unresolved. H1 now places those components into a connected candidate topology, as requested. It preserves the same 35 PCB references and observed values and exposes the extra assumptions in this ledger.

The previous prohibition on adding speculative electrical nets applies to the verified evidence register, not to this explicitly authorized hypothesis drawing. No guessed connection has been promoted to a measured fact in that register.

## Sources

- [Component evidence and physical terminal conventions](../../SCHEMATIC_PREPARATION.md).
- [Instrument decision and measurement plan](../../CONTROL_INSTRUMENT_PLAN.md).
- [HopeRF CMT2210LH datasheet v0.7](https://www.hoperf.com/uploads/CMT2210LH_Datasheet_EN-V0.7-250915_1757984208.pdf), typical application p.2 and pin information p.10: candidate RF/oscillator structure only. Its conflicting supply-pin numbering is not resolved by this drawing.
- [Related Waveband MCU observations](https://github.com/sueppchen/PixMob_waveband/wiki/MCU): another unit's unmarked eight-pin controller and shared SCL/standby observation motivate H03. They do not identify this unit's MCU or pinout.

## Rebuild

From the project root:

```powershell
python scripts/build_connected_hypothesis.py
pdftoppm -r 110 -png output/connected-hypothesis/tourmaline-connected-hypothesis.pdf output/connected-hypothesis/connected
```

Both final pages are visually reviewed, with reference coverage and text-overlap checks. These checks validate the artifact, not the circuit hypothesis.
