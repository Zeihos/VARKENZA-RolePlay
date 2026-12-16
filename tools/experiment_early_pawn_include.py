#!/usr/bin/env python3
"""Stage the ORIGINAL Player_SafeSpawned getter before early Server callers.

Extracts and relocates the upstream getter and its zero-initialized state,
without replacing it with a stub. Edits only a generated VARKENZA runtime.
"""
import argparse
from pathlib import Path
import re

DEFINITION = re.compile(
    rb'(?m)^static\r?\n[ \t]*bool:SafeSpawned\[MAX_PLAYERS\];\r?\n\r?\n'
    rb'bool:Player_SafeSpawned\(playerid\)\r?\n'
    rb'\{\r?\n[ \t]*return SafeSpawned\[playerid\];\r?\n\}\r?\n'
)


def promote_player_crashes(runtime):
    root = Path(runtime)
    main = root / "gamemodes/main.pwn"
    sources = list((root / "gamemodes/modules/Player/SaveLoad").glob("vkmod_*_player_crashes.pwn"))
    marker = root / ".varkenza-generated"
    if len(sources) != 1 or not main.is_file() or not marker.is_file():
        raise ValueError("Expected one namespaced crash source inside a generated runtime")

    original = sources[0].read_bytes()
    matches = list(DEFINITION.finditer(original))
    if len(matches) != 1:
        raise ValueError("Original Player_SafeSpawned implementation changed; refuse unsafe move")
    extracted = matches[0].group(0)
    # Pawn file-local static is not visible from a different include;
    # an equivalent zero-initialized global array shares state with the
    # remaining original functions (Player_SetSafeSpawned etc.).
    relocated = re.sub(rb'^static\r?\n[ \t]*bool:', b'new bool:', extracted, count=1)
    if relocated == extracted:
        raise ValueError("Could not retain original SafeSpawned state")

    anchor = b"#include <Server>"
    main_source = main.read_bytes()
    lines = main_source.splitlines(keepends=True)
    positions = [i for i, line in enumerate(lines) if line.strip() == anchor]
    if len(positions) != 1:
        raise ValueError("Expected single Server include in prepared main.pwn")

    target = root / "gamemodes/modules/Varkenza/early_safespawn.inc"
    if target.exists():
        raise ValueError("Unexpected existing early module; prepare a clean runtime")
    newline = b"\r\n" if lines[positions[0]].endswith(b"\r\n") else b"\n"
    include = b'#include "modules/Varkenza/early_safespawn.inc"' + newline
    # Validate everything before mutating files.
    if any(line.strip() == include.strip() for line in lines):
        raise ValueError("Duplicate early SafeSpawn include")

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"// Relocated original getter; upstream unchanged.\n" + relocated)
    sources[0].write_bytes(original[:matches[0].start()] + original[matches[0].end():])
    lines.insert(positions[0], include)
    main.write_bytes(b"".join(lines))
    return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, default=Path("build/openrp"))
    args = parser.parse_args()
    print(f"Relocated original Player_SafeSpawned getter: {promote_player_crashes(args.runtime)}")


if __name__ == "__main__":
    main()
