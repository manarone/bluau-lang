#!/usr/bin/env python3
"""Differential fuzzing of bluau against upstream's Luau. See README.md."""
import argparse
import collections
import hashlib
import json
import multiprocessing
import os
import random
import re
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import time

import broken
import calls
import chaos
import copies
import crowds
import events
import fields
import frames
import grammar
import grids
import hot
import loops
import inferred
import missing
import mutate
import numeric
import orders
import pools
import projects
import runtime
import scenarios
import small
import sorts
import switches
import tables
import texts
import typed
import unused
import typefuns
from reduce import reduce_source

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
REF = os.path.join(os.environ.get("LUAU_REF", os.path.expanduser("~/.cache/luau-blood-ref/luau")), "build")
OURS = os.path.abspath(os.environ.get("BLUAU_BUILD", os.path.join(ROOT, "build")))
GIB = 1 << 30

Result = collections.namedtuple("Result", "status out err cpu rss")


# -- the programs --

ALL_ONES = re.compile(rb"0[xX][0_]*(?:[fF]_*){16}(?![0-9a-fA-F_])|0[bB][0_]*(?:1_*){64}(?![01_])")


class Sources:
    def __init__(self):
        self.all = None
        self.small = None

    def corpus(self, run):
        if self.all is None:
            self.all = mutate.corpus(os.path.dirname(REF))
            # what a mutation turns into an endless or a long run
            self.small = [s for s in self.all if not s[0].startswith("bench/") and len(s[1]) < 30000]
        return self.small if run else self.all

    def make(self, kind, seed, index, run=False, size=40000):
        """Program number `index` of a seed. It depends on nothing else."""
        # docs/differences.md: whether upstream warns about 2^64 - 1 depends on errno
        return ALL_ONES.sub(b"0x7fffffffffffffff", self.generate(kind, seed, index, run, size))

    def generate(self, kind, seed, index, run, size):
        rng = random.Random("%s/%s/%d" % (seed, kind, index))
        if kind == "grammar":
            return grammar.program(rng)
        if kind == "typed":
            return typed.program(rng)
        if kind == "typefuns":
            return typefuns.program(rng)
        if kind == "inferred":
            return inferred.program(rng)
        if kind == "runtime":
            return runtime.program(rng)
        if kind == "broken":
            return broken.program(rng)
        if kind == "missing":
            return missing.program(rng)
        if kind == "sorts":
            return sorts.program(rng)
        if kind == "tables":
            return tables.program(rng)
        if kind == "calls":
            return calls.program(rng)
        if kind == "fields":
            return fields.program(rng)
        if kind == "frames":
            return frames.program(rng)
        if kind == "events":
            return events.program(rng)
        if kind == "texts":
            return texts.program(rng)
        if kind == "numeric":
            return numeric.program(rng)
        if kind == "orders":
            return orders.program(rng)
        if kind == "unused":
            return unused.program(rng)
        if kind == "small":
            return small.program(rng)
        if kind == "grids":
            return grids.program(rng)
        if kind == "copies":
            return copies.program(rng)
        if kind == "pools":
            return pools.program(rng)
        if kind == "crowds":
            return crowds.program(rng)
        if kind == "switches":
            return switches.program(rng)
        if kind == "hot":
            return hot.program(rng)
        if kind == "loops":
            return loops.program(rng)
        if kind == "chaos":
            return chaos.program(rng)
        if kind == "scenario":
            return scenarios.program(rng)
        if kind == "nested":
            return mutate.nested(rng)
        if kind == "project":
            return projects.program(rng)
        pool = self.corpus(run)
        if kind == "corpus":
            return pool[index % len(pool)][1]

        def other():
            return rng.choice(pool)[1]
        if kind == "mutant":
            return mutate.mutate(rng, other(), other, size)
        if kind == "broken-project":
            return mutate.mutate(rng, projects.program(rng), lambda: projects.program(rng), size)
        if kind == "mixed":  # mutations of generated programs
            base = rng.choice([grammar, typed, inferred, runtime, chaos, scenarios, hot, frames, calls, fields, switches, crowds, pools, copies, small, orders, unused, grids]).program(rng)
            return mutate.mutate(rng, base, other, size)
        raise SystemExit("fuzz: unknown source " + kind)


SOURCES = Sources()

# -- the commands --

COMPILE = ["-O%d -g%d -t%d" % (o, g, t) for o in range(3) for g in range(3) for t in range(2)]
ANALYZE = ["--solver=%s%s%s" % (s, m, a) for a in ("", " --annotate") for s in ("new", "old") for m in ("", " --mode=strict")]


class Mode:
    """How to run both sides. A variant is a string of flags."""

    def __init__(self, ref, ours, variants, batch, sources, run=False, env=None, cpu=10, size=40000, folder=False):
        self.folder = folder  # a program is a folder of files, see projects.py
        self.ref, self.ours, self.variants, self.batch = ref, ours, variants, batch
        self.sources, self.run, self.env, self.cpu, self.size = sources.split(), run, env, cpu, size


