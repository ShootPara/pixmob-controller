"""Freeze offline optical and frequency experiments from a locally qualified light cue."""
from pathlib import Path
import random

from .corpus import ROOT, ref
from .experiment import digest, read, save


def worked_body(body):
    fields = bytes(body)
    encoded = bytes(ref.SYMBOLS[v] for v in fields)
    crc = ref.checksum(encoded)
    symbols = bytes([ref.SYMBOLS[crc & 63], *encoded, ref.SYMBOLS[crc >> 6]])
    bits = ref.PREFIX + "".join(f"{b:08b}" for b in symbols)
    if ref.decode(bits) != (symbols, fields):
        raise ValueError("Candidate optical frame failed archived decoder")
    return dict(fields_hex=fields.hex(" "), symbols_hex=symbols.hex(" "), crc12=crc)


def eligible(profile, hz):
    sessions = {s["session"]: s for s in profile["sessions"]}
    for block in profile["replicated_optical_blocks"]:
        if block["requested_hz"] != hz:
            continue
        accepted = []
        for session_id in sorted(set(block["sessions"])):
            session = sessions.get(session_id)
            if not session or session["experiment"] != "confirm":
                continue
            if any(g["cue"] == block["cue"] and g["requested_hz"] == hz
                   and g.get("cue_valid") == 5 and g.get("cue_hits", 0) >= 4
                   and g.get("sham_valid") == 5 and g.get("sham_hits", 0) == 0
                   for g in session["groups"]):
                accepted.append(session_id)
        if len(accepted) >= 2:
            return block["cue"], accepted
    return None


def prepare(unit, profile_path):
    """Persist a characterization protocol. This stage performs no device I/O."""
    path = Path(profile_path)
    profile = read(path)
    if profile["unit"] != unit:
        raise ValueError("Profile unit differs from the requested specimen")
    confirmed = profile.get("specimen_confirmed_operating_hz") or []
    hz = 915000000 if 915000000 in confirmed else next(iter(confirmed),None)
    result = dict(unit=unit, source_profile_sha256=digest(path), measured_results=[],
                  stage="preregistered design", confirmed_operating_hz=hz)
    out = path.parent / "characterization-plan.json"
    ready = eligible(profile, hz) if isinstance(hz, int) and hz > 0 else None
    if ready is None:
        if hz is None and profile.get("replicated_optical_blocks"):
            why = "Replicated optical blocks exist. Qualify the specimen identity and empty-fixture control before assigning an operating frequency."
        elif hz is None:
            why = "No specimen-confirmed working frequency. Confirm a single cue and requested setting in two independent five-cue/five-sham blocks, and document specimen identity and the unpowered or empty fixture."
        else:
            why = "Supplied operating frequency lacks two independently qualifying confirmation blocks for a common cue."
        result.update(status="blocked", reason=why, registered_blocks=[])
        save(out,result)
        return result

    cue, sessions = ready
    manifest = read(ROOT / profile["fixture_manifest"])
    candidates = [v for v in manifest if Path(v["path"]).name == f"{cue}-{hz}.sub"]
    if len(candidates) != 1 or digest(ROOT/candidates[0]["path"]) != candidates[0]["sha256"]:
        raise ValueError("Confirmed reference cue missing or altered")
    result.update(status="prepared", reference=dict(cue=cue, path=candidates[0]["path"],
                  sha256=candidates[0]["sha256"], sessions=sessions))
    rng = random.Random(int(result["source_profile_sha256"][:16],16))
    blocks = []

    def register(name, levels, prediction, initial, endpoint):
        order = [level for level in levels for _ in range(5)] + ["sham"]*5
        rng.shuffle(order)
        blocks.append(dict(name=name, levels=levels, observed_start=initial, order=order,
                           prediction=prediction, primary_endpoint=endpoint))

    settings = [hz+d for d in (-200000,-100000,0,100000,200000)]
    register("frequency", settings, "Estimate successful settings and bracket a transition if present.",
             "Reproduce the confirmed cue's start state",
             "Correct transitions / five valid trials per frequency; a reliable point needs >=4 hits and zero sham hits")
    result["frequency_recipe"] = "Change only the reference file's frequency header. Recheck duration and pulse-list equality. Hold coupling and power fixed. Repeat boundary points on another day; report tested points and 100 kHz spacing."
    # These ordinary visible cues have evidence for the archived direct-color family.
    # The prefix, shared envelope/wake and gaps are taken from the confirmed red fixture.
    if cue in ("red-quick","red-wake"):
        def direct(r,g,b, hold=7):
            return worked_body([0x11,g,r,b,0,hold,0])
        result["candidate_frames"] = dict(red=direct(63,0,0), green=direct(0,63,0),
            blue=direct(0,0,63), dim_red=direct(24,0,0), off=direct(0,0,0),
            hold_500=direct(63,0,0,4), hold_1000=direct(63,0,0,5),
            red_plus_blue=direct(63,0,63))
        result["recipe"] = ("At the confirmed Hz replace only the red action frames. Keep the wake portion, "
                            "action repeat count, cell timing and inter-frame quiet periods of the confirmed "
                            "file. Decode the completed file and verify every field and gap before a bench run.")
        register("channels", ["red","green","blue"], "Each predicted primary enters its calibrated class.",
                 "Dark", "Three consecutive valid on-color samples")
        register("brightness", ["red","dim_red"], "Median lit red-channel counts for dim red are lower.",
                 "Dark", "Median plateau across trials, excluding clipped or unresolved windows")
        register("off", ["off"], "Clear returns to the calibrated dark range; lit-start shams remain lit.",
                 "Stable red established using the confirmed cue", "Three consecutive valid dark samples")
        register("hold", ["hold_500","hold_1000"], "The published hold setting 5 persists longer than 4.",
                 "Dark", "After last action frame, time to sustained dark; right-censor at 5 s")
        register("held_out_mix", ["red_plus_blue"], "Relative to red, the blue fraction rises and red stays above dark.",
                 "Dark", "Blind score of two channel changes against the established red and dark references")
    else:
        result["optical_block_status"] = "Confirm the ordinary direct red recipe before using its field map. The working venue excerpt currently supports frequency comparisons."
    result["registered_blocks"] = blocks
    result["controls"] = ["Blind scorer to randomized assignment; score from locked calibration.",
                          "Keep die orientation, interval since power-up and foil geometry fixed.",
                          "Require the observed start state before each action or matched-duration sham.",
                          "Interleave the confirmed reference before and after each block. Discard a block if it fails.",
                          "Keep all raw records, null results, independent carrier observations and missing channels."]
    save(out,result)
    return result
