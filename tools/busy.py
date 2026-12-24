#!/usr/bin/env python3
"""Compares builds of bluau with upstream on a busy machine, which is where users run it.

  tools/busy.py [BUILD...]        default: build/bluau. Several builds take turns with upstream in every round
Options:
  --rounds N      rounds (default 3). With fewer than 3 a median says little
  --flags FLAGS   for every build of bluau, for instance --flags=--no-codegen. Upstream always runs without flags
  --load N        starts N processes that read memory at random, for a machine that isn't busy by itself
  --save FILE     keeps every single measurement as JSON

Why: on a quiet core most of what we load comes from the caches. On a busy machine others use them too, and each load from main
memory takes hundreds of cycles, so a change can save instructions and cycles on a quiet core and still make programs slower for
users. f045c4f did that: sql took 7% fewer cycles on a quiet core and 11% more on a busy PC.

Seven programs, always the same ones, 6 runs each: regex, cdx, typeset, base64, sql, raytrace, compiler-physics. About 40 s for each
build and round. Cycles are ours / upstream's of the same round, the median of the rounds and the best round against the best.
Misses of the second level cache and loads from main memory are per 1,000 instructions of upstream, ours / upstream's (medians; only
on AMD processors since Zen 3). Single programs are good to 10%, and a build is only slower if median and best both say so.

On the shared PC: LB_MACHINE=0 lb -x 'tools/busy.py build/bluau'. Measure a build of tools/build.sh, which aligns the interpreter.
"""
import ctypes
import json
import math
import os
import platform
import random
import statistics
import struct
import subprocess
import sys

PROGRAMS = ["vibemark67/regex", "zefbench/cdx", "vibemark67/typeset", "base64", "vibemark67/sql", "vibemark67/raytrace", "vibemark67/compiler-physics"]
RUNS = 6
REF = os.environ.get("LUAU_REF") or os.path.expanduser("~/.cache/luau-blood-ref/luau")
HARDWARE, RAW = 0, 4
EVENTS = [("cycles", HARDWARE, 0), ("instructions", HARDWARE, 1)]
# l2_cache_req_stat.ic_dc_miss_in_l2, and ls_any_fills_from_sys from memory of this or another node
AMD_EVENTS = [("l2", RAW, 0x0964), ("memory", RAW, 0x4844)]


def has_amd_events():
    try:
        info = open("/proc/cpuinfo").read()
    except OSError:
        return False
    family = [int(line.split(":")[1]) for line in info.splitlines() if line.startswith("cpu family")]
    return "AuthenticAMD" in info and bool(family) and family[0] >= 25


def open_counter(kind, config, pid):
    """Counts an event of a process and its children in user space, from its next exec on."""
    disabled, inherit, exclude_kernel, exclude_hv, enable_on_exec = 1, 1 << 1, 1 << 5, 1 << 6, 1 << 12
    flags = disabled | inherit | exclude_kernel | exclude_hv | enable_on_exec
    times = 1 | 2  # how long the event was enabled and really counted
    attr = struct.pack("IIQQQQQ", kind, 128, config, 0, 0, times, flags).ljust(128, b"\0")
    number = {"x86_64": 298, "aarch64": 241}[platform.machine()]
    libc = ctypes.CDLL(None, use_errno=True)
    fd = libc.syscall(number, ctypes.c_char_p(attr), pid, -1, -1, 0)
    if fd < 0:
        sys.exit(f"busy: can't count events: {os.strerror(ctypes.get_errno())} (see /proc/sys/kernel/perf_event_paranoid)")
    return fd


def measure(command, directory, events):
    """Runs a command and returns its counts and its exit status."""
    ready, go = os.pipe()
    pid = os.fork()
    if pid == 0:
        try:
            os.close(go)
            os.read(ready, 1)
            os.chdir(directory)
            null = os.open(os.devnull, os.O_RDWR)
            for fd in (0, 1, 2):
                os.dup2(null, fd)
            os.execv(command[0], command)
        finally:
            os._exit(127)
    os.close(ready)
    fds = [open_counter(kind, config, pid) for _, kind, config in events]
    os.write(go, b"x")
    os.close(go)
    _, status = os.waitpid(pid, 0)
    counts = {}
    for (name, _, _), fd in zip(events, fds):
        value, enabled, running = struct.unpack("QQQ", os.read(fd, 24))
        counts[name] = value * enabled / running if running else 0.0
        os.close(fd)
    return counts, os.waitstatus_to_exitcode(status)