CODE = "broken broken grammar grammar typed inferred chaos runtime scenario mutant mutant mutant mutant mixed nested"
# The same program interpreted, compiled up front and compiled while it runs, after so many calls and iterations of loops,
# also while the collector works at every safe point and while memory moves
WHEN = ["", "--codegen"] + ["--codegen-lazy BLUAU_VM_THRESHOLD=%d" % n for n in (0, 1, 2, 7, 30, 100)]
DISTURBED = ["", "", " BLUAU_VM_STRESS=1", " BLUAU_VM_SHUFFLE=1", " BLUAU_VM_STRESS=1 BLUAU_VM_SHUFFLE=1", " BLUAU_VM_STRESS=2"]
TIERS = ["%s | %s%s" % (o, w, d) for o in ("-O1", "-O2", "-O0", "-O2 -g2", "-O1 -g0") for w in WHEN for d in DISTURBED]
# Machine code that leaves to the interpreter at every n-th guard, although nothing is wrong
LEAVE = ["%s | --codegen BLUAU_VM_LEAVE=%d%s" % (o, n, d) for o in ("-O1", "-O2", "-O0") for n in (1, 2, 3, 5, 11, 40, 300) for d in ("", "", " BLUAU_VM_SHUFFLE=1")]
RUNNING = "runtime runtime chaos chaos hot grids frames calls fields switches crowds pools copies small orders unused events texts numeric missing tables sorts scenario scenario mutant mixed"
MODES = {
    "ast": Mode("luau-ast", "bluau-ast", [""], 1, CODE),
    "binary": Mode("luau-compile --binary", "bluau-compile --binary", COMPILE, 50, CODE),
    "text": Mode("luau-compile --text", "bluau-compile --text", [v + x for v in COMPILE for x in ("", " --dump-constants")], 50, CODE),
    "run": Mode("luau", "bluau", ["-O1", "-O0", "-O2", "-O2 -g2", "-O0 -g0", "-O1 -g2"], 20, RUNNING, run=True),
    "interpret": Mode("luau", "bluau --no-codegen", ["-O1", "-O0", "-O2", "-O2 -g2", "-O0 -g0", "-O1 -g2"], 20, RUNNING, run=True),
    "stress": Mode("luau", "bluau-vm", [""], 1, RUNNING, run=True, env={"BLUAU_VM_STRESS": "1"}, cpu=20),
    # Machine code, also with memory that moves whenever machine code asks for something. Compared with upstream's interpreter: ours
    # comes from upstream's code generator, and a mistake that both have would look right.
    "native": Mode("luau", "bluau --codegen-cold", ["-O1", "-O0", "-O2", "-O2 -g2", "-O0 -g0", "-O1 -g2"], 20, "loops loops grids " + RUNNING, run=True),
    "lazy": Mode("luau", "bluau --codegen-lazy", ["-O1", "-O2"], 20, "loops loops grids " + RUNNING, run=True),
    "shuffle": Mode("luau", "bluau-vm --codegen", [""], 1, "loops loops grids " + RUNNING, run=True, env={"BLUAU_VM_SHUFFLE": "1"}, cpu=20),
    "native-stress": Mode("luau", "bluau-vm --codegen", [""], 1, "loops loops grids " + RUNNING, run=True, env={"BLUAU_VM_STRESS": "1", "BLUAU_VM_SHUFFLE": "1"}, cpu=20),
    "tiers": Mode("luau", "bluau-vm", TIERS, 1, "hot hot hot hot loops loops grids grids frames frames calls calls calls switches switches crowds crowds pools pools copies copies small small orders sorts unused unused events texts numeric tables tables fields fields runtime chaos missing scenario mutant mixed", run=True, cpu=4),
    "leave": Mode("luau", "bluau-vm", LEAVE, 1, "loops loops grids " + RUNNING, run=True, cpu=8),
    # upstream's machine code against upstream's interpreter: what differs there may be a mistake that we took over
    "upstream": Mode("luau", "luau --codegen-cold", ["-O1", "-O2", "-O0", "-O2 -g2", "-O1 -g0"], 20, "loops loops grids " + RUNNING, run=True),
    "analyze": Mode("luau-analyze -j1", "bluau-analyze -j1", ANALYZE, 20, "broken grammar typed typed inferred inferred inferred typefuns mutant mutant mutant mixed nested", cpu=5, size=6000),
    "require": Mode("luau", "bluau", ["-O1", "-O2 -g2", "-O0"], 10, "project project project broken-project", run=True, folder=True),
    "config": Mode("luau-analyze -j1", "bluau-analyze -j1", ["", "--solver=old", "--mode=strict", "--formatter=plain", "--formatter=gnu --annotate"], 10, "project project broken-project", cpu=5, folder=True),
    # built by complete/build.sh
    "complete": Mode("fuzz-complete-upstream --positions=60", "fuzz-complete --positions=60", ["", "--fragment", "--solver=old", "--fragment --solver=old", "--mode=strict", "--fragment --mode=strict"],
                     4, "broken typed typed inferred inferred grammar mutant mutant mutant mixed", cpu=8, size=3000),
    "codegen": Mode("luau-compile", "bluau-compile", ["%s %s %s" % (f, t, v) for f in ("--codegenasm", "--codegenir", "--codegenverbose")
                                                    for t in ("--target=x64", "--target=a64", "--target=a64_nf", "--target=x64_ms") for v in COMPILE], 20, CODE),
}


