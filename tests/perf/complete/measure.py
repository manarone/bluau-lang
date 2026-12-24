#!/usr/bin/env python3
"""measure.py [PATTERN]: how long an editor waits for bluau and for upstream, in instructions, cycles and time.

Build with tests/perf/complete/build.sh. Each file is checked, and then asked about at evenly spread positions, at least ten
characters apart: completion from the checked module (plain), after typing a character (fragment), and the type under the
pointer (hover). Shows the median, the slowest hundredth and the worst request of each side, and the ratio, ours / upstream.

  --requests LIST    some of plain,fragment,hover (default all)
  --solver old       with the old solver; --mode strict in strict mode
  --positions N      requests for each file (default 300)
  --save NAME        keep the numbers in scratch/perf/complete-NAME.json
  --against NAME     show the change of our instructions and cycles since then
  --worst N          list the N requests that cost the most cycles, with their positions for main.blood's --at
  --goal R           at the end, list the medians and worst requests above R times upstream's cycles (default 0.6)
"""
import argparse
import json
import math
import os
import subprocess
import sys

REF = os.environ.get("LUAU_REF") or os.path.expanduser("~/.cache/luau-blood-ref/luau")
HERE = os.path.dirname(os.path.abspath(__file__))
GENERATED = "scratch/perf-complete"
T = REF + "/bench/tests/"
FILES = {
    "code-100": GENERATED + "/code-100.luau", "richards": T + "zefbench/richards.lua", "chess": T + "chess.lua", "code-1000": GENERATED + "/code-1000.luau",
    "regex": T + "vibemark67/regex.lua", "git": T + "vibemark67/git.lua", "code-5000": GENERATED + "/code-5000.luau", "typeset": T + "vibemark67/typeset.lua",
    "air": T + "zefbench/air.lua", "table": GENERATED + "/table.luau", "union": GENERATED + "/union.luau", "classes": GENERATED + "/classes.luau",
    "modules": GENERATED + "/modules/main.luau",
}


def run(program, request, flags, path):
    p = subprocess.run([program, request, *flags, path], capture_output=True, text=True)
    if p.returncode:
        sys.exit(f"{program} {request} {path}: status {p.returncode}\n{p.stderr[-2000:]}")
    requests, check, memory = [], None, None
    for line in p.stdout.splitlines():
        head, *numbers = line.split()
        numbers = [int(n) for n in numbers]
        if head == "check":
            check = numbers
        elif head == "memory":
            memory = numbers
        else:
            requests.append((head, *numbers))
    return {"check": check, "memory": memory, "requests": requests}


def at(values, share):
    values = sorted(values)
    return values[min(len(values) - 1, int(len(values) * share))]


def summary(result):
    out = {}
    for i, unit in ((1, "instr"), (2, "cycles"), (3, "ns")):
        values = [r[i] for r in result["requests"]]
        out[unit] = {"median": at(values, 0.5), "p99": at(values, 0.99), "worst": max(values), "sum": sum(values)}
    return out


def main():
    a = argparse.ArgumentParser(usage=__doc__)
    a.add_argument("pattern", nargs="?", default="")
    a.add_argument("--requests", default="plain,fragment,hover")
    a.add_argument("--solver")
    a.add_argument("--mode")
    a.add_argument("--positions", default="300")
    a.add_argument("--save")
    a.add_argument("--against")
    a.add_argument("--worst", type=int, default=0)
    a.add_argument("--goal", type=float, default=0.6)
    o = a.parse_args()
    subprocess.run([sys.executable, HERE + "/generate.py", GENERATED], check=True)
    flags = ["--positions=" + o.positions] + [f"--{k}={v}" for k, v in (("solver", o.solver), ("mode", o.mode)) if v]
    old = json.load(open(f"scratch/perf/complete-{o.against}.json")) if o.against else {}
    saved, ratios, above = {}, {}, []
    print(f"{'':19}{'median: M instr':>18}{'ms':>14}{'ratio':>7}{'cycles':>7} | {'worst: M instr':>16}{'ms':>15}{'ratio':>7}{'cycles':>7} | {'99%':>5}{'answers':>9} | {'MB, checked':>13}{'at the end':>12}")
    for request in o.requests.split(","):
        for name, path in FILES.items():
            if o.pattern not in name:
                continue
            ours, theirs = (run(p, request, flags, path) for p in ("build/perf-complete", "build/perf-complete-upstream"))
            u, t = summary(ours), summary(theirs)
            same = sum(x[4] == y[4] for x, y in zip(ours["requests"], theirs["requests"]))
            key = f"{request} {name}"
            saved[key] = {"summary": u, "memory": ours["memory"], "check": ours["check"]}
            line = f"{key:19}"
            for what in ("median", "worst"):
                i, j = u["instr"][what], t["instr"][what]
                line += f"{j / 1e6:8.2f} ->{i / 1e6:7.2f}{t['ns'][what] / 1e6:7.2f}->{u['ns'][what] / 1e6:5.2f}{i / max(j, 1):7.2f}{u['cycles'][what] / max(t['cycles'][what], 1):7.2f} | "
                if u["cycles"][what] > o.goal * t["cycles"][what]:
                    above.append((u["cycles"][what] / t["cycles"][what], i / max(j, 1), f"{key}, {what}"))
                for unit in ("instr", "cycles"):
                    ratios.setdefault((request, what, unit), []).append(u[unit][what] / max(t[unit][what], 1))
            line += f"{u['cycles']['p99'] / max(t['cycles']['p99'], 1):5.2f}{same:5}/{len(ours['requests'])} | {theirs['check'][3] // 1024:5}->{ours['check'][3] // 1024:4}{theirs['memory'][0] // 1024:6}->{ours['memory'][0] // 1024:4}"
            if key in old:
                b = old[key]["summary"]
                line += "   " + ", ".join(f"{what} {100 * (u['instr'][what] / b['instr'][what] - 1):+.0f}% {100 * (u['cycles'][what] / b['cycles'][what] - 1):+.0f}%" for what in ("median", "worst"))
            print(line, flush=True)
            for r in sorted(ours["requests"], key=lambda r: -r[2])[: o.worst]:
                other = next(x for x in theirs["requests"] if x[0] == r[0])
                print(f"      --at={r[0]:12} {r[1] / 1e6:8.2f} M instr {r[3] / 1e6:7.2f} ms, upstream {other[1] / 1e6:8.2f} M {other[3] / 1e6:7.2f} ms")
    for (request, what, unit), values in ratios.items():
        print(f"{request:9}{what:7} {unit:6} {math.exp(sum(math.log(v) for v in values) / len(values)):.3f}x of upstream")
    for cycles, instr, what in sorted(above, reverse=True):
        print(f"above {o.goal}: {cycles:5.2f}x cycles, {instr:5.2f}x instructions  {what}")
    if o.save:
        os.makedirs("scratch/perf", exist_ok=True)
        json.dump(saved, open(f"scratch/perf/complete-{o.save}.json", "w"))


main()
