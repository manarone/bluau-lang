#!/usr/bin/env python3
"""Checks the interpreter loop's dispatch block: it has to fit into one 64-byte line of memory, and to keep off the stack.

  tools/check-dispatch.py [BINARY...]     default: build/bluau
  tools/check-dispatch.py -v [BINARY...]  also prints the code of each block

Every opcode goes through this block. When it crosses a 64-byte line, the same instructions take more cycles, the more so the less of
the block is in the first line: 1 to 3% with 40 bytes there, 3 to 9% with 24, 9 to 11% with 9 (measured on a Ryzen 9 7900X with
copies of three binaries that differ only in the position of the block). Any change to `Vm.run` in vm/execute.blood, in whatever arm,
can move it. It moves the arms too, which this tool doesn't look at and which matters as well. See docs/performance/interpreter.md.

A load or store on the stack in this block means that the loop has run out of registers: some arm needs too many. Builds with such a
block were 6 to 15% slower than one without, compared at the same place in memory. It is a sign, not a measure: one access alone
has also been found to cost nothing. See docs/performance/interpreter.md.

The binary needs no symbols. Each copy of the loop (there is one for each host) is found by its shape: an instruction word is loaded,
its low byte selects an entry of a table, and dozens of jumps lead back there. Which copy the command uses is found by running a
script for a moment. Only that one decides: exits 1 if its block crosses a line early or uses the stack, 0 if not, and 2 if there is
nothing to check or the copy isn't found. Only for x86-64 Linux.
"""
import bisect
import os
import re
import signal
import struct
import subprocess
import sys
import tempfile
import time

MIN_FUNCTION = 16 * 1024  # the loop is far larger
MIN_WAYS_IN = 30  # jumps to the dispatch block; other large matches have a few
LINE = 64
ENOUGH = 36  # a block that has this many bytes in its first line loses next to nothing by crossing into the second


def sections(raw):
    """Name -> (address, offset, size) of an ELF file."""
    shoff, = struct.unpack_from("<Q", raw, 40)
    size, count, names = struct.unpack_from("<HHH", raw, 58)
    rows = [struct.unpack_from("<IIQQQQ", raw, shoff + i * size) for i in range(count)]
    base = rows[names][4]
    return {raw[base + r[0]:raw.index(b"\0", base + r[0])].decode(): (r[3], r[4], r[5]) for r in rows}


def functions(raw, secs):
    """Start and end of every function, from the table for unwinding, which stripped files have too. Not every function is in it, so
    a part can hold several, and the code in front of the first one is a part of its own."""
    addr, off, _ = secs[".eh_frame_hdr"]
    if raw[off:off + 4] != b"\x01\x1b\x03\x3b":
        sys.exit("check-dispatch: unknown format of .eh_frame_hdr")
    n, = struct.unpack_from("<I", raw, off + 8)
    starts = [addr + struct.unpack_from("<i", raw, off + 12 + 8 * i)[0] for i in range(n)]
    text, _, size = secs[".text"]
    starts = sorted({text, *(s for s in starts if text <= s < text + size)})
    return list(zip(starts, starts[1:] + [text + size]))


def disassemble(path, start, end):
    out = subprocess.run(["objdump", "-d", "--no-show-raw-insn", "-M", "intel", f"--start-address={start}", f"--stop-address={end}", path],
                         capture_output=True, text=True, check=True).stdout
    rows = re.findall(r"^\s*([0-9a-f]+):\s+(\S+)[ \t]*([^\n<#]*)", out, re.M)
    return [(int(a, 16), op, args.strip()) for a, op, args in rows]


def dispatch_blocks(code):
    """The blocks that end in a jump through a table and that many jumps lead to: (start index, end index, ways in)."""
    at = [a for a, _, _ in code]
    ways = {}
    for _, op, args in code:
        if op.startswith("j") and re.fullmatch(r"[0-9a-f]+", args):
            ways[int(args, 16)] = ways.get(int(args, 16), 0) + 1
    for i, (_, op, args) in enumerate(code):
        if op != "jmp" or not re.fullmatch(r"r\w+", args):
            continue
        if not any(o == "movsxd" and "*4]" in x for _, o, x in code[max(0, i - 4):i]):
            continue
        # the head of the loop is the place shortly before the jump that most jumps lead to
        first = bisect.bisect_left(at, code[i][0] - 160)
        head = max(range(first, i + 1), key=lambda j: ways.get(at[j], 0))
        # other loops over a large match don't load a word of code and branch on its low byte
        block = code[head:i]
        words = {m[1] for _, o, x in block if o == "mov" and (m := re.match(r"(e\w\w|r\d+)d?,DWORD PTR \[r\w+\+r\w+\*4", x))}
        byte = any(o == "movzx" and re.fullmatch(r"\w+,(\wl|r\d+b)", x) for _, o, x in block)
        if ways.get(at[head], 0) >= MIN_WAYS_IN and words and byte:
            yield head, i + 1, ways[at[head]]


