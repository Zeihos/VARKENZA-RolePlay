import sys
from pathlib import Path
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from experiment_early_pawn_include import promote_player_crashes


class EarlyIncludeTests(unittest.TestCase):
    def test_real_crash_module_is_included_after_colors_before_first_caller(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / ".varkenza-generated").write_text("generated")
            base = root / "gamemodes/modules"
            crash = base / "Player/SaveLoad/vkmod_123abc_player_crashes.pwn"
            gmx = base / "Server/vkmod_456def_GMX.pwn"
            popup = base / "Server/vkmod_789abc_PopupMessage.pwn"
            for path in (crash, gmx, popup):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("public foo() {}")
            server = base / "Server/Server.inc"
            server.write_bytes(
                b'#include "modules/Server/vkmod_000000_Colors.pwn"\r\n'
                b'#include "modules/Server/vkmod_111111_GameModeInit.pwn"\r\n'
                b'#include "modules/Server/vkmod_456def_GMX.pwn"\r\n'
                b'#include "modules/Server/vkmod_789abc_PopupMessage.pwn"\r\n'
            )
            self.assertEqual(promote_player_crashes(root), 1)
            result = server.read_bytes()
            self.assertIn(
                b'#include "modules/Server/vkmod_789abc_PopupMessage.pwn"\r\n'
                b'#include "modules/Player/SaveLoad/vkmod_123abc_player_crashes.pwn"\r\n'
                b'#include "modules/Server/vkmod_456def_GMX.pwn"', result)
            self.assertEqual(promote_player_crashes(root), 0)
            self.assertEqual(server.read_bytes(), result)

    def test_missing_gmx_rejected_without_writing(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / ".varkenza-generated").write_text("generated")
            crash = root / "gamemodes/modules/Player/SaveLoad/vkmod_123abc_player_crashes.pwn"
            crash.parent.mkdir(parents=True)
            crash.write_text("real implementation")
            server = root / "gamemodes/modules/Server/Server.inc"
            server.parent.mkdir(parents=True)
            server.write_bytes(b"#include <Something>\n")
            with self.assertRaises(ValueError):
                promote_player_crashes(root)
            self.assertEqual(server.read_bytes(), b"#include <Something>\n")


if __name__ == "__main__":
    unittest.main()
