#!/usr/bin/env python3
"""measure.py [-n RUNS] [ARGS...] FOLDER...: how much work an editor's check takes compared with upstream, see main.blood.

Prints the median of each kind of step in thousands of instructions and cycles, ours / upstream, and how much memory the
rounds added. Build both halves with build.sh first."""
import os
import statistics
import subprocess
import sys


def run(command, runs):
    best = {}
    for _ in range(runs):
        steps, memory, store = {}, [], []
        for line in subprocess.run(command, capture_output=True, text=True, check=True).stdout.splitlines():
            what, *numbers = line.split()
            if what == "memory":
                memory.append(int(numbers[0]))
            elif what == "store":
                store.append([int(n) for n in numbers])
            else:
                steps.setdefault(what, []).append([int(n) for n in numbers])
        for what, rows in steps.items():
            row = [statistics.median(r[k] for r in rows) for k in range(4)]
            best[what] = [min(a, b) for a, b in zip(best.get(what, row), row)]
        best["memory"], best["store"] = memory, store
    return best


def main():
    args, runs = sys.argv[1:], 3
    if args[:1] == ["-n"]:
        runs, args = int(args[1]), args[2:]
    flags = [a for a in args if a.startswith("-")]
    build = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../build/")
    for folder in [a for a in args if not a.startswith("-")]:
        theirs, ours = (run([build + b] + flags + [folder], runs) for b in ("perf-edit-upstream", "perf-edit"))
        print("%s %s" % (os.path.basename(os.path.normpath(folder)), " ".join(flags)))
        for what in ("first", "mark", "check", "same", "sames", "marks"):
            u, o = theirs[what], ours[what]
            ratio = lambda k: o[k] / u[k] if u[k] else float("nan")
            print("  %-6s %9.0fk -> %8.0fk instructions %5.2fx, cycles %8.0fk -> %8.0fk %5.2fx   results %g, %g" % (what, u[0] / 1e3, o[0] / 1e3, ratio(0), u[1] / 1e3, o[1] / 1e3, ratio(1), u[3], o[3]))
        print("  memory %.1f MB, +%.1f in the rounds; ours %.1f MB, +%.1f" % (theirs["memory"][0] / 1024, (theirs["memory"][1] - theirs["memory"][0]) / 1024, ours["memory"][0] / 1024, (ours["memory"][1] - ours["memory"][0]) / 1024))
        print("  store %dk entries, %d%% free; after the rounds %dk, %d%% free" % tuple(x for n, free in ours["store"] for x in (n / 1000, 100 * free / n)))


main()
