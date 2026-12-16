import sys
from pathlib import Path
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from experiment_early_pawn_include import promote_player_crashes

class EarlyIncludeTests(unittest.TestCase):
    def test_early_real_module_injected_once(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / ".varkenza-generated").write_text("generated")
            module = root / "gamemodes/modules/Player/SaveLoad/vkmod_123abc_player_crashes.pwn"
            module.parent.mkdir(parents=True)
            module.write_bytes(b"bool:Player_SafeSpawned(id) { return true; }\n")
            main = root / "gamemodes/main.pwn"
            main.write_bytes(b'#include <Arrays>\r\n#include <Server>\r\n#include <Player>\r\n')
            self.assertEqual(promote_player_crashes(root), 1)
            result = main.read_bytes()
            self.assertIn(b'#include "modules/Player/SaveLoad/vkmod_123abc_player_crashes.pwn"\r\n#include <Server>', result)
            self.assertEqual(promote_player_crashes(root), 0)
            self.assertEqual(main.read_bytes(), result)

    def test_reject_missing_module_without_changes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / ".varkenza-generated").write_text("generated")
            main = root / "gamemodes/main.pwn"
            main.parent.mkdir(parents=True)
            main.write_bytes(b"#include <Server>\n")
            with self.assertRaises(ValueError):
                promote_player_crashes(root)
            self.assertEqual(main.read_bytes(), b"#include <Server>\n")

if __name__ == "__main__":
    unittest.main()