def running_at(path):
    """Where the command is while it interprets an endless loop: addresses as in the file, from stopping it a few times."""
    seen = []
    with tempfile.NamedTemporaryFile("w", suffix=".luau") as script:
        script.write("local n = 0\nwhile true do n = n + 1 end\n")
        script.flush()
        # `--no-codegen` is the interpreter alone; a command that doesn't know it stops at once and gets a second try without it
        for flags in (["--no-codegen"], []):
            child = subprocess.Popen([os.path.abspath(path)] + flags + [script.name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                # on a busy machine it takes a while until the script runs
                until = time.monotonic() + 10
                while len(seen) < 6 and child.poll() is None and time.monotonic() < until:
                    time.sleep(0.05)
                    child.send_signal(signal.SIGSTOP)
                    # on a busy machine that takes a while, and until then there is no address to read
                    while open(f"/proc/{child.pid}/stat").read().rsplit(")", 1)[1].split()[0] not in "TZX" and time.monotonic() < until:
                        time.sleep(0.002)
                    where = open(f"/proc/{child.pid}/syscall").read().split()
                    if where[0] == "running":
                        child.send_signal(signal.SIGCONT)
                        continue
                    pc = int(where[-1], 16)
                    for row in open(f"/proc/{child.pid}/maps"):
                        m = re.match(r"([0-9a-f]+)-([0-9a-f]+) \S+ ([0-9a-f]+) \S+ (\d+) *(\S*)", row)
                        if m and int(m[1], 16) <= pc < int(m[2], 16) and m[5] == os.path.abspath(path):
                            seen.append(pc - int(m[1], 16) + int(m[3], 16))
                    child.send_signal(signal.SIGCONT)
            except (OSError, ValueError, IndexError):
                pass
            finally:
                child.kill()
                child.wait()
            if seen:
                break
    return seen


def main():
    args = sys.argv[1:]
    verbose = "-v" in args
    paths = [a for a in args if a != "-v"] or ["build/bluau"]
    crossing = spilling = False
    for path in paths:
        try:
            raw = open(path, "rb").read()
        except OSError as e:
            sys.exit(f"check-dispatch: {e}")
        if raw[:5] != b"\x7fELF\x02" or struct.unpack_from("<H", raw, 18)[0] != 62:
            print(f"check-dispatch: {path} is no x86-64 ELF file", file=sys.stderr)
            sys.exit(2)
        found = []
        secs = sections(raw)
        shift = secs[".text"][0] - secs[".text"][1]
        now = [offset + shift for offset in running_at(path)]
        for start, end in functions(raw, secs):
            if end - start < MIN_FUNCTION:
                continue
            code = disassemble(path, start, end)
            for head, last, ways in dispatch_blocks(code):
                first, end_of_block = code[head][0], code[last][0] if last < len(code) else end
                found.append((first, end_of_block, ways, [f"    {a:x}  {op} {x}" for a, op, x in code[head:last]]))
        # a copy of the loop starts shortly before its block, and all its arms follow
        found.sort()
        votes = {}
        for pc in now:
            before = [f[0] for f in found if f[0] - 2048 <= pc <= f[0] + 65536]
            if before:
                votes[before[-1]] = votes.get(before[-1], 0) + 1
        used = {max(votes, key=votes.get)} if votes else set()
        for first, end_of_block, ways, text in found:
            lines = (end_of_block - 1) // LINE - first // LINE + 1
            stack = sum("[rbp" in row or "[rsp" in row for row in text)
            before = LINE - first % LINE
            early = lines != 1 and before < ENOUGH
            state = " and ".join([f"crosses a line after {before} bytes" + ("" if early else ", which costs little")] * (lines != 1) + [f"uses the stack {stack} times"] * (stack > 0)) or "ok"
            mark = "  <- runs" if first in used else ""
            print(f"{path}: block at {first:x}: {state} ({end_of_block - first} bytes from offset {first % LINE}, {ways} ways in){mark}")
            if verbose:
                print("\n".join(text))
            crossing = crossing or (early and first in used)
            spilling = spilling or (stack > 0 and first in used)
        if found and len(used) != 1:
            print(f"check-dispatch: NOT CHECKED: can't tell which of the loops {path} runs", file=sys.stderr)
            sys.exit(2)
        if not found:
            print(f"check-dispatch: NOT CHECKED: {path} has no dispatch block that this tool recognizes. That doesn't mean that its "
                  "layout is fine.", file=sys.stderr)
            sys.exit(2)
    if crossing:
        print("check-dispatch: the block crosses a line early, so this build is 3 to 11% slower than its code. That is luck, not somebody's "
              "change. Don't compare its cycles with those of a build without it.", file=sys.stderr)
    if spilling:
        print("check-dispatch: the dispatch uses the stack: the loop has run out of registers. That comes from the code: look at the arms of "
              "Vm.run that changed since the last build without it.", file=sys.stderr)
    sys.exit(1 if crossing or spilling else 0)


main()
