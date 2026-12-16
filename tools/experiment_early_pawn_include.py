#!/usr/bin/env python3
"""Experimental: include real upstream player crash module before Server calls.

Edits ONLY a generated, namespaced runtime, not the original Git submodule.
"""
import argparse
from pathlib import Path

def promote_player_crashes(runtime):
    root = Path(runtime)
    main = root / "gamemodes/main.pwn"
    matches = list((root / "gamemodes/modules/Player/SaveLoad").glob("vkmod_*_player_crashes.pwn"))
    if len(matches) != 1 or not main.is_file() or not (root / ".varkenza-generated").is_file():
        raise ValueError("Expected one namespaced player_crashes.pwn in a generated runtime")
    relative = matches[0].relative_to(main.parent).as_posix()
    include = f'#include "{relative}"'.encode("ascii")
    original = main.read_bytes()
    lines = original.splitlines(keepends=True)
    if sum(line.strip() == include for line in lines) == 1:
        return 0
    if any(line.strip() == include for line in lines):
        raise ValueError("Ambiguous existing early include")
    positions = [i for i, line in enumerate(lines) if line.strip() == b"#include <Server>"]
    if len(positions) != 1:
        raise ValueError("Expected exactly one Server include; upstream layout changed")
    idx = positions[0]
    newline = b"\r\n" if lines[idx].endswith(b"\r\n") else b"\n"
    lines.insert(idx, include + newline)
    main.write_bytes(b"".join(lines))
    return 1

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, default=Path("build/openrp"))
    args = parser.parse_args()
    print(f"Early real player_crashes module injected: {promote_player_crashes(args.runtime)}")

if __name__ == "__main__":
    main()