def limits():
    # Inherited by the commands
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (3 * GIB, 3 * GIB))
    resource.setrlimit(resource.RLIMIT_FSIZE, (GIB // 4, GIB // 4))


def execute(command, cwd, cpu, env=None):
    """Runs a command. A status below 0 is a signal; -24 (SIGXCPU) and -9 mean that it took too long."""
    out, err = os.path.join(cwd, ".out"), os.path.join(cwd, ".err")
    with open(out, "wb") as o, open(err, "wb") as e:
        p = subprocess.Popen(command, cwd=cwd, stdin=subprocess.DEVNULL, stdout=o, stderr=e, env=env)
        try:
            resource.prlimit(p.pid, resource.RLIMIT_CPU, (cpu, cpu + 1))
        except ProcessLookupError:
            pass
        _, status, usage = os.wait4(p.pid, 0)
    p.returncode = os.waitstatus_to_exitcode(status)
    with open(out, "rb") as o, open(err, "rb") as e:
        return Result(p.returncode, o.read(), e.read(), usage.ru_utime + usage.ru_stime, usage.ru_maxrss // 1024)


ADDRESS = re.compile(rb"\b(table|function|thread|userdata|buffer|object|class|vector|[a-zA-Z_]\w*): 0x[0-9a-f]{6,16}")
TIMEOUT = (-24, -9)


def clean(data):
    return ADDRESS.sub(rb"\1: 0x?", data)


def timed_out(r):
    return r.status in TIMEOUT


def crashed(r):
    return r.status == 101 or r.status < 0 and r.status not in TIMEOUT or r.status > 128 or b"blood trap" in r.err or b"blood crash" in r.err


def out_of_memory(r):
    return b"bad_alloc" in r.err or b"not enough memory" in r.err or b"not enough memory" in r.out


def same(a, b):
    return a.status == b.status and clean(a.out) == clean(b.out) and clean(a.err) == clean(b.err)


TRIGONOMETRY = re.compile(rb"\b(sin|cos|tan|asin|acos|atan|atan2|angle)\b")
LONG_NUMBER = re.compile(rb"\d+\.\d{12,}(?:e[-+]\d+)?")


def rounded(r):
    """The last bit of trigonometry is another one upstream, see docs/differences.md."""
    def fix(data):
        return LONG_NUMBER.sub(lambda m: b"%.13g" % float(m.group(0)), data)
    return r._replace(out=fix(r.out), err=fix(r.err))


GENERIC = re.compile(rb"\bg\d+\b")
BLOCKED = re.compile(rb"\*blocked-\d+\*")


TABLE = re.compile(rb"\{(#\d+)[^{}]*\}")


def one_part(match):
    """A table as text without braces, the same for any order of its entries. Which are shown of a large one depends on it."""
    if b"..." in match[0]:
        return b"<" + match[1] + b"...>"
    return b"<" + b";".join(sorted(re.findall(rb"[^{},\s]+", match[0]))) + b">"


def shuffled(data):
    """Each line with its parts in order, for output that lists tables or the members of a type in another order."""
    # A builtin that allocates takes the slow path while a collection is due, and its message then has no position
    data = re.sub(rb"[^ \"]*:\d+: table overflow", b"table overflow", clean(data))
    data = re.sub(rb"<\d+>", b"<?>", data)  # tables that were shown before are numbered in the order they came in
    before = None
    while before != data:
        before, data = data, TABLE.sub(one_part, data)
    return [sorted(re.findall(rb"[^,{}()&|\s]+", line)) for line in data.split(b"\n")]


def same_lines(a, b):
    """Whether only the order differs, of parts of lines and of whole lines."""
    return a.status == b.status and all(sorted(shuffled(x)) == sorted(shuffled(y)) for x, y in ((a.out, b.out), (a.err, b.err)))


def printable(r):
    """Suggestions are text here, so bytes that aren't UTF-8 became U+FFFD."""
    def fix(data):
        return re.sub("[\ufffd]+", "?", data.decode("utf-8", "replace")).encode("utf-8")
    return r._replace(out=fix(r.out))


CYCLE = re.compile(rb"\bt\d+\b|\b[A-Z]\d*\b")


def uncycled(r):
    """Cyclic types get their names in the order of a map of pointers, and with that comes the order in which generics are
    printed and named: compare what is on such a line, not where."""
    def fix(line):
        if b" where t" not in line:
            return line
        if b"*TRUNCATED*" in line:  # wherever the names end
            line = line[:line.index(b" where t")]
        return b" ".join(sorted(re.findall(rb"\w+|[^\s\w]", CYCLE.sub(b"t?", line))))
    return r._replace(out=b"\n".join(map(fix, r.out.split(b"\n"))), err=b"\n".join(map(fix, r.err.split(b"\n"))))


def grouped(r):
    """docs/differences.md: with more than 16 warnings in a file, upstream may exchange those of one rule at one place."""
    place = re.compile(rb"^[^\n]*?\(\d+,\d+\): \w+:")
    lines, run, last = [], [], None
    for line in r.err.split(b"\n") + [None]:
        key = line is not None and place.match(line)
        key = key and key[0]
        if key != last or not key:
            lines += sorted(run)
            run, last = [], key
        if line is not None:
            run.append(line)
    return r._replace(err=b"\n".join(lines))


def renamed(r):
    """Unnamed generics are numbered by a counter that goes on from file to file, and blocked types by one that counts every type."""
    def fix(data):
        return BLOCKED.sub(b"*blocked-?*", GENERIC.sub(b"g?", data))
    return r._replace(out=fix(r.out), err=fix(r.err))


REPORT = re.compile(rb"^(\S+?)\((\d+),(\d+)\): (\w+): (.*)$")


def report_kind(text):
    """What an error of the type checker is about, without the types it prints."""
    text = re.sub(rb"'[^']*'|\"[^\"]*\"|`[^`]*`|\{.*\}|<.*>|\(.*\)", b"_", text)
    text = re.sub(rb"\d+", b"N", text)
    words = text.split()
    return b" ".join(words[:5])


def reports(data):
    """The place and the kind of every error, sorted."""
    return sorted((m.group(1), int(m.group(2)), int(m.group(3)), m.group(4), report_kind(m.group(5))) for m in map(REPORT.match, data.split(b"\n")) if m)


def first_difference(a, b):
    for x, y in zip(a.split(b"\n"), b.split(b"\n")):
        if x != y:
            return x, y
    n = min(a.count(b"\n"), b.count(b"\n")) + 1
    longer = a if a.count(b"\n") > b.count(b"\n") else b
    rest = longer.split(b"\n")[n:n + 1]
    return (rest[0] if rest and longer is a else b"<end>"), (rest[0] if rest and longer is b else b"<end>")


def squeeze(line):
    line = re.sub(rb"'[^']*'|\"[^\"]*\"", b"Q", line)
    line = re.sub(rb"\bp\d+/", b"F/", line)
    line = re.sub(rb"0x[0-9a-f]+|-?\d+(\.\d+)?(e[+-]?\d+)?", b"N", line)
    return re.sub(rb"\bp[N0-9]+\.luau", b"F", line)[:70].decode("utf-8", "replace")


def signature(a, b):
    """A name for a difference, the same for others with the same cause as far as one can tell."""
    if timed_out(b):
        return "hang"
    if crashed(b):
        trap = re.search(rb"blood (trap|crash|failure): .*", b.err)
        frames = re.findall(rb"^\s*(?:at |#\d+ |in )([\w.#]+)", b.err[trap.start():] if trap else b"", re.M)
        frames = [f if not f.startswith(b"0x") else b"*" + f[-3:] for f in frames]  # the same place at another address
        text = re.sub(rb"addr=0x[0-9a-f]+", b"", trap.group(0)) if trap else b"signal %d" % -b.status if b.status < 0 else b"status %d" % b.status
        return "crash " + re.sub(rb"\d{3,}", b"N", text).decode("utf-8", "replace")[:90] + " " + b" ".join(frames[:3]).decode()
    if clean(a.err) != clean(b.err):
        x, y = first_difference(clean(a.err), clean(b.err))
        return "stderr %s | %s" % (squeeze(x), squeeze(y))
    if clean(a.out) != clean(b.out):
        x, y = first_difference(clean(a.out), clean(b.out))
        return "stdout %s | %s" % (squeeze(x), squeeze(y))
    return "status %d %d" % (a.status, b.status)


class Bench:
    """Runs one mode in a folder of its own."""

    def __init__(self, name, folder):
        self.name, self.mode, self.dir = name, MODES[name], folder
        self.kept = None  # what upstream answered last
        self.varied = False  # whether upstream had several answers for a program that judge_one found to be the same
        os.makedirs(folder, exist_ok=True)

    def settings(self, variant):
        """The environment variables of our command with this variant."""
        found = dict(self.mode.env or {})
        found.update(x.split("=", 1) for x in variant.partition("|")[2].split() if re.match(r"[A-Z_]+=", x))
        return found

    def command(self, which, variant, files):
        # behind a | stand flags and environment variables that only ours gets
        variant, _, own = variant.partition("|")
        if which == "ours":
            variant += " " + " ".join(x for x in own.split() if not re.match(r"[A-Z_]+=", x))
        parts = (self.mode.ref if which == "ref" else self.mode.ours).split()
        folder = REF if (which == "ref" or self.name == "upstream") and not parts[0].startswith("fuzz-") else OURS
        return [os.path.join(folder, parts[0])] + parts[1:] + variant.split() + files

    def ref(self, variant, files, cpu=None):
        return execute(self.command("ref", variant, files), self.dir, cpu or self.mode.cpu)

    def first_ref(self, variant, files, cpu=None):
        """The same, but variants that only differ in what ours gets share one run."""
        key = (variant.partition("|")[0].strip(), tuple(files), cpu)
        if "|" not in variant:
            return self.ref(variant, files, cpu)
        if self.kept is None or self.kept[0] != key:
            self.kept = key, self.ref(variant, files, cpu)
        return self.kept[1]

    def ours(self, variant, files, cpu=None):
        env = self.settings(variant)
        return execute(self.command("ours", variant, files), self.dir, cpu or self.mode.cpu, dict(os.environ, **env) if env else None)

    def name_of(self, index):
        return "p%d%s" % (index, "/main.luau" if self.mode.folder else ".luau")

    def write(self, name, source):
        self.kept = None
        if not self.mode.folder:
            with open(os.path.join(self.dir, name), "wb") as f:
                f.write(source)
            return
        self.remove(name)
        for path, body in projects.split(source):
            full = os.path.join(self.dir, name.split("/")[0], path)
            try:
                os.makedirs(os.path.dirname(full), exist_ok=True)
                with open(full, "wb") as f:
                    f.write(body)
            except OSError:
                pass  # a name that is a file and a folder

    def remove(self, name):
        if self.mode.folder:
            shutil.rmtree(os.path.join(self.dir, name.split("/")[0]), ignore_errors=True)
        else:
            os.unlink(os.path.join(self.dir, name))

    def read(self, name):
        with open(os.path.join(self.dir, name), "rb") as f:
            return f.read()

    def collector_timing(self, variant, files, sources):
        """Whether the answer depends on when the collector runs. Does upstream's own change with some garbage in front? Or if
        only the order differs in which tables list their entries: does ours become upstream's after more garbage?"""
        if not self.mode.run:
            return False

        def answers(run):
            for n in [0, 1, 7, 40, 150] + list(range(200, 4000, 83)):
                extra = b"do local g = {} for i = 1, %d do g[i] = {i} end end " % n if n else b""
                for f in files:
                    self.write(f, extra + sources[f])
                yield run(variant, files)
        first, b = self.ref(variant, files), self.ours(variant, files)
        found = any(not same(first, r) for r in answers(self.ref)) or same_lines(first, b) and any(same(first, r) for r in answers(self.ours))
        for f in files:
            self.write(f, sources[f])
        return found

    def deeper_with_leave(self, variant, name, a, b):
        """Whether only the depth at which the stack overflows differs, because of BLUAU_VM_LEAVE: a fast call whose guard fails is a real
        call, which needs a frame. Upstream does the same when such a guard really fails."""
        leave = self.settings(variant).get("BLUAU_VM_LEAVE")
        if not leave or b"stack overflow" not in a.out + a.err or b"stack overflow" not in b.out + b.err:
            return False
        return same(a, self.ours(variant.replace("BLUAU_VM_LEAVE=" + leave, "BLUAU_VM_LEAVE=4000000000"), [name]))

    def depends_on_neighbours(self, variant, files):
        """Whether upstream says something else about these files together than about each. What it keeps in hash tables of
        pointers comes in an order that depends on the memory that was used before, and is the same in every run."""
        if self.name not in ("analyze", "complete"):
            return False
        together, alone = renamed(self.ref(variant, files)), [renamed(self.ref(variant, [f])) for f in files]
        return clean(together.out) != clean(b"".join(r.out for r in alone)) or clean(together.err) != clean(b"".join(r.err for r in alone))

    def alike(self, variant, a, b, sources):
        """The collector's test mode changes when entries of tables go away, and with that their order."""
        if same(a, b):
            return True
        if "BLUAU_VM_STRESS" not in self.settings(variant) or a.status != b.status or crashed(b):
            return False
        weak = any(b"__mode" in s for s in sources)
        return weak or same_lines(a, b)

    def judge(self, variant, files, cpu=None):
        """Compares both sides on some files. Answers (verdict, a, b)."""
        slowed = {"BLUAU_VM_STRESS", "BLUAU_VM_SHUFFLE"} & set(self.settings(variant))
        a = self.first_ref(variant, files, cpu)
        if timed_out(a) or a.status < 0 or a.status > 128:
            # nothing to compare with, but ours must not crash (check looks at the files of a batch one by one)
            b = self.ours(variant, files, cpu) if len(files) == 1 else a
            if b is not a and crashed(b) and not timed_out(b) and not out_of_memory(b):
                return "crash without an answer", a, b
            return "upstream timeout" if timed_out(a) else "upstream crash", a, b
        # The stress mode is slower by design
        allowed = max(4, int(a.cpu * 20) + 2) if not slowed else self.mode.cpu * 3
        b = self.ours(variant, files, allowed)
        if self.name == "complete" or len(files) > 1 and self.name == "analyze":
            a, b = renamed(a), renamed(b)
        if self.name == "complete" and not same(a, b):
            a, b = printable(a), printable(b)
        if self.name in ("analyze", "complete") and not same(a, b) and same(uncycled(a), uncycled(b)):
            return "same" if len(files) > 1 else "names", a, b
        if self.name == "analyze" and a.err.count(b"\n") > 16 and same(grouped(a), grouped(b)):
            b = a._replace(cpu=b.cpu, rss=b.rss)
        if same(a, b) or slowed and self.alike(variant, a, b, [self.read(f) for f in files]):
            # with STRESS=2 only a part of the safe points collects, and nothing else does
            if b.rss > a.rss * 4 + 150 and self.settings(variant).get("BLUAU_VM_STRESS") != "2":
                return "memory", a, b
            if b.cpu > a.cpu * 15 + 1 and not slowed:
                return "slow", a, b
            return "same", a, b
        if self.mode.run and not crashed(b) and any(TRIGONOMETRY.search(self.read(f)) for f in files) and same(rounded(a), rounded(b)):
            return "same", a, b
        # docs/open-work.md: ours traps when the system refuses memory
        if out_of_memory(a) or out_of_memory(b) and not crashed(b) or a.rss > 1500 and b"arena_out_of_memory" in b.err:
            return "out of memory", a, b
        if slowed and timed_out(b):
            return "stress timeout", a, b
        stress = [x for x in variant.partition("|")[2].split() if x.startswith("BLUAU_VM_STRESS=")]
        if stress and a.status == b.status and not crashed(b):
            # interpreted with the same collections it has to be the same: then the collector made the difference, not machine code
            shared = variant.partition("|")[0]
            if same(self.ours("%s | %s" % (shared, stress[0]), files, allowed), b) and variant.partition("|")[2].split() != stress:
                return "same", a, b
        return "different", a, b

    def judge_one(self, variant, name, cpu=None):
        """The same for one file, with a second look at answers that upstream itself doesn't repeat."""
        verdict, a, b = self.judge(variant, [name], cpu)
        if verdict != "different" or crashed(b) or timed_out(b):
            return verdict, a, b
        varies = False
        # Upstream's hash tables of pointers often have a favorite order: if only the order differs, try harder
        order = self.name in ("analyze", "complete") and a.status == b.status and all(shuffled(x) == shuffled(y) for x, y in ((a.out, b.out), (a.err, b.err)))
        for _ in range(100 if order else 40):
            c = self.ref(variant, [name], cpu)
            if self.name == "complete":
                c = printable(c)
            if same(c, b):
                self.varied = True
                return "same", c, b
            varies = varies or not same(a, c)
        if varies:
            if self.name == "analyze" and a.status == b.status and reports(a.err) == reports(b.err):
                return "names", a, b
            return "unstable", a, b
        return verdict, a, b


def stem(name):
    return re.match(r"p\d+", name).group(0)


def slug(text):
    return re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-")[:80] + "-" + hashlib.sha1(text.encode()).hexdigest()[:6]


def save(out, mode, variant, sig, name, source, a, b, extra):
    folder = os.path.join(out, mode, slug(sig))
    os.makedirs(folder, exist_ok=True)
    known = [f for f in os.listdir(folder) if f.endswith(".json")]
    if len(known) >= 100:
        return None
    base = os.path.join(folder, name)
    for suffix, data in ((".luau", source), (".ref.out", a.out), (".ref.err", a.err), (".our.out", b.out if b else b""), (".our.err", b.err if b else b"")):
        with open(base + suffix, "wb") as f:
            f.write(data[:2000000])
    info = dict(extra, mode=mode, variant=variant, signature=sig, status=[a.status, b.status if b else None], cpu=[a.cpu, b.cpu if b else None], rss=[a.rss, b.rss if b else None])
    with open(base + ".json", "w") as f:
        json.dump(info, f, indent=1)
    return base if not known else None


def note(args, mode, verdict, variant, kind, which, sig=""):
    """One line for whatever wasn't the same, also for what isn't saved: enough to make the program again."""
    line = json.dumps({"mode": mode, "seed": args.seed, "source": kind, "which": which, "variant": variant, "verdict": verdict, "signature": sig})
    with open(os.path.join(args.out, "all.jsonl"), "a") as f:
        f.write(line + "\n")


def worker(number, args, queue):
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    limits()
    top = tempfile.mkdtemp(prefix="bluau-fuzz-", dir=args.tmp)
    counts, kinds_run = collections.Counter(), collections.Counter()
    deadline = time.time() + args.time
    try:
        mode = MODES[args.mode]
        without = os.environ.get("FUZZ_WITHOUT", "").split(",")
        kinds = args.sources.split(",") if args.sources else [k for k in mode.sources if k not in without]
        variants = args.variant.split(",") if args.variant is not None else mode.variants
        batch = args.batch or mode.batch
        bench = Bench(args.mode, os.path.join(top, "w"))
        b = number
        while time.time() < deadline and b * batch < args.count:
            first = args.start + b * batch
            # moves on by one in each round: every worker takes every len(jobs)-th batch, which could always be the same source
            kind = kinds[(b + b // len(kinds)) % len(kinds)]
            files, sources = [], {}
            for i in range(first, first + batch):
                source = SOURCES.make(kind, args.seed, i, mode.run, mode.size)
                name = bench.name_of(i)
                bench.write(name, source)
                files.append(name)
                sources[name] = source
            # every variant in turn, or all of them
            chosen = variants if args.all else [variants[(b // len(kinds) + j * 7) % len(variants)] for j in range(min(args.variants, len(variants)))]
            for variant in sorted(dict.fromkeys(chosen), key=lambda v: v.partition("|")[0]):
                counts["runs"] += len(files)
                how = sorted(x[9:].lower() for x in bench.settings(variant) if x in ("BLUAU_VM_STRESS", "BLUAU_VM_SHUFFLE"))
                kinds_run[kind + (" with " + " and ".join(how) if how else "")] += len(files)
                check(bench, args, variant, files, sources, kind, counts, queue)
            counts["programs"] += len(files)
            for name in files:
                bench.remove(name)
            b += args.jobs
    finally:
        shutil.rmtree(top, ignore_errors=True)
        queue.put(("done", number, dict(counts), dict(kinds_run)))


def check(bench, args, variant, files, sources, kind, counts, queue):
    if len(files) > 1:
        verdict, a, b = bench.judge(variant, files)
        ended = bench.name == "analyze" and a.status == 2  # an internal error in one file ends the command
        if verdict == "same" and not ended:
            return
        if ended:
            verdict = "ended"
        found = bench.varied = False
        for name in files:
            found = check_one(bench, args, variant, name, sources[name], kind, counts, queue) or found
        # Together they differ, on their own they don't: something carries over
        if bench.varied and not found:
            counts["batch unstable"] += 1
            note(args, bench.name, "batch unstable", variant, kind, files)
        elif not found and verdict in ("different", "memory", "slow"):
            again, a, b = bench.judge(variant, files)
            stable = [bench.ref(variant, files) for _ in range(4)]
            if again == "different" and bench.depends_on_neighbours(variant, files):
                counts["batch unstable"] += 1
                note(args, bench.name, "batch unstable", variant, kind, files)
            elif again == "different" and bench.collector_timing(variant, files, sources):
                counts["collector timing"] += 1
                note(args, bench.name, "batch collector timing", variant, kind, files)
            elif again in ("different", "memory", "slow") and all(same(a, c) for c in stable):
                sig = "batch " + (signature(a, b) if again == "different" else again)
                joined = b"".join(b"-- FILE %s\n%s\n" % (n.encode(), sources[n]) for n in files)
                base = save(args.out, bench.name, variant, sig, stem(files[0]), joined, a, b, {"seed": args.seed, "source": kind, "files": files})
                counts["findings"] += 1
                note(args, bench.name, "batch " + again, variant, kind, files, sig)
                if base:
                    queue.put(("found", sig, base))
        return
    check_one(bench, args, variant, files[0], sources[files[0]], kind, counts, queue)


def check_one(bench, args, variant, name, source, kind, counts, queue):
    """Answers whether something was found (or can't be compared)."""
    verdict, a, b = bench.judge_one(variant, name, 2 if bench.mode.cpu <= 10 else None)
    if verdict == "same":
        return False
    if verdict == "different" and not crashed(b) and not timed_out(b) and bench.collector_timing(variant, [name], {name: source}):
        verdict = "collector timing"
    if verdict == "different" and bench.deeper_with_leave(variant, name, a, b):
        verdict = "stack depth"
    counts[verdict] += 1
    note(args, bench.name, verdict, variant, kind, int(stem(name)[1:]), signature(a, b) if verdict == "different" else "")
    if verdict in ("collector timing", "upstream timeout", "names", "unstable", "out of memory", "stress timeout", "stack depth") and not args.keep_unstable:
        return True
    sig = signature(a, b) if verdict in ("different", "crash without an answer") else verdict
    if verdict == "upstream crash":
        sig += " %d" % a.status
    base = save(args.out, bench.name, variant, sig, stem(name), source, a, b, {"seed": args.seed, "source": kind, "index": int(stem(name)[1:])})
    if base:
        if args.reduce and verdict in ("different", "upstream crash", "crash without an answer", "memory", "slow"):
            small, small_variant = shrink(bench, variant, source, sig, verdict, args.reduce, name=name)
            with open(base + ".min.luau", "wb") as f:
                f.write(small)
            with open(base + ".json") as f:
                info = json.load(f)
            with open(base + ".json", "w") as f:
                json.dump(dict(info, min_variant=small_variant), f, indent=1)
        queue.put(("found", sig, base))
    return True


def moments(variant):
    """The same variant with other thresholds: when a function is compiled depends on all that ran before."""
    found = re.search(r"THRESHOLD=(\d+)", variant)
    if not found:
        return [variant]
    others = [n for n in ("0", "1", "2", "3", "5", "7", "10", "15", "20", "30", "50", "100") if n != found.group(1)]
    return [variant] + [variant.replace(found.group(0), "THRESHOLD=" + n) for n in others]


def shrink(bench, variant, source, sig, verdict, seconds, loose=False, name=None):
    """The smallest program with the same signature that `seconds` of trying give, and the variant that shows it."""
    name = name or bench.name_of(99999999)
    options = moments(variant)

    def fails(candidate):
        bench.write(name, candidate)
        for v in list(options):
            if fails_with(v):
                options.remove(v)
                options.insert(0, v)  # likely the next one too
                return True
        return False

    def fails_with(variant):
        v, a, b = bench.judge(variant, [name], 3)
        if v != verdict:
            return False
        if v == "upstream crash":
            return True
        if v == "different" and not crashed(b) and not timed_out(b):
            # not the kind of difference that comes and goes
            if not all(same(a, bench.ref(variant, [name], 3)) for _ in range(2)):
                return False
        return v in ("memory", "slow") or loose or signature(a, b).split(" ")[0:3] == sig.split(" ")[0:3]

    small = reduce_source(source, fails, seconds)
    return small, options[0]


def digest(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha1(f.read()).hexdigest()[:10]
    except OSError:
        return "missing"


def command_run(args):
    os.makedirs(args.out, exist_ok=True)
    mode = MODES[args.mode]
    queue = multiprocessing.Queue()
    if any(k in ("mutant", "mixed", "corpus") for k in (args.sources.split(",") if args.sources else mode.sources)):
        SOURCES.corpus(mode.run)  # shared by the workers
    started = time.time()
    workers = [multiprocessing.Process(target=worker, args=(i, args, queue)) for i in range(args.jobs)]
    for w in workers:
        w.start()
    totals, found, running = collections.Counter(), collections.Counter(), len(workers)
    kinds_run = collections.Counter()
    while running:
        message = queue.get()
        if message[0] == "done":
            running -= 1
            totals.update(message[2])
            kinds_run.update(message[3])
        else:
            found[message[1]] += 1
            print("FOUND %s\n  %s" % (message[1], os.path.relpath(message[2], ROOT)), flush=True)
    for w in workers:
        w.join()
    build = digest(os.path.join(OURS, mode.ours.split()[0]))
    record = {"mode": args.mode, "seed": args.seed, "sources": args.sources or "default", "variant": args.variant, "build": build, "seconds": int(time.time() - started), **totals, "kinds": dict(kinds_run)}
    with open(os.path.join(args.out, "stats.jsonl"), "a") as f:
        f.write(json.dumps(record) + "\n")
    print("fuzz %s: %s" % (args.mode, ", ".join("%s %d" % kv for kv in totals.most_common())))
    return 1 if found else 0


def command_show(args):
    mode = MODES[args.mode]
    sys.stdout.buffer.write(SOURCES.make(args.source, args.seed, args.index, mode.run, mode.size))
    return 0


def command_check(args):
    """Runs given files through a mode, one by one."""
    limits()
    bad = 0
    with tempfile.TemporaryDirectory(prefix="bluau-fuzz-", dir=args.tmp) as top:
        bench = Bench(args.mode, top)
        for path in args.files:
            with open(path, "rb") as f:
                bench.write(bench.name_of(0), f.read())
            for variant in args.variant.split(",") if args.variant is not None else bench.mode.variants:
                verdict, a, b = bench.judge_one(variant, bench.name_of(0))
                if verdict == "same":
                    continue
                bad += 1
                print("%s [%s] %s: %s" % (path, variant, verdict, signature(a, b) if b else a.status))
                if args.verbose and b:
                    for label, x, y in (("stdout", a.out, b.out), ("stderr", a.err, b.err)):
                        if clean(x) != clean(y):
                            p, q = first_difference(clean(x), clean(y))
                            print("  %s upstream: %s\n  %s ours:     %s" % (label, p[:400].decode("utf-8", "replace"), label, q[:400].decode("utf-8", "replace")))
                    if crashed(b):
                        print(b.err[:3000].decode("utf-8", "replace"))
    return 1 if bad else 0


def command_recheck(args):
    """Runs the saved findings again, the shrunken program where there is one, to see which are left."""
    limits()
    left = 0
    gone_through = {}
    for mode in args.modes or sorted(m for m in os.listdir(args.out) if m in MODES):
        with tempfile.TemporaryDirectory(prefix="bluau-fuzz-", dir=args.tmp) as top:
            bench = Bench(mode, top)
            for folder in sorted(os.listdir(os.path.join(args.out, mode))):
                if args.match not in folder:
                    continue
                full = os.path.join(args.out, mode, folder)
                gone = True
                for name in sorted(n for n in os.listdir(full) if n.endswith(".json")):
                    with open(os.path.join(full, name)) as f:
                        info = json.load(f)
                    base = os.path.join(full, name[:-5])
                    if "files" in info:
                        sources = {n: SOURCES.make(info["source"], info["seed"], int(stem(n)[1:]), bench.mode.run, bench.mode.size) for n in info["files"]}
                        for n, s in sources.items():
                            bench.write(n, s)
                        verdict, a, b = bench.judge(info["variant"], info["files"])
                        if verdict == "different" and (bench.collector_timing(info["variant"], info["files"], sources) or bench.depends_on_neighbours(info["variant"], info["files"])):
                            verdict = "same"
                        shown = b"(%d files)" % len(sources)
                    else:
                        path = base + (".min.luau" if os.path.exists(base + ".min.luau") else ".luau")
                        info["variant"] = info.get("min_variant", info["variant"]) if path.endswith(".min.luau") else info["variant"]
                        where = bench.name_of(int(stem(name)[1:]))  # its length matters for when the collector runs
                        with open(path, "rb") as f:
                            shown = f.read()
                        bench.write(where, shown)
                        verdict, a, b = bench.judge_one(info["variant"], where)
                        if verdict == "different" and not crashed(b) and bench.collector_timing(info["variant"], [where], {where: shown}):
                            verdict = "same"
                    if verdict in ("same", "unstable", "names"):
                        continue
                    gone = False
                    left += 1
                    if args.shrink and "files" not in info and len(shown) > 60 and gone_through.setdefault(folder, 0) < 2:
                        gone_through[folder] += 1
                        sig = signature(a, b) if b else verdict
                        shown, info["variant"] = shrink(bench, info["variant"], shown, sig, verdict, args.shrink, name=where)
                        with open(base + ".min.luau", "wb") as f:
                            f.write(shown)
                        with open(base + ".json") as f:
                            saved = json.load(f)
                        with open(base + ".json", "w") as f:
                            json.dump(dict(saved, min_variant=info["variant"]), f, indent=1)
                        bench.write(where, shown)
                        verdict, a, b = bench.judge_one(info["variant"], where)
                    print("==== %s %s [%s] %s: %s" % (os.path.join(mode, folder), name[:-5], info["variant"], verdict, signature(a, b) if b else a.status))
                    if args.verbose:
                        if len(shown) <= args.verbose:
                            print(shown.decode("utf-8", "backslashreplace"))
                        for label, x, y in (("stdout", a.out, b.out if b else a.out), ("stderr", a.err, b.err if b else a.err)):
                            if clean(x) != clean(y):
                                p, q = first_difference(clean(x), clean(y))
                                print("  %s upstream: %s\n  %s ours:     %s" % (label, p[:args.verbose].decode("utf-8", "replace"), label, q[:args.verbose].decode("utf-8", "replace")))
                        if b and crashed(b):
                            print(b.err[:2000].decode("utf-8", "replace"))
                if gone and args.prune:
                    shutil.rmtree(full)
    print("fuzz: %d saved programs still differ" % left)
    return 1 if left else 0


def command_reduce(args):
    limits()
    with open(args.file, "rb") as f:
        source = f.read()
    info = {}
    if os.path.exists(args.file[:-5] + ".json"):
        with open(args.file[:-5] + ".json") as f:
            info = json.load(f)
    mode = args.mode or info["mode"]
    variant = args.variant if args.variant is not None else info.get("variant", MODES[mode].variants[0])
    with tempfile.TemporaryDirectory(prefix="bluau-fuzz-", dir=args.tmp) as top:
        bench = Bench(mode, top)
        where = os.path.basename(args.file) if not bench.mode.folder else bench.name_of(0)
        bench.write(where, source)
        verdict, a, b = bench.judge_one(variant, where)
        if verdict in ("same", "unstable", "names"):
            print("fuzz: both sides agree on %s (%s)" % (args.file, verdict), file=sys.stderr)
            return 1
        sig = signature(a, b) if b else verdict
        print("fuzz: %s: %s" % (verdict, sig), file=sys.stderr)
        small, variant = shrink(bench, variant, source, sig, verdict, args.time, args.loose, where)
        print("fuzz: --variant=%r" % variant, file=sys.stderr)
        sys.stdout.buffer.write(small)
    return 0


def literal(text):
    """A Blood string literal."""
    out = ""
    for c in text.decode("utf-8", "replace"):
        out += {"\n": "\\n", "\t": "\\t", "\r": "\\r", "\0": "\\0", '"': '\\"', "\\": "\\\\", "$": "$$"}.get(c, c if c >= " " and c != "\x7f" else "\\x%02x" % ord(c))
    return '"%s"' % out


def command_case(args):
    """Prints a regression test for found_tests.blood: what upstream says about a file."""
    limits()
    with tempfile.TemporaryDirectory(prefix="bluau-fuzz-", dir=args.tmp) as top:
        bench = Bench(args.mode, top)
        for path in args.files:
            with open(path, "rb") as f:
                source = f.read()
            bench.write(bench.name_of(0) if bench.mode.folder else "a.luau", source)
            for variant in args.variant.split(","):
                name = bench.name_of(0) if bench.mode.folder else "a.luau"
                a = bench.ref(variant, [name])
                if any(not same(a, bench.ref(variant, [name])) for _ in range(8)):
                    print("// upstream isn't stable on %s" % path)
                    continue
                print("        Found { flags: %s, status: %d\n            source: %s\n            stderr: %s\n            stdout: %s }" % (
                    literal(variant.encode()), a.status, literal(source), literal(a.err), literal(a.out)))
    return 0


def command_stats(args):
    totals = collections.defaultdict(collections.Counter)
    with open(os.path.join(args.out, "stats.jsonl")) as f:
        for line in f:
            r = json.loads(line)
            totals[(r["mode"], r["build"])].update({k: v for k, v in r.items() if isinstance(v, int)})
    for (mode, build), c in totals.items():
        print(mode, build, ", ".join("%s %d" % kv for kv in c.most_common()))
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tmp", default="/dev/shm" if os.path.isdir("/dev/shm") else None, help="where to put the programs while they run")
    p.add_argument("--out", default=os.path.join(ROOT, "scratch", "fuzz"), help="where findings and statistics go")
    sub = p.add_subparsers(required=True)

    q = sub.add_parser("run", help="generate programs and compare")
    q.add_argument("mode", choices=MODES)
    q.add_argument("--seed", default="1")
    q.add_argument("--start", type=int, default=0, help="index of the first program")
    q.add_argument("--count", type=int, default=1 << 40)
    q.add_argument("--time", type=float, default=60, help="seconds")
    q.add_argument("--jobs", type=int, default=2)
    q.add_argument("--sources", help="comma-separated: broken grammar typed typefuns inferred runtime chaos hot loops grids frames calls fields switches crowds pools copies small orders unused numeric events texts missing tables sorts scenario mutant mixed nested corpus")
    q.add_argument("--variant", help="flags to use instead of all combinations, several with commas")
    q.add_argument("--variants", type=int, default=1, help="how many combinations of flags each program gets")
    q.add_argument("--all", action="store_true", help="every combination of flags for each program")
    q.add_argument("--batch", type=int, help="programs per process")
    q.add_argument("--reduce", type=float, default=0, metavar="SECONDS", help="shrink the first example of every finding")
    q.add_argument("--keep-unstable", action="store_true", help="also save what upstream answers differently each time")
    q.set_defaults(f=command_run)

    q = sub.add_parser("show", help="print one generated program")
    q.add_argument("source")
    q.add_argument("--seed", default="1")
    q.add_argument("--index", type=int, default=0)
    q.add_argument("--mode", choices=MODES, default="ast", help="the corpus and the size limit of this mode")
    q.set_defaults(f=command_show)

    q = sub.add_parser("check", help="compare on given files")
    q.add_argument("mode", choices=MODES)
    q.add_argument("files", nargs="+")
    q.add_argument("--variant")
    q.add_argument("-v", "--verbose", action="store_true")
    q.set_defaults(f=command_check)

    q = sub.add_parser("recheck", help="run the saved findings again")
    q.add_argument("modes", nargs="*")
    q.add_argument("--match", default="", help="only folders whose name has this text")
    q.add_argument("-v", "--verbose", type=int, nargs="?", const=700, default=0, metavar="BYTES", help="show programs up to this size and the first difference")
    q.add_argument("--shrink", type=float, default=0, metavar="SECONDS", help="shrink what is left, this long for each")
    q.add_argument("--prune", action="store_true", help="delete what doesn't differ any more")
    q.set_defaults(f=command_recheck)

    q = sub.add_parser("reduce", help="shrink a program on which both sides differ")
    q.add_argument("file")
    q.add_argument("--mode", choices=MODES)
    q.add_argument("--variant")
    q.add_argument("--time", type=float, default=60)
    q.add_argument("--loose", action="store_true", help="accept any difference, not only the same one")
    q.set_defaults(f=command_reduce)

    q = sub.add_parser("case", help="print a regression test with upstream's answer")
    q.add_argument("mode", choices=MODES)
    q.add_argument("files", nargs="+")
    q.add_argument("--variant", required=True, help="flags, several with commas")
    q.set_defaults(f=command_case)

    q = sub.add_parser("stats", help="how many programs each build has seen")
    q.set_defaults(f=command_stats)
    args = p.parse_args()
    return args.f(args)


if __name__ == "__main__":
    sys.exit(main())
