"""Run one file at a time with exactly the cwd and argv conventions of parity.sh."""
import json
import os
from contextlib import ExitStack
from pathlib import Path
import re
import subprocess
import sys


def run(ref, path, solver, strict):
    command = [ref / "build/luau-analyze", f"--solver={solver}"]
    if strict:
        command.append("--mode=strict")
    p = subprocess.run([*command, path.name], cwd=path.parent, stdin=subprocess.DEVNULL,
                       capture_output=True, timeout=60)
    if p.returncode < 0:
        raise RuntimeError(f"{path}: signal {-p.returncode}")
    # Latin-1 maps each byte to a distinct codepoint in the intermediate file.
    return [p.returncode, p.stdout.decode("latin1"), p.stderr.decode("latin1")]


def record(output):
    ref = Path(os.environ["LUAU_REF"]).resolve()
    paths = sorted(path for path in ref.rglob("*.lua*") if path.is_file()
                   and path.suffix in (".lua", ".luau") and (ref / "build") not in path.parents)
    if not paths:
        raise RuntimeError("No corpus files")
    with output.open("w") as out:
        for path in paths:
            row = [path.relative_to(ref).as_posix()]
            for solver in ("new", "old"):
                for strict in (False, True):
                    row.append(run(ref, path, solver, strict))
            print(json.dumps(row, separators=(",", ":")), file=out)
    print(f"Recorded {len(paths)} files in four configurations")


def unpack(stream, messages, root):
    """Expand a non-null stdout or stderr stream to its original bytes."""
    result = bytearray()
    for line in stream:
        if isinstance(line, list):
            path, row, col, message = line
            prefix = messages[path].replace("$LUAU_REF", root)
            result.extend(f"{prefix}({row},{col}): ".encode())
        else:
            message = line
        text = messages[message]
        body = text.encode() if isinstance(text, str) else bytes.fromhex(text["hex"])
        result.extend(body.replace(b"$LUAU_REF", os.fsencode(root)))
    return bytes(result)


def pack_corpus(work, out, ref):
    # Keep intermittent differences marked even when the three runs happen to
    # agree. Clear this evidence when moving to a different upstream version.
    known = set(Path(__file__).with_name("unstable.txt").read_text().splitlines())
    messages = []
    indices = {}

    def intern(s):
        # Paths can occur inside the message too, e.g. cyclic dependencies.
        s = s.replace(os.fsencode(ref), b"$LUAU_REF")
        if s not in indices:
            indices[s] = len(messages)
            try:
                messages.append(s.decode())
            except UnicodeDecodeError:
                messages.append({"hex": s.hex()})
        return indices[s]

    def stream(text):
        items = []
        raw = text.encode("latin1")
        for s in raw.splitlines(keepends=True):
            match = re.fullmatch(rb"([^\n]+?)\((\d+),(\d+)\): (.*)", s, re.S)
            if match:
                path, row, col, msg = match.groups()
                items.append([intern(path), int(row), int(col), intern(msg)])
            else:
                items.append(intern(s))
        assert unpack(items, messages, str(ref)) == raw
        return items

    unstable = set()
    with ExitStack() as stack:
        runs = [stack.enter_context((work / f"cli.{i}").open()) for i in (1, 2, 3)]
        dest = stack.enter_context((out / "analyze.jsonl").open("w"))
        count = 0
        for lines in zip(*runs, strict=True):
            rows = list(map(json.loads, lines))
            name = rows[0][0]
            assert all(len(r) == 5 and r[0] == name for r in rows)
            row = [name]
            for i in range(1, 5):
                status, stdout, stderr = rows[0][i]
                if any(r[i][:2] != [status, stdout] for r in rows):
                    raise RuntimeError(f"Unstable exit or stdout: {name} configuration {i}")
                tag = f"{i} {name}"
                if tag in known or any(r[i][2] != stderr for r in rows):
                    unstable.add(tag)
                    row.append([status, stream(stdout), None])
                else:
                    row.append([status, stream(stdout), stream(stderr)])
            print(json.dumps(row, separators=(",", ":")), file=dest)
            count += 1

    with (out / "messages.jsonl").open("w") as f:
        for message in messages:
            print(json.dumps(message, ensure_ascii=False), file=f)
    (work / "unstable.txt").write_text("".join(s + "\n" for s in sorted(unstable)))
    if unstable != known:
        print("Updated evidence in scratch/gold/unstable.txt", sorted(unstable ^ known))
    return count, len(unstable)


if __name__ == "__main__":
    record(Path(sys.argv[1]))
