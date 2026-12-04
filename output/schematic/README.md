# Tourmaline V0.5.0 partial schematic, revision A

Generated November 28, 2026 for `W-4-RGB-009A-AA-1-1`, PCB `PIXMOB TOURMALINE V0.5.0`.

## Deliverables

- [Printable three-sheet PDF](tourmaline-v0.5.0-partial-schematic.pdf), approximately A3 landscape. Print at original size for the intended label size.
- Sheet 1: power, controller and factory interfaces — [SVG](01-power-controller-interfaces.svg) / [PNG](sheet-1.png).
- Sheet 2: all four LEDs, switching candidates and nearby resistors — [SVG](02-leds-and-drivers.svg) / [PNG](sheet-2.png).
- Sheet 3: receiver, crystal and RF-area passives — [SVG](03-receiver-and-rf.svg) / [PNG](sheet-3.png).
- [Machine-readable component and terminal inventory](component-terminals.json).
- [Deterministic generator](../../scripts/build_schematic.py).

All 35 recorded PCB references are represented: U1-U3, Q1-Q3, LED1-LED4, R1-R12, C1-C8, L1-L3, Y1 and SW1. Battery contacts, factory pads and the antenna structure are also accounted for. U1 is labeled `W8XU`; U2 is unmarked; U3 retains its observed package code and candidate identity.

## Reading the drawing

Amber question boxes end independent unresolved terminals. They do not mean that those terminals are intentionally unconnected, and identical question marks do not join nets. Short solid lines at components are their leads. The separate dashed functional overview is a hypothesis, not a set of electrical connections.

Standard resistor, capacitor and inductor symbols show identified component types. Unidentified ICs, transistor pinouts and LED internal die maps use terminal blocks so a library symbol cannot silently assign an unverified pinout. Y1 and the antenna explicitly retain unresolved contact enumeration rather than inventing contacts. R10 is not fitted; SW1 shows contacts without a fitted mechanism.

Numeric resistor values are decoded nominal markings, not measurements. L1's 15 uH interpretation is qualified. C6/C7 physical footprint association remains unresolved. Manufacturer pin numbers are not substituted for the photo-based terminal IDs. See [the evidence register](../../SCHEMATIC_PREPARATION.md) for orientations and source photographs.

`component-terminals.json` contains 108 named unresolved terminal records, plus explicit notes where package/contact enumeration itself is unknown. `known_board_nets` is empty because no intercomponent net has yet been recorded as verified. This file is a tracing worksheet, not an importable completed CAD netlist.

## Rebuild and review

From the project root:

```powershell
python scripts/build_schematic.py
pdftoppm -r 110 -png output/schematic/tourmaline-v0.5.0-partial-schematic.pdf output/schematic/sheet
```

The generator requires ReportLab; PNG rendering requires Poppler. It checks reference coverage, unique terminal IDs and page text bounds. Visually inspect all three rendered sheets after changing the layout. `text-layout.json` is a generated layout-audit aid.

This release is a partial reconstruction with all current unknowns exposed. It does not imply successful RF control, electrical continuity verification or suitability for manufacturing a duplicate. The selected next work is the [automated transmit-and-measure instrument](../../CONTROL_INSTRUMENT_PLAN.md).
