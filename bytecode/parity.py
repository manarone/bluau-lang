"""Run with . tools/env.sh && python3 bytecode/parity.py from the workspace root."""

import itertools
import os
from pathlib import Path
import struct
import subprocess
import tempfile


def listing(raw):
    # Remarks are compiler-only annotations, never part of the wire format.
    return b"\n".join(line for line in raw.split(b"\n") if not line.startswith(b"REMARK "))


def oracle(root, directory):
    files = sorted(p for p in root.rglob("*.lua*")
                   if p.suffix in (".lua", ".luau") and root / "build" not in p.parents and p.is_file())
    for o, g, t in itertools.product(range(3), range(3), range(2)):
        flags = [f"-O{o}", f"-g{g}", f"-t{t}"]
        errors = []
        with (directory / f"{o}{g}{t}").open("wb") as batch:
            for path in files:
                def compile_mode(mode):
                    return subprocess.run([root / "build/luau-compile", mode, *flags, path.name],
                                          cwd=path.parent, capture_output=True)

                binary = compile_mode("--binary")
                text = compile_mode("--text")
                if binary.returncode or text.returncode:
                    # The CLI reports source errors to stderr and emits no bytecode.
                    if (binary.returncode != 1 or text.returncode != 1 or binary.stdout or text.stdout
                            or binary.stderr != text.stderr or not binary.stderr):
                        raise RuntimeError((path, binary, text))
                    errors.append(str(path.relative_to(root)))
                    continue
                source = path.read_bytes()
                if len(source) > 2 and source.startswith(b"#!"):
                    source = source[source.find(b"\n"):] if b"\n" in source else b""
                for data in (os.fsencode(path.relative_to(root)), source, binary.stdout, listing(text.stdout)):
                    batch.write(struct.pack("<I", len(data)))
                    batch.write(data)
        print(*flags, f"{len(files) - len(errors)} modules, {len(errors)} source errors", flush=True)


def field(stream):
    size = stream.read(1)
    if not size:
        return None
    length = size[0] & 127
    shift = 7
    while size[0] >= 128:
        size = stream.read(1)
        length |= (size[0] & 127) << shift
        shift += 7
    return stream.read(length)


def compare(directory):
    root = Path(os.environ["LUAU_REF"])
    for retry in directory.glob("*.retry"):
        retry.unlink()
    subprocess.run(["blood", "test", "bytecode/reader_tests.blood", "--timeout", "600", "--show-output"],
                   check=True, env={**os.environ, "LUAU_BYTECODE_CORPUS": str(directory), "LUAU_BYTECODE_RETRY": "1"})

    # As in tools/parity.sh, distinguish nondeterministic upstream output.
    retried = 0
    for retry in sorted(directory.glob("*.retry")):
        o, g, t = retry.stem
        with retry.open("rb") as stream:
            while (name := field(stream)) is not None:
                path = root / os.fsdecode(name)
                first, actual = field(stream), field(stream)
                retried += 1
                answers = {first}
                for _ in range(256):
                    data = subprocess.check_output([root / "build/luau-compile", "--text", f"-O{o}",
                                                    f"-g{g}", f"-t{t}", path.name], cwd=path.parent)
                    answers.add(listing(data))
                    if actual in answers:
                        break
                if actual not in answers:
                    raise AssertionError(f"text mismatch {retry.stem} {path}, {len(answers)} distinct upstream listings")
    print(f"{retried} text matches required retries for nondeterministic upstream ordering")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        oracle(Path(os.environ["LUAU_REF"]), Path(tmp))
        compare(Path(tmp))
