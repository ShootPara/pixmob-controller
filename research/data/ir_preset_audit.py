"""Audit the pinned PixMob Flipper IR presets without external dependencies."""

import argparse
import ast
import hashlib
import json
import re
from pathlib import Path
from urllib.request import urlopen


SOURCES = {
    "raw": {
        "url": "https://raw.githubusercontent.com/danielweidman/flipper-pixmob-ir-codes/4086afdf61d793f15bd8230ccfcde7159bb01e82/PixMob_main.ir",
        "sha256": "628c7e92227636873fff476777fe077abebc9aadde044786cf0826821c5ec8a9",
    },
    "codec": {
        "url": "https://raw.githubusercontent.com/jamesw343/PixMob_IR/2002f8b8c6689fbdb27ba6cc3601c0c6c1bbf7f7/pixmob_ir_protocol.py",
        "sha256": "dacc02c1e6d011e2da888f32e8ca49d3d84fa1f4033583beeb84a38b375089e6",
    },
}
BIT_US = 700


def checked_source(key, local_path):
    source = SOURCES[key]
    if local_path:
        data = local_path.read_bytes()
    else:
        with urlopen(source["url"], timeout=20) as response:
            data = response.read()
    actual = hashlib.sha256(data).hexdigest()
    if actual != source["sha256"]:
        raise ValueError(f"Unexpected SHA-256 for {key}: {actual}")
    return data.decode("utf-8")


def encoding_table(codec_source):
    """Read the published lookup table without importing upstream code."""
    parsed = ast.parse(codec_source)
    command = next(node for node in parsed.body if isinstance(node, ast.ClassDef) and node.name == "Command")
    for node in command.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id == "_encoding_map":
                table = ast.literal_eval(node.value)
                if len(table) != 64 or len(set(table)) != 64:
                    raise ValueError("Expected a bijective 64-value lookup table")
                return table
    raise ValueError("The lookup table is missing")


def audit_presets(raw_source, table):
    inverse = {encoded: value for value, encoded in enumerate(table)}
    records = []
    for section in re.split(r"(?m)^name: ", raw_source)[1:]:
        name, *lines = section.splitlines()
        fields = dict(line.split(": ", 1) for line in lines if ": " in line and not line.startswith("#"))
        if fields["type"] != "raw":
            raise ValueError(f"Expected raw timings for {name}")

        # Mark and space durations alternate, with a mark first. Add the seven
        # zero cells preceding the marker and restore omitted trailing zeroes.
        times = [int(word) for word in fields["data"].split()]
        cells = "".join(str(1 - (index % 2)) * round(duration / BIT_US) for index, duration in enumerate(times))
        cells = "0000000" + cells.rstrip("0")
        cells += "0" * (-len(cells) % 8)
        frame = [int(cells[index:index + 8][::-1], 2) for index in range(0, len(cells), 8)]

        encoded_payload = frame[2:]
        expected = table[(sum(encoded_payload) & 0xff) >> 2]
        all_codewords_valid = all(value in inverse for value in encoded_payload)
        packet_valid = len(frame) in (6, 9) and frame[0] == 0x80 and all_codewords_valid and frame[1] == expected
        record = {
            "name": name,
            "carrier_hz": int(fields["frequency"]),
            "duty_cycle": float(fields["duty_cycle"]),
            "encoded_frame_hex": " ".join(f"{byte:02X}" for byte in frame),
            "encoded_payload_codewords_valid": all_codewords_valid,
            "observed_checksum_hex": f"{frame[1]:02X}",
            "expected_checksum_hex": f"{expected:02X}",
            "packet_valid": packet_valid,
        }
        if name == "RED":
            record["decoded_rgb"] = [inverse[frame[index]] << 2 for index in (4, 3, 5)]
        records.append(record)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, help="Use a local copy of the pinned Flipper preset file")
    parser.add_argument("--codec", type=Path, help="Use a local copy of the pinned PixMob IR Python codec")
    parser.add_argument("--output", type=Path, help="Write JSON to this path instead of stdout")
    args = parser.parse_args()
    table = encoding_table(checked_source("codec", args.codec))
    records = audit_presets(checked_source("raw", args.raw), table)
    failed = [record["name"] for record in records if not record["packet_valid"]]
    result = {
        "inputs": SOURCES,
        "bit_cell_us": BIT_US,
        "method": "Check frame length, marker, six-to-eight-bit table membership and checksum. No hardware used.",
        "total": len(records),
        "passed": len(records) - len(failed),
        "failed": failed,
        "presets": records,
    }
    rendered = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8", newline="\n")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
