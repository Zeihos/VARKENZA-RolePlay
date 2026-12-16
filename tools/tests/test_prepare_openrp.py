import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from prepare_openrp import prepare, required_env

PASSWORDS = {
    'VARKENZA_MYSQL_PASSWORD': 'example-test-mysql-secret-only',
    'VARKENZA_RCON_PASSWORD': 'example-test-rcon-secret-only',
}


class PreparationTests(unittest.TestCase):
    def fixture(self, root):
        source = Path(root) / 'upstream'
        for directory in ('gamemodes/modules/Server', 'filterscripts', 'legacy', 'Maps', 'models', 'plugins', 'scriptfiles'):
            (source / directory).mkdir(parents=True, exist_ok=True)
        (source / 'LICENSE').write_text('MIT License\n')
        (source / 'open_rp.sql').write_text('-- test database\n')
        (source / 'mysql.ini').write_text('password = 0000\n')
        (source / 'server.cfg').write_text('rcon_password 0000\n')
        (source / 'libmariadb.dll').write_bytes(b'fixture-library')
        (source / 'log-core.dll').write_bytes(b'fixture-logging')
        (source / 'gamemodes/main.pwn').write_text('#define SERVER_NAME "open.RP"\n#define WEB_URL "https://open.mp/"\n#include <rBits> // legacy\n#include <Server>\n')
        (source / 'gamemodes/modules/Server/GameModeInit.pwn').write_text('SendRconCommand("password hardcoded-legacy-secret"); // lock\n')
        crash = source / 'gamemodes/modules/Player/SaveLoad/player_crashes.pwn'
        crash.parent.mkdir(parents=True, exist_ok=True)
        crash.write_bytes(
            b'static\n\tbool:SafeSpawned[MAX_PLAYERS];\n\n'
            b'bool:Player_SafeSpawned(playerid)\n'
            b'{\n\treturn SafeSpawned[playerid];\n}\n'
            b'Player_SetSafeSpawned(playerid, bool:v) { SafeSpawned[playerid] = v; }\n'
        )

        (source / 'pawn.json').write_text(json.dumps({
            'entry': 'gamemodes/main.pwn',
            'dependencies': ['pawn-lang/samp-stdlib', 'Southclaws/samp-plugin-mapandreas'],
            'runtime': {'version': '0.3.DL', 'rcon_password': '0000'},
            'runtimes': [{'name': 'dev', 'rcon_password': '0000'}]
        }))
        return source

    def test_branded_staging_removes_unsafe_defaults(self):
        with tempfile.TemporaryDirectory() as root:
            src = self.fixture(root)
            output = Path(root) / 'runtime'
            prepare(src, output, PASSWORDS)
            self.assertIn('VARKENZA ROLEPLAY', (output / 'gamemodes/main.pwn').read_text())
            self.assertIn('varkenza-rp.com', (output / 'gamemodes/main.pwn').read_text())
            self.assertIn('#include <rbits>', (output / 'gamemodes/main.pwn').read_text())
            staged_init = list((output / 'gamemodes/modules/Server').glob('vkmod_*_GameModeInit.pwn'))
            self.assertEqual(len(staged_init), 1)
            self.assertNotIn('hardcoded-legacy-secret', staged_init[0].read_text())
            self.assertFalse((output / 'gamemodes/modules/Server/GameModeInit.pwn').exists())
            self.assertIn(b'#include "modules/Varkenza/early_safespawn.inc"', (output / 'gamemodes/main.pwn').read_bytes())
            self.assertIn(b'bool:Player_SafeSpawned(playerid)', (output / 'gamemodes/modules/Varkenza/early_safespawn.inc').read_bytes())
            config = json.loads((output / 'pawn.json').read_text())
            self.assertEqual(config['runtime']['version'], '0.3.DL')
            self.assertIn('philip1337/samp-plugin-mapandreas:v1.2.1', config['dependencies'])
            self.assertNotIn('Southclaws/samp-plugin-mapandreas', config['dependencies'])
            self.assertEqual(config['runtime']['rcon_password'], PASSWORDS['VARKENZA_RCON_PASSWORD'])
            self.assertIn(PASSWORDS['VARKENZA_MYSQL_PASSWORD'], (output / 'mysql.ini').read_text())
            self.assertFalse((output / 'server.cfg').exists())
            self.assertEqual((output / 'libmariadb.dll').read_bytes(), b'fixture-library')
            self.assertEqual((output / 'log-core.dll').read_bytes(), b'fixture-logging')
            self.assertEqual((src / 'gamemodes/main.pwn').read_text().splitlines()[0], '#define SERVER_NAME "open.RP"')
            with self.assertRaises(ValueError):
                prepare(src, output, PASSWORDS)
            prepare(src, output, PASSWORDS, replace=True)

    def test_legacy_cp1251_comments_and_crlf_survive_branding(self):
        with tempfile.TemporaryDirectory() as root:
            src = self.fixture(root)
            main = src / 'gamemodes/main.pwn'
            init = src / 'gamemodes/modules/Server/GameModeInit.pwn'
            comment = '// Привет из старого мода'.encode('cp1251')
            main.write_bytes(
                b'#define SERVER_NAME "open.RP"\r\n'
                + comment + b'\r\n'
                + b'#define WEB_URL "https://open.mp/"\r\n'
                + b'#include <rBits> // legacy\r\n'
                + b'#include <Server>\r\n'
            )
            init.write_bytes(
                comment + b'\r\n'
                + b'    SendRconCommand("password oldsecret"); // old\r\n'
            )
            output = Path(root) / 'runtime'
            prepare(src, output, PASSWORDS)
            main_bytes = (output / 'gamemodes/main.pwn').read_bytes()
            staged_init = next((output / 'gamemodes/modules/Server').glob('vkmod_*_GameModeInit.pwn')).read_bytes()
            self.assertIn(comment + b'\r\n', main_bytes)
            self.assertIn(comment + b'\r\n', staged_init)
            self.assertNotIn(b'\xef\xbf\xbd', main_bytes + staged_init)
            self.assertIn(b'#define SERVER_NAME "VARKENZA ROLEPLAY"\r\n', main_bytes)
            self.assertIn(b'#include <rbits>\r\n', main_bytes)
            self.assertNotIn(b'oldsecret', staged_init)
            self.assertEqual(main.read_bytes().splitlines()[1], comment)

    def test_failed_replacement_preserves_previous_runtime(self):
        with tempfile.TemporaryDirectory() as root:
            src = self.fixture(root)
            output = Path(root) / 'runtime'
            prepare(src, output, PASSWORDS)
            old_main = (output / 'gamemodes/main.pwn').read_bytes()
            old_mysql = (output / 'mysql.ini').read_bytes()
            old_manifest = (output / 'pawn.json').read_bytes()
            # An upstream change that fails branding should not delete the
            # last working runtime, nor expose a half-written destination.
            (src / 'gamemodes/main.pwn').write_text('#define SERVER_NAME "unknown"\\n')
            with self.assertRaises(ValueError):
                prepare(src, output, PASSWORDS, replace=True)
            self.assertEqual((output / 'gamemodes/main.pwn').read_bytes(), old_main)
            self.assertEqual((output / 'mysql.ini').read_bytes(), old_mysql)
            self.assertEqual((output / 'pawn.json').read_bytes(), old_manifest)
            self.assertEqual(list(Path(root).glob('.varkenza-stage-*')), [])

    def test_failed_first_staging_leaves_no_runtime(self):
        with tempfile.TemporaryDirectory() as root:
            src = self.fixture(root)
            output = Path(root) / 'runtime'
            (src / 'gamemodes/main.pwn').write_text('invalid upstream file\\n')
            with self.assertRaises(ValueError):
                prepare(src, output, PASSWORDS)
            self.assertFalse(output.exists())
            self.assertEqual(list(Path(root).glob('.varkenza-stage-*')), [])

    def test_reject_unsafe_credentials_and_destinations(self):
        with self.assertRaises(ValueError):
            required_env({'VARKENZA_MYSQL_PASSWORD': '0000', 'VARKENZA_RCON_PASSWORD': '1234567890123456'})
        with self.assertRaises(ValueError):
            required_env({'VARKENZA_MYSQL_PASSWORD': 'some-secret', 'VARKENZA_RCON_PASSWORD': 'short'})
        with tempfile.TemporaryDirectory() as root:
            src = self.fixture(root)
            with self.assertRaises(ValueError):
                prepare(src, src / 'runtime', PASSWORDS)


if __name__ == '__main__':
    unittest.main()
