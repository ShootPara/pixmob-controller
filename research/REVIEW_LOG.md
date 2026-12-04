# Supervisor review and corrections

Review date: 2026-11-28. The supervisor read all three specialist drafts, source registers and search logs, checked pivotal primary material, issued corrections, and requested a final cross-report audit from the community researcher. External sources were not edited; misleading or outdated claims are qualified in this knowledge base.

## Corrections and acceptance decisions

| Claim or risk | Review action | Final treatment |
|---|---|---|
| Issue titled Shakira Americas contains a successful experiment | Reopened #59 and its comments directly | The successful RFM95 test belongs to a European respondent; opening Americas unit requested help |
| Same complete target model as the public post | Compared the local label and source identification | Local `009A-AA-1-1` versus public `009A-AA-1-2`; related board, different full SKU |
| Attached Tourmaline generator identifies tested hardware | Reopened issue #2 and compared its body to its attachment | Personal hardware table says V0.5.2 / `008A`; code docstring's V0.5.0 / `009A` is conflicting metadata |
| Every generated one-press color was physically tested | Checked #2's test matrix and limitations | Twenty quick files tested; only a subset of combined wake/color cases tested |
| Crystal ×35 gives exact universal RF frequency | Read receiver tables and sueppchen issue #10; compared US CEMENT report | 915 MHz nominal and 915.327/915.33 candidate retained separately; neither measured here |
| 914.6 MHz arithmetic applies to this crystal | Corrected community draft | Source used conflicting `26.1322`; target record says `26.1522`. No transfer of that calculated frequency |
| 922 MHz success implies this Tourmaline uses 922 MHz | Checked #10 hardware and experiment limits | Different 27.138266 MHz CEMENT unit, one high-band setpoint, limited distance trials |
| Unknown CRC-16 is required for Guus's saved pulses | Asked RF specialist to compare actual arrays against established codec | All 17 inspected named arrays fit the known CRC-12; malformed symbol interpretation explains part of the earlier confusion |
| That checksum result proves arbitrary new colors work on Guus's hardware | Cross-report auditor challenged the overclaim | Structurally correct new frames can be generated; their acceptance on that sample was not retested |
| Recovered receiver DATA is a recovered RF carrier | Cross-report auditor corrected physical terminology | DATA carries a demodulated OOK envelope, not the RF carrier |
| A single valid packet under a 433.92 MHz file header proves that operating band | Requested explicit ambiguity | Header metadata/detection is not a carrier measurement; original replay notes did not report functional non-915 replay |
| Guus's arrays were original captures of Waveband 4 gen2 | Compared source lineage and audit | They overlap older captures; replay target and recording origin are separate |
| SDA/SCL ACK proves LED driver/register map | Reviewed reported all-FF reads and failed writes | Unresolved wired interface; no transplant of 5 V/series-resistor probing advice to local hardware |
| Nyquest dump successes encompass every protocol-tested model | Cross-report auditor checked dumper's hardware list | PALM/VIC successful dump examples distinguished from broader AURORA/NOVA protocol coverage |
| Infrared MCU tooling applies to unmarked RF U2 | Requested explicit scope | ABOV replacement firmware and Nyquest read methods remain generation-specific; no local flash procedure inferred |
| Two group descriptions contradict | Requested comparison of actual scope | Group-0 broadcast and a port lacking group-write support are compatible descriptions, not evidence of a contradiction |
| Pixxy source link appeared malformed | Agent checked branch/contents metadata | Correct directory is `tree/src/src`; repository actually has a branch called `src` |
| Spanish IR advice extends to Shakira's RF wristband | Compared the secondary story to manufacturer product evidence | Unsupported cross-product extrapolation flagged |
| A badge failure must mean factory lockout | Checked positive/negative reports and model details | Cause remains unresolved; “uninitialized” history is an owner's hypothesis |
| Download count or fork count equals successful projects | Separated inventories, snapshots and reviewed evidence | Four name-collision candidates excluded; 127 forks remain metadata-only leads |

## Primary sources independently reopened by the supervisor

- [Tourmaline #59 and comments](https://github.com/danielweidman/pixmob-ir-reverse-engineering/issues/59): receiver experiment, RFM95 payload, regional scope.
- [Tourmaline support #2](https://github.com/weeknds/pixmob-wave2-flipper-zero/issues/2): model table, unsuccessful immediate commands, successful pause, quick/combined testing limits.
- [CEMENT frequency #10](https://github.com/sueppchen/PixMob_waveband/issues/10): separate crystal, 922.36 MHz positive, single-setpoint/distance limitations and crystal-offset inference.
- [HopeRF datasheet](https://www.hoperf.com/uploads/CMT2210LH_Datasheet_EN-V0.7-250915_1757984208.pdf): receiver table explicitly distinguishes 240 kHz high-band defaults from the 330 kHz 433.92 MHz default; nominal crystal-frequency mapping.
- Local snapshots of Guus, ESPHome, recent studio, C3/C6 ports, Finnish goal lights, and the primary manufacturer/patent/reference material cited elsewhere.

## Verification record

The supervisor inspected both passive checkers before execution. They parse lookup tables as literals rather than executing the upstream transmitter programs. The RF checker reads only local files. IR can use retained local inputs with hash verification.

- **RF supervisor rerun passed, exit 0.** [Output](data/supervisor-rf-verification.txt). All 104 archived input hashes matched. All 16 edited US single-frame files and 17 named Guus arrays decoded under the stated trailing-idle rules. The 65,536-row dataset reproduced 63,917 marked-valid CRC matches and 1,619 marked-invalid mismatches. All 41 generated Tourmaline files passed structural checks. Original venue scans reproduced the documented frame/body counts.
- **IR supervisor rerun passed.** [Output](data/supervisor-ir-verification.json) exactly matched the specialist's saved results using local hash-checked inputs: 84 presets, 80 structurally valid and the four specified checksum mismatches. The individual mismatches are research findings, not an unsuccessful audit run.
- **Document/package validation:** [validation-results.json](data/validation-results.json) records JSON parsing, required source fields, unique IDs within source registers, snapshot hashes and local link checks for authored dossier files. Upstream README relative links are intentionally outside that local-link check because only partial repository snapshots are retained.

No hardware response is implied by any of these checks. No physical control, firmware read/write or transmitter execution occurred during this research task. Existing teardown and instrument-plan files were preserved.

The first package-validation run correctly noted that its own linked results file did not exist yet; that run created it. The final run checked the completed package and passed. This was a document-artifact ordering issue, not a missing external source or protocol failure.
