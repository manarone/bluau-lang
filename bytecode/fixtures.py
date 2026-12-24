"""Regenerate fixtures.bin from Luau 0.751 with . tools/env.sh && python3 bytecode/fixtures.py."""

import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile


def cases(root, suite):
    source = (root / f"tests/Bytecode{suite}.test.cpp").read_text()
    pattern = r'TEST_CASE_FIXTURE\(Bytecode\w+Fixture, "(.*?)"\)\s*\{(.*?)\n\}'
    for name, body in re.findall(pattern, source, re.S):
        strings = re.findall(r'R"\((.*?)\)"', body, re.S)
        yield name, body, strings


def inputs(root):
    for name, body, strings in cases(root, "CallInliner"):
        level = 1 if "buildGraphs" in body or name == "fold_jumpxeqkb_bool_immediate_value" else 0
        yield name, strings[0], level, "DebugLuauUserDefinedClasses" in body

    for name, body, strings in cases(root, "Compiler"):
        if "checkRoundtrip" in body:
            if "getRoundtripFunctionBytecode" in body:
                strings.pop()  # expected listing after reserializing the derived class
            for i, snippet in enumerate(strings):
                for level in range(3):
                    yield f"{name}/{i}/{level}", snippet, level, "DebugLuauUserDefinedClasses" in body
        elif "buildBytecode" in body:
            level = 1 if name == "tables_strings_and_fastcall" else 0
            yield name, strings[0], level, False


def generate(root):
    with tempfile.TemporaryDirectory() as tmp, Path(__file__).with_suffix(".bin").open("wb") as out:
        path = Path(tmp) / "case.luau"
        for name, snippet, level, classes in inputs(root):
            path.write_text(snippet)
            flags = ["--fflags=DebugLuauUserDefinedClasses=true"] if classes else []
            data = subprocess.check_output([root / "build/luau-compile", "--binary", f"-O{level}", "-g1", "-t0", *flags, path])
            for field in (name.encode(), data):
                out.write(struct.pack("<I", len(field)))
                out.write(field)


if __name__ == "__main__":
    generate(Path(os.environ["LUAU_REF"]))