def walk_memory():
    """The load of --load: reads 256 MB in random order until it is stopped."""
    data = bytearray(256 << 20)
    size = len(data)
    while True:
        at = random.randrange(size)
        for _ in range(100000):
            at = (at * 1103515245 + 12345 + data[at]) % size


def parse(args):
    options = {"--rounds": "3", "--flags": "", "--load": "0", "--save": ""}
    builds = []
    while args:
        arg = args.pop(0)
        name, equals, value = arg.partition("=")
        if arg in ("-h", "--help"):
            sys.exit(__doc__)
        if name in options:
            if not equals and not args:
                sys.exit(f"busy: {name} needs a value")
            options[name] = value if equals else args.pop(0)
        elif arg.startswith("-"):
            sys.exit(f"busy: unknown option {arg} (see --help)")
        else:
            builds.append(arg)
    return options, builds or ["build/bluau"]


def main():
    options, builds = parse(sys.argv[1:])
    commands = {"upstream": [REF + "/build/luau"]}
    for build in builds:
        commands[build] = [os.path.abspath(build)] + options["--flags"].split()
    for command in commands.values():
        if not os.access(command[0], os.X_OK):
            sys.exit(f"busy: {command[0]} is missing")
    events = EVENTS + (AMD_EVENTS if has_amd_events() else [])
    walkers = [subprocess.Popen([sys.executable, __file__, "--walk"]) for _ in range(int(options["--load"]))]
    try:
        results = run_all(commands, events, int(options["--rounds"]))
    finally:
        for walker in walkers:
            walker.kill()
            walker.wait()
    if options["--save"]:
        with open(options["--save"], "w") as f:
            json.dump(results, f)
    show(results, builds, len(walkers))


def run_all(commands, events, rounds):
    results = {"load": [], "programs": {}}
    support = REF + "/bench/bench_support.lua"
    for program in PROGRAMS:
        path = f"{REF}/bench/tests/{program}.lua"
        directory = os.path.dirname(path)
        script = [os.path.relpath(support, directory), os.path.basename(path), "-a", "LUAU_BENCH_ONLY=x", f"LUAU_BENCH_RUNS={RUNS}"]
        counts = results["programs"][os.path.basename(program)] = {name: [] for name in commands}
        for _ in range(rounds):
            results["load"].append(os.getloadavg()[0])
            for name, command in commands.items():
                count, status = measure(command + script, directory, events)
                if status != 0:
                    sys.exit(f"busy: {name} ends with status {status} on {program}")
                counts[name].append(count)
    return results


def show(results, builds, walkers):
    load, cpus = statistics.median(results["load"]), os.cpu_count()
    print(f"load {load:.0f} on {cpus} processors" + (f", {walkers} of it from here" if walkers else ""))
    if load < cpus and not walkers:
        print("NOT BUSY: these numbers say little about a busy machine. Repeat them later or with --load", max(cpus // 2, 1))
    for build in builds:
        print(f"\n{build + ' / upstream':38}  cycles: median  best   instructions    L2 misses    main memory")
        medians, bests = [], []
        for program, counts in results["programs"].items():
            ours, theirs = counts[build], counts["upstream"]
            median = statistics.median(o["cycles"] / t["cycles"] for o, t in zip(ours, theirs))
            best = min(o["cycles"] for o in ours) / min(t["cycles"] for t in theirs)
            unit = min(t["instructions"] for t in theirs)
            instructions = min(o["instructions"] for o in ours) / unit
            medians.append(median)
            bests.append(best)
            line = f"{program:38}{median:16.2f}{best:6.2f}{instructions:15.2f}"
            for event in ("l2", "memory"):
                if event in ours[0]:
                    rate = [1000 * statistics.median(c[event] for c in side) / unit for side in (ours, theirs)]
                    line += f"   {rate[0]:5.2f} /{rate[1]:5.2f}"
            print(line)
        means = [math.exp(statistics.fmean(map(math.log, values))) for values in (medians, bests)]
        print(f"{'mean':38}{means[0]:16.2f}{means[1]:6.2f}")


if __name__ == "__main__":
    if sys.argv[1:] == ["--walk"]:
        walk_memory()
    main()
