#!/usr/bin/env python3
"""Cycles of several builds of bluau on whole programs, interpreted, against the first build given.

    tests/perf/loops/cycles.py BUILD BUILD...        ROUNDS=12, PROGRAMS='sha256 chess ..' and FLAGS=--no-codegen are the defaults

In each round every build runs once, in changing order, and only runs of the same round are compared. Prints the median of these ratios and in
brackets its spread: how far the middle half of the rounds lies from it. On a machine with other work the least cycles of several runs
are no measure: it wins who catches a quiet moment. One build was 22% apart from itself like that.

Give a copy of the first build as well: how far that is from 0 shows what the numbers next to it are worth. On a busy machine it was up to
4% for one program and 1% for the mean of five. Needs `measure` on the PATH.
"""
import glob
import math
import os
import statistics
import subprocess
import sys

PROGRAMS = ("matrixmult heapsort fannkuch-redux scimark zef binary-trees 3d-raytrace sha256 spectral-norm n-body pcmmix chess life "
            "crypto-aes controlflow-recursive base64")


def main():
    builds = sys.argv[1:]
    if len(builds) < 2 or builds[0].startswith("-"):
        sys.exit(__doc__)
    root = os.environ["LUAU_REF"] + "/bench/tests/"
    rounds = int(os.environ.get("ROUNDS", "12"))
    flags = os.environ.get("FLAGS", "--no-codegen").split()
    logs = [0.0] * len(builds)
    names = os.environ.get("PROGRAMS", PROGRAMS).split()
    print(f"{'':24}" + "".join(f"{os.path.basename(b):>22}" for b in builds[1:]))
    for name in names:
        found = glob.glob(f"{root}{name}.lua") + glob.glob(f"{root}*/{name}.lua")
        if not found:
            sys.exit(f"cycles: no program {name}")
        ratios = [[] for _ in builds]
        for r in range(rounds):
            cycles = [0.0] * len(builds)
            for j in range(len(builds)):
                i = (r + j) % len(builds)
                out = subprocess.run(["measure", "-n", "1", builds[i], *flags, found[0]], capture_output=True, text=True).stdout.split()
                cycles[i] = float(out[1])
            for i in range(len(builds)):
                ratios[i].append(cycles[i] / cycles[0])
        line = f"  {name:22}"
        for i in range(1, len(builds)):
            low, mid, high = statistics.quantiles(ratios[i], n=4)
            logs[i] += math.log(mid)
            line += f"{100 * (mid - 1):+9.1f}% (±{50 * (high - low):4.1f}%)  "
        print(line, flush=True)
    print(f"  {'mean of ' + str(len(names)):22}" + "".join(f"{100 * (math.exp(x / len(names)) - 1):+9.1f}%            " for x in logs[1:]))


main()
