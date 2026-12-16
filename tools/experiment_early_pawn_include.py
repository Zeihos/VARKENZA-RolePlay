#!/usr/bin/env python3
"""Experimental: load the real player crash module before early Server callers.

Operates only on a generated namespaced runtime. Never edits upstream/open.RP.
"""
import argparse
from pathlib import Path


def promote_player_crashes(runtime):
    root = Path(runtime)
    server = root / "gamemodes/modules/Server/Server.inc"
    modules = list((root / "gamemodes/modules/Player/SaveLoad").glob("vkmod_*_player_crashes.pwn"))
    callsites = list((root / "gamemodes/modules/Server").glob("vkmod_*_GMX.pwn"))
    if (len(modules) != 1 or len(callsites) != 1 or not server.is_file()
            or not (root / ".varkenza-generated").is_file()):
        raise ValueError("Expected generated runtime with one crash module and GMX module")
    include = b'#include "' + modules[0].relative_to(root / "gamemodes").as_posix().encode("ascii") + b'"'
    target = b'#include "' + callsites[0].relative_to(root / "gamemodes").as_posix().encode("ascii") + b'"'
    original = server.read_bytes()
    lines = original.splitlines(keepends=True)
    if sum(line.strip() == include for line in lines) == 1:
        return 0
    if any(line.strip() == include for line in lines):
        raise ValueError("Ambiguous crash include")
    places = [i for i, line in enumerate(lines) if line.strip().split(b" //")[0] == target]
    if len(places) != 1:
        raise ValueError("Expected exactly one namespaced GMX include")
    idx = places[0]
    newline = b"\r\n" if lines[idx].endswith(b"\r\n") else b"\n"
    lines.insert(idx, include + newline)
    server.write_bytes(b"".join(lines))
    return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, default=Path("build/openrp"))
    args = parser.parse_args()
    print(f"Early real player_crashes module injected: {promote_player_crashes(args.runtime)}")


if __name__ == "__main__":
    main()
