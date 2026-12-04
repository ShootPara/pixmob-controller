"""Offline checks for the named Flipper palette and RGB chase installer."""
import io
import json
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import call
from unittest.mock import patch

from . import flipper, palette


class NamedLightingInstall(unittest.TestCase):
    def setUp(self):
        self.payload = (palette.OUT.parent/palette.CHASE_FILE).read_bytes()
        self.radio = flipper.Flipper()
        self.radio.storage_qualified = True

    def test_named_chase_rechecks_existing_flipper_file(self):
        self.radio.qualified = True
        with (patch.object(self.radio, "_stat", side_effect=["directory", "directory", "file"]),
              patch.object(self.radio, "_readback") as readback,
              patch.object(self.radio, "_send") as send):
            result = self.radio.stage_chase(self.payload)
        self.assertEqual(result["path"], "/ext/subghz/Ford_Field/rgb-chase.sub")
        self.assertEqual(result["sha256"], flipper.RGB_CHASE_SHA256)
        self.assertEqual(result["duration_s"], 1.6499)
        readback.assert_called_once_with(result["path"], self.payload)
        send.assert_not_called()

    def test_changed_fixture_is_rejected_before_staging(self):
        with patch.object(self.radio, "_stage_verified") as stage:
            with self.assertRaisesRegex(ValueError, "optically verified fixture"):
                self.radio.stage_chase(self.payload + b"# changed\n")
            stage.assert_not_called()

    def test_cli_full_install_preserves_every_color_and_adds_chase(self):
        color_rows = [{"name": name, "rgb": rgb} for name, rgb in palette.COLORS.items()]
        self.assertEqual(len(color_rows), 10)
        result = self.run_cli("install")
        self.assertEqual([row["path"] for row in result],
                         [f"/ext/subghz/Ford_Field/{name}.sub" for name in (*palette.COLORS, "rgb-chase", "Demo")])
        for row, color in zip(result, color_rows):
            _, expected = palette.generate(color["rgb"])
            self.assertEqual(row["sha256"], expected["sha256"])
        self.assertEqual(result[-2]["sha256"], flipper.RGB_CHASE_SHA256)
        self.assertEqual(result[-1]["duration_s"], 60)

    def test_cli_demo_only(self):
        result = self.run_cli("install-demo")
        self.assertEqual([row["path"] for row in result], ["/ext/subghz/Ford_Field/Demo.sub"])
        self.assertEqual(result[0]["duration_s"], 60)

    def test_demo_install_preserves_an_unrecognized_menu_file(self):
        with (patch.object(self.radio, "_stat", return_value="file"),
              patch.object(self.radio, "_read_file", return_value=b"my demo"),
              patch.object(self.radio, "_checked") as mutate):
            with self.assertRaises(FileExistsError):
                self.radio.install_demo()
            mutate.assert_not_called()

    def test_cli_chase_only_leaves_palette_alone(self):
        result = self.run_cli("install-chase")
        self.assertEqual([row["path"] for row in result], ["/ext/subghz/Ford_Field/rgb-chase.sub"])

    def test_known_older_demo_is_backed_up_and_replaced(self):
        previous = b"simulated older project Demo"
        real_sha256 = flipper.hashlib.sha256
        old_hash = "7a59bcd08aa0b14d41504f87f960eca2c025607a5227a9fda9a2159d6ece5108"

        def identify(payload):
            return SimpleNamespace(hexdigest=lambda: old_hash) if payload == previous else real_sha256(payload)

        def stage(_, meta, directory, filename):
            return dict(meta, path=f"{directory}/{filename}")

        uuid = SimpleNamespace(hex="backup-token")
        with (patch.object(flipper.hashlib, "sha256", side_effect=identify),
              patch.object(flipper.uuid, "uuid4", return_value=uuid),
              patch.object(self.radio, "_stat", return_value="file"),
              patch.object(self.radio, "_read_file", return_value=previous),
              patch.object(self.radio, "_stage_verified", side_effect=stage),
              patch.object(self.radio, "_checked") as mutate):
            result = self.radio.install_demo()
        target = f"{flipper.MENU_DIRECTORY}/Demo.sub"
        temp = f"{flipper.DIRECTORY}/{result['sha256']}.sub"
        self.assertEqual(mutate.call_args_list, [
            call(f'storage rename "{target}" "{flipper.DIRECTORY}/demo-backup-token.bak"'),
            call(f'storage rename "{temp}" "{target}"'),
        ])
        self.assertEqual(result["path"], target)

    def run_cli(self, command):
        def stage(payload, meta, directory, filename):
            inspected = flipper.inspect_fixture(payload, max_seconds=60 if filename=="Demo.sub" else flipper.MAX_SECONDS)
            self.assertEqual({key: meta[key] for key in inspected}, inspected)
            return dict(meta, path=f"{directory}/{filename}")

        output = io.StringIO()
        with (patch.object(palette, "Flipper") as connection,
              patch.object(palette, "build") as build,
              patch.object(self.radio, "doctor") as doctor,
              patch.object(self.radio, "_stat", return_value="missing"),
              patch.object(self.radio, "_stage_verified", side_effect=stage),
              patch.object(self.radio, "play") as play,
              redirect_stdout(output)):
            connection.return_value.__enter__.return_value = self.radio
            palette.main([command])
            doctor.assert_called_once_with(storage_only=True)
            play.assert_not_called()
            build.assert_not_called()
        return json.loads(output.getvalue())


if __name__ == "__main__":
    unittest.main()
