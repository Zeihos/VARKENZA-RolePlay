import sys
from pathlib import Path
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from experiment_early_pawn_include import promote_player_crashes


class EarlyIncludeTests(unittest.TestCase):
    def fixture(self, root):
        root = Path(root)
        (root / ".varkenza-generated").write_text("generated")
        crash = root / "gamemodes/modules/Player/SaveLoad/vkmod_test_player_crashes.pwn"
        crash.parent.mkdir(parents=True)
        crash.write_bytes(
            b'#include <YSI_Coding\\y_hooks>\r\n\r\n'
            b'static\r\n\tbool:SafeSpawned[MAX_PLAYERS];\r\n\r\n'
            b'bool:Player_SafeSpawned(playerid)\r\n'
            b'{\r\n\treturn SafeSpawned[playerid];\r\n}\r\n\r\n'
            b'Player_SetSafeSpawned(playerid, bool:v) { SafeSpawned[playerid] = v; }\r\n'
        )
        main = root / "gamemodes/main.pwn"
        main.write_bytes(b'#include <Arrays>\r\n#include <Server>\r\n#include <Player>\r\n')
        return main, crash

    def test_extract_only_original_getter_and_share_state(self):
        with tempfile.TemporaryDirectory() as temporary:
            main, crash = self.fixture(temporary)
            root = Path(temporary)
            self.assertEqual(promote_player_crashes(root), 1)
            early = root / "gamemodes/modules/Varkenza/early_safespawn.inc"
            self.assertIn(b'new bool:SafeSpawned[MAX_PLAYERS];', early.read_bytes())
            self.assertIn(b'bool:Player_SafeSpawned(playerid)', early.read_bytes())
            self.assertIn(b'return SafeSpawned[playerid];', early.read_bytes())
            self.assertNotIn(b'bool:Player_SafeSpawned(playerid)', crash.read_bytes())
            self.assertIn(b'Player_SetSafeSpawned(playerid, bool:v)', crash.read_bytes())
            self.assertIn(
                b'#include "modules/Varkenza/early_safespawn.inc"\r\n#include <Server>',
                main.read_bytes(),
            )
            with self.assertRaises(ValueError):
                promote_player_crashes(root)

    def test_changed_upstream_signature_refuses_mutation(self):
        with tempfile.TemporaryDirectory() as temporary:
            main, crash = self.fixture(temporary)
            initial_main, initial_crash = main.read_bytes(), crash.read_bytes()
            crash.write_bytes(initial_crash.replace(b'bool:SafeSpawned', b'bool:Changed'))
            with self.assertRaisesRegex(ValueError, "implementation changed"):
                promote_player_crashes(temporary)
            self.assertEqual(main.read_bytes(), initial_main)
            self.assertFalse((Path(temporary) / "gamemodes/modules/Varkenza/early_safespawn.inc").exists())


if __name__ == "__main__":
    unittest.main()
