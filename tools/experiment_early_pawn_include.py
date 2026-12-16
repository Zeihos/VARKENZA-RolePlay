#!/usr/bin/env python3
"""Experiment: resolve early Pawn calls using real upstream module implementations.

Only modifies generated, namespaced runtime. Does not touch upstream/open.RP.
"""
import argparse
from pathlib import Path


def promote_player_crashes(runtime):
    root = Path(runtime)
    server = root / "gamemodes/modules/Server/Server.inc"
    crash_modules = list((root / "gamemodes/modules/Player/SaveLoad").glob("vkmod_*_player_crashes.pwn"))
    gmx_modules = list((root / "gamemodes/modules/Server").glob("vkmod_*_GMX.pwn"))
    popup_modules = list((root / "gamemodes/modules/Server").glob("vkmod_*_PopupMessage.pwn"))
    if (any(len(items) != 1 for items in (crash_modules, gmx_modules, popup_modules))
            or not server.is_file() or not (root / ".varkenza-generated").is_file()):
        raise ValueError("Expected generated runtime with unique crash, popup, and GMX modules")

    def line(path):
        return b'#include "' + path.relative_to(root / "gamemodes").as_posix().encode("ascii") + b'"'

    crash, gmx, popup = map(lambda paths: line(paths[0]), (crash_modules, gmx_modules, popup_modules))
    original = server.read_bytes()
    lines = original.splitlines(keepends=True)
    if sum(item.strip() == crash for item in lines) == 1:
        return 0
    if any(item.strip() == crash for item in lines):
        raise ValueError("Ambiguous crash include")

    positions = {target: [i for i, item in enumerate(lines) if item.strip() == target]
                 for target in (gmx, popup)}
    if any(len(indices) != 1 for indices in positions.values()):
        raise ValueError("Expected exactly one GMX and PopupMessage include")
    # PopupMessage declares MESSAGE_TYPE_SUCCESS used by player_crashes.
    # Move it before the first GMX caller, and then include the real crash code.
    popup_idx = positions[popup][0]
    popup_line = lines.pop(popup_idx)
    gmx_idx = next(i for i, item in enumerate(lines) if item.strip() == gmx)
    newline = b"\r\n" if lines[gmx_idx].endswith(b"\r\n") else b"\n"
    lines[gmx_idx:gmx_idx] = [popup_line, crash + newline]
    server.write_bytes(b"".join(lines))
    return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, default=Path("build/openrp"))
    args = parser.parse_args()
    print(f"Reordered original PopupMessage + player_crashes: {promote_player_crashes(args.runtime)}")


if __name__ == "__main__":
    main()
