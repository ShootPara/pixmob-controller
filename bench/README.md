# Ford Field bench

## Setup on another computer

On Windows, install Python 3.11 or newer with Tcl/Tk enabled. In PowerShell, open the repository root and install the USB dependency.

```powershell
py -m pip install pyserial==3.5
py ".\PixMob Lighting Desk.pyw"
```

Connect a Flipper Zero with a data-capable USB cable and put it on the home screen. Close qFlipper or other programs using its serial port. If more than one compatible port is attached, click **Reconnect Flipper** and enter the intended port. You can also specify `--port COM12` at launch.

With a formatted microSD card inserted, install the handheld presets, chase and demo.

```powershell
py -m bench.palette install
py -m bench.palette --port COM12 install
```

The second command is for selecting a particular port. The installer saves the files under **Sub-GHz → Saved → Ford_Field**, verifies them by byte readback, and backs up the recognized older demo before upgrading it. A different existing `Demo.sub` is preserved. The Windows desk and handheld presets use the files included in the checkout.

For optical measurements, upload `firmware/PixMob_Light_Rig/PixMob_Light_Rig.ino` to an Arduino Mega 2560 using the Arduino AVR Boards core and the Adafruit APDS9960 library with Adafruit BusIO. Connect one optical rig or set `$env:PIXMOB_MEGA_PORT = 'COM23'` to select a board or compatible clone. Bench commands can likewise use `$env:PIXMOB_FLIPPER_PORT` to pick a Flipper.

For archive checks and report regeneration, fetch the pinned upstream bench sources. Install Pillow for the plots.

```powershell
py research/fetch_sources.py --bench
py -m pip install "Pillow>=10.1"
py -m bench corpus --set detroit
py -m bench report --unit FF01
```

## Set a wristband color

On the Flipper, open **Sub-GHz → Saved → Ford_Field**, choose **Demo** for the standalone 60-second show (0:32–0:38 alternates group 0 red with group 1 blue) or select a color, then press **Send**. Send **off** to turn the lights out. Each saved file includes its own 915.000 MHz setting. The Flipper can use the saved presets with USB disconnected. [Flipper RAW playback instructions](https://docs.flipper.net/zero/sub-ghz/read-raw)

With the Flipper plugged into this PC, the same controller accepts named colors or an RGB triplet. Run from the project root:

~~~powershell
python -m bench.palette send green
python -m bench.palette send yellow
python -m bench.palette send purple
python -m bench.palette send --rgb 255 80 0
python -m bench.palette send off
~~~

Use values from 0 through 255 in red, green, blue order. The encoder converts each channel to a six-bit wristband value and computes the checksum. Yellow drives red and green together. Purple drives blue and some red. The exact shade depends on the wristband LEDs and their brightness response.

To save a custom color for later, run `python -m bench.palette export --rgb 255 80 0 --out amber.sub`. Export works offline. To install the ten color/OFF presets, the RGB chase and Demo on a replacement card, connect the Flipper over USB and run `python -m bench.palette install`. Use `python -m bench.palette install-demo` to add only the one-minute show, or `python -m bench.palette install-chase` for the chase. [Demo installation receipt](../runs/ford-field/palette-install/demo-groups-20261204T145158Z.json) Select **rgb-chase** from the same handheld menu. It ends on blue. [Color installation receipt](../runs/ford-field/palette-install/receipt.json) · [Chase SD readback](../runs/ford-field/palette-install/chase-20261204T135219Z.json)

On the isolated FF02 wristband, the sensor detected the expected mixtures on all three yellow and all three purple trials. All three silent controls stayed dark, and the final OFF command returned the band to darkness. [Palette test results](../runs/ford-field/palette/20261204T125459Z-31b45d27/summary.json) · [Named presets](../output/ford-field/palette/)

## Lighting capabilities

FF01 and FF02 are the two Ford Field wristbands tested individually. The Flipper presets are red, green, blue, yellow, purple, white, orange, cyan, magenta and off.

| Capability | How it works | Evidence on the Ford Field bands |
| --- | --- | --- |
| On / off | Send a color to light the band. Send `off` to darken it. | On FF01, both OFF trials darkened a steadily lit band. It stayed red in both silent trials. [OFF test](../output/ford-field/PROTOCOL_SPEC.md#off-from-steady-red) |
| RGB color | Mix red, green and blue with 64 command levels per channel. | The sensor measured all three primaries. Yellow and purple each produced the expected mix in 3/3 FF02 trials. [Color trials](../output/ford-field/units/FF02/PROTOCOL_SPEC.md#ff02-yellow-and-purple-presets) |
| Brightness | Lower the channel values to dim a color. | FF01 red at 32/63 gave about 21% of its full-red reading. At 48/63 it gave 52%, and at 56/63 it gave 75%. For approximately half the full-red sensor signal, use `python -m bench.palette send --rgb 188 0 0`. [FF01 curve and controller inputs](../output/ford-field/PROTOCOL_SPEC.md#red-brightness-settings) |
| Steady light | Send steady red once, then leave the transmitter idle. | FF01 stayed red for at least five minutes and then accepted blue. A quick red cue also worked 7 min 3 s after the previous OFF. [Five-minute test](../runs/ford-field/idle-hold/20261204T135332Z-04cf2168/result.json) · [One-minute repeats](../runs/ford-field/20261204T132346Z-21eeb83a/persistence.json) |
| Timed pulse | Send one red pulse frame to a band prepared with OFF. | FF01 produced about 0.6 s at hold 4 or 1.05 s at hold 5. Sending 20 frames at hold 4 gave two peaks. [Pulse measurements](../output/ford-field/PROTOCOL_SPEC.md#frame-repetition-and-pulse-shape) |
| Fade in, hold, fade out | Change attack for a slower rise and release for a slower fall. | Attack 4 produced a 250–400 ms rise on FF01 and a 300–401 ms rise on FF02. Release 4 produced a 300–400 ms decay on FF01 and a 250–400 ms decay on FF02. Both hold-4 traces dipped and recovered on each band. [Side-by-side comparison](../FORD_FIELD_RESEARCH_TOOL_PLAN.md#results-and-remaining-work) |
| Alternating colors | One Flipper file sends four red–blue pairs with timing built in. | On FF01 all eight colors arrived in order twice at every tested setting from 400 down to 50 ms per color. At 200 ms every step had multiple sensor readings on both repeats. [Results and traces](../output/ford-field/PROTOCOL_SPEC.md#red-and-blue-switching-speed) |
| Twinkle, two-color flash or stored sequence | Related PixMob hardware supports randomized timing, paired flashes and playback of stored colors. | Each remains unverified on the Ford Field bands. [Related-model observations](../research/agents/RF_PROTOCOL.md) |
| Different colors by group or by LED | A group cue would select a subset of wristbands. Individual LED control would select a light within one band. | Both bands accepted group 1 twice, and groups 2–31 left each red. The tested addresses treated them alike. [FF02 screen](../runs/ford-field/direct-groups/20261204T140312Z-770d738c/summary.json) All four LEDs on FF02 visibly changed together for red, blue and OFF. Independent control of one LED remains unresolved. [Visual replay](../runs/ford-field/visual-observation/20261204T140131Z/observation.json) [Group measurements](../runs/ford-field/direct-groups/20261204T135846Z-a72e1c57/summary.json) [Frame fields](../output/ford-field/PROTOCOL_SPEC.md#frame-representation) |

## Reproduce the bench results

Run these commands from the PixMob project root on Windows with Python 3.12 and pyserial 3.5. The Mega firmware uses the Adafruit APDS9960 library and streams optical samples. Opening its port can reset it. Give one process exclusive use of each USB serial interface.

**Check idle response, steady light and group selection.** Use the calibration from the current fixture geometry and a setup record identifying the band actually in the closed box. For the idle test, supply the last completed OFF receipt from this band on the same host boot. Leave the Flipper idle from that OFF until the run. Omit `--live` to inspect either plan before sending cues.

~~~powershell
python -m bench.idle_hold --calibration $calibration --setup $setup --previous-off $lastOff --live
python -m bench.direct_groups --calibration $calibration --setup $setup --live
~~~

The first run checks for darkness, sends quick red once, watches for up to five minutes, then sends blue and OFF. The group screen starts each trial on confirmed red and asks for blue with the group field set to 0 through 31. It includes group-zero controls, a silent comparison and targeted repeats. These are ordinary color commands. The screen does not assign the band a group. [Idle and hold runner](idle_hold.py) · [Group screen](direct_groups.py)

**Offline checks and reports**

~~~powershell
python -m bench corpus --set detroit
python -m unittest bench.test_experiment
python -m bench.test_palette_light --self-test
python -m bench report --unit FF01
python -m bench report --unit FF02
python -m bench report --unit FF-GROUP
~~~

**Hardware qualification**

~~~powershell
python -m bench discover
python -m bench.flipper
python -m bench calibrate --unit FF01 --out runs/ford-field/optical-repeat-01
~~~

Discovery enumerates devices. The Flipper diagnostic additionally checks its command interface and SD card, retries a fresh serial session on failure and writes a dated transcript under runs/ford-field/flipper-qualification. Use a fresh directory for each optical calibration. The detector requires one identified wristband facing the sensor, a closed lid and fixed geometry. For a negative control use the same placement with the bracelet unpowered or removed, save that run under unit EMPTY, then restore it and record which specimen is present.

**Run a block**

~~~powershell
$plan = python -m bench plan --unit FF01 --experiment first-light
python -m bench run --plan $plan
python -m bench setup --plan $plan --present 1 --powered 1 --lid closed --geometry fixture-01 --specimen FF01
python -m bench run --plan $plan --calibration runs/ford-field/rig-qualification/calibration.json --live
python -m bench analyze --session (Split-Path $plan)
python -m bench report --unit FF01
~~~

The setup command above is an example for one powered FF01 wristband. Enter the observed counts and geometry ID. Use the same geometry ID on the unpowered/empty control only if the lid, Flipper and sensor still occupy the same positions. The initial block is exploratory, with the as-found battery state and a dark starting baseline. A reference calibration tests the instrument. A sham checks for a light transition without a cue. A powered-off or empty fixture during real playback checks for stray light coincident with Flipper activity. Record distance and operator interventions alongside the run. Keep the same state throughout each comparison. A sustained effect may require resetting the wristband before the next dark-start trial. Stop and record the intervention.

Use the original saved plan for recovery. A started trial is never transmitted twice on resume. A new plan creates a new randomization and session. After a screening hit, use the confirm experiment with the successful frequency and cue. Repeat independently after restoring the fixture. For the venue comparison use detroit-white or detroit-blue. The wake experiment is the long wake/pause/red comparator for a silent quick-red screen. Recheck the reference light and physical setup before it. The earliest optical window uses host dispatch time. Timing beyond host and USB resolution requires an independent RF marker.

Only validated lighting fixtures from the generated vector manifest are eligible for live playback. Corpus and report commands work with devices disconnected. Original equipment details and confirmation thresholds are in the [research plan](../FORD_FIELD_RESEARCH_TOOL_PLAN.md).

**Repeat a measured recipe.** The [individual](../output/ford-field/PROTOCOL_SPEC.md) and [group](../output/ford-field/units/FF-GROUP/PROTOCOL_SPEC.md) reports link the exact Flipper files. Their frequencies are in hertz. For repeated measurements with known starting state, add `--reset-dark` to plan creation. The runner applies the same finite 915 MHz OFF cue before every active or silent trial and verifies darkness before dispatch. To regenerate the supplemental direct-color and field-comparison files, use `python -m bench.colors` and `python -m bench.effects` where supported by those modules' entry points.

After individual confirmation, the `frequency` experiment compares the same red cue at 915.000, 915.100 and 915.200 MHz. The initial five-setting design is retained in the run archive. The stock Flipper refused its 914.800 MHz trial. The `effects` experiment compares full and dim red plus two hold-field values. Each uses `--reset-dark` and freezes its order before live operation. Use `python -m bench.off --help` for the complementary OFF versus silence comparison from a measured lit starting state.

### Measure red pulse timing

Run `effects` on each identified band for full versus dim red. Use `timing` for four red pulses at 915.000 MHz. Each pulse uses 20 frames at the same start times and playback length. The reference has attack 0, hold 4 and release 2. The other three pulses change only hold to 5, attack to 4, or release to 4. Random delay stays at zero. There are two active trials and one matched silent trial per recipe, with an OFF reset and a measured dark baseline before each trial.

Use the setup and acquisition procedure above, with the observed unit and geometry. Create the plan with `python -m bench plan --unit FF02 --experiment timing --reset-dark` for FF02, or substitute FF01 for the other band. After acquisition, run `python -m bench.phases --session <session-directory>` to derive optical rise, time near peak and decay from the raw samples. Retain unresolved and interrupted trials in the record.

For the comparison, report both repeats and the matched sham. Treat a phase change as resolved in this block only if the reference and variant both have two usable intervals, the matched shams are clean, and the two sets of intervals are disjoint in a consistent direction. Intervals include the sampling uncertainty. A dip and recovery can prevent a single near-peak interval from being measured. These measurements describe the combined optical response during and after repeated frames. Inferring a firmware time constant would require an experiment that also varies frame repetition.

### Frame counts, fade settings and brightness levels

Use the same plan, setup and run commands with `--reset-dark` and one of the following experiment names. The session plan records the waveform hash, trial order and observation window. Keep one powered band facing the sensor throughout a comparison.

| Experiment | Values compared | Observation |
| --- | --- | --- |
| `frame-count` | 1, 5 and 20 frames at hold 4 and 5 | Red response and any dip followed by recovery |
| `fade-map` | Attack 0, 1, 2, 4, 6 and release 1, 2, 4, 6 | Approximate 10–90% rise and 90–10% fall, with hold 5 |
| `brightness-map` | Eight red levels between 8 and 63 inclusive | Steady sensor signal relative to full red in the same block |
| `steady-minute` | Two full-red cues and one silent comparison | Sixty seconds of optical readings after playback, with no refresh |

The three sweeps use two active repeats per setting and share silent comparisons across identical nominal playback durations and OFF preparation. Run `python -m bench.sweep_analysis --session <session-directory>` to replay them. For a saved minute block use `python -m bench.persistence --session <session-directory>`. Rebuild the specimen report with `python -m bench report --unit FF01`. Rounded timings and relative brightness are practical estimates for this fixture. The raw traces retain sample bounds, dim signals, misses and interruptions.

### Alternate red and blue

The [switching files](../output/ford-field/color-switch/) alternate red and blue four times at the interval in the filename, then leave the band blue. A file at 200 ms per color gives a 400 ms red–blue cycle. Send the usual OFF command to darken the band afterward.

Use `--experiment color-switch --reset-dark` with the normal plan and acquisition commands to repeat the short benchmark. It progresses from 400 to 50 ms per color with two playbacks and one duration-matched silent comparison per speed. Each color change is timed inside the Flipper file. Run `python -m bench.switch_analysis --session <session-directory>` to replay the completed trials and `python -m bench report --unit FF01` to rebuild the table and plot.

### Play a three-color chase

The [RGB chase file](../output/ford-field/rgb-chase/rgb-chase-200ms-915000000.sub) plays red → green → blue three times at 200 ms per step and leaves the band blue. One full cycle takes 0.6 seconds. FF01 produced all nine colors in order on both trials. The sensor captured each green step three or four times. Send OFF to finish dark. To reproduce the bench check use `--experiment rgb-chase --reset-dark` and the same replay commands as above. [RGB chase evidence](../output/ford-field/PROTOCOL_SPEC.md#red-green-and-blue-chase)

