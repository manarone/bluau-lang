#!/usr/bin/env python3
"""Writes projects of many modules, to time and compare `bluau-analyze` on them.

  modules.py KIND COUNT FOLDER [SEED]

KIND is the shape of the graph of requires:
  chain      each module requires the one before it, and hands on what that one returns
  star       every module requires one large module, and a main module requires them all
  shared     every module requires some of a few utility modules
  layers     a project as people write them: layers of modules that use the ones below, with types from there
  cycles     groups of two to five modules that require each other, with modules in between
  flat       modules that require nothing
  tiny       modules of a few lines, some of which require another one
  uneven     one very large module next to tiny ones
  corpus     the scripts of upstream's tests and benchmarks that take a while to check (needs $LUAU_REF)
The same arguments always give the same files. `tests/perf/parallel.sh` runs the lot.
"""
import glob
import os
import random
import sys

FIELDS = "name count items owner parent children size color weight label kind state position velocity target source index total limit offset".split()
TYPES = ["number", "string", "boolean", "{ number }", "{ string }", "{ [string]: number }", "string?", "number?", "(number) -> string", "\"on\" | \"off\""]


def value(kind):
    return {"number": "1", "string": "\"a\"", "boolean": "true", "{ number }": "{ 1, 2, 3 }", "{ string }": "{ \"a\" }", "{ [string]: number }": "{ a = 1 }",
            "string?": "nil", "number?": "2", "(number) -> string": "function(n: number): string return tostring(n) end", "\"on\" | \"off\"": "\"on\""}[kind]


class Module:
    """The text of one module. `uses` lists the modules it requires, each with the names of the types it exports."""

    def __init__(self, rng, name, uses, size, mode="--!strict"):
        self.r, self.name, self.uses, self.size, self.mode = rng, name, uses, size, mode
        self.types, self.out, self.exports = [], [], []

    def record(self, i):
        r = self.r
        fields = r.sample(FIELDS, r.randrange(3, 8))
        shape = [(f, r.choice(TYPES)) for f in fields]
        name = "%s%d" % (self.name.replace("/", "_"), i)
        extra = ""
        lines = []
        for alias, types in self.uses:
            if types and r.random() < 0.4:
                extra += "    from_%s: %s.%s?,\n" % (alias, alias, r.choice(types))
        self.out.append("export type %s = {\n%s%s}\n" % (name, "".join("    %s: %s,\n" % s for s in shape), extra))
        self.types.append(name)
        lines.append("function M.make%d(seed: number): %s\n    local out: %s = {\n%s    }\n" % (i, name, name, "".join("        %s = %s,\n" % (f, value(t)) for f, t in shape)))
        for f, t in shape:
            if t == "{ number }":
                lines.append("    for i, v in out.%s do\n        out.%s[i] = v * seed\n    end\n" % (f, f))
            elif t == "string?":
                lines.append("    if out.%s then\n        print(string.upper(out.%s))\n    else\n        out.%s = `n{seed}`\n    end\n" % (f, f, f))
            elif t == "number?":
                lines.append("    local kept = out.%s or 0\n    out.%s = math.max(kept, seed)\n" % (f, f))
            elif t == "{ [string]: number }":
                lines.append("    for key, n in pairs(out.%s) do\n        out.%s[key] = n + #key\n    end\n" % (f, f))
        lines.append("    return out\nend\n")
        lines.append("function M.sum%d(list: { %s }, pick: (%s) -> number)\n    local total = 0\n    for _, item in list do\n        total += pick(item)\n    end\n    return total, #list\nend\n" % (i, name, name))
        self.out.append("".join(lines))

    def untyped(self, i):
        r = self.r
        a, b, c = r.sample(FIELDS, 3)
        self.out.append(
            "function M.step%d(x, y)\n    local t = { %s = x, %s = y, %s = {} }\n    if type(x) == \"number\" and x > %d then\n        t.%s = x - 1\n    elseif type(x) == \"string\" then\n"
            "        t.%s = #x\n    end\n    for i = 1, 10 do\n        table.insert(t.%s, i * 2)\n    end\n    return t\nend\n" % (i, a, b, c, r.randrange(50), a, a, c))
        self.out.append(
            "local Class%d = {}\nClass%d.__index = Class%d\nfunction Class%d.new(%s: number)\n    return setmetatable({ %s = %s, log = {} :: { string } }, Class%d)\nend\n"
            "function Class%d.add(self, n: number)\n    self.%s += n\n    table.insert(self.log, tostring(n))\n    return self\nend\nM.Class%d = Class%d\n" % (i, i, i, i, a, a, a, i, i, a, i, i))

    def use(self, i):
        r = self.r
        if not self.uses:
            return
        alias, types = r.choice(self.uses)
        if types:
            t = r.choice(types)
            n = "".join(c for c in t[::-1] if c.isdigit())
            n = t[len(t.rstrip("0123456789")):]
            self.out.append("function M.via%d(n: number): %s.%s\n    local got = %s.make%s(n)\n    local total, count = %s.sum%s({ got }, function(item)\n        return if item == got then n else 0\n    end)\n    print(total + count)\n    return got\nend\n"
                            % (i, alias, t, alias, n, alias, n))
        else:
            self.out.append("function M.any%d()\n    return %s\nend\n" % (i, alias))

    def mistake(self, i):
        r = self.r
        self.out.append(r.choice(["local bad%d: number = \"text\"\nprint(bad%d)\n", "print(M.nothing%d, %d)\n", "local unused%d = %d\n", "local s%d: string = math.floor(%d)\nprint(s)\n"]) % (i, i))

    def text(self):
        n = 0
        head = self.mode + "\n" + "".join("local %s = require(\"%s\")\n" % (alias, path) for alias, path in self.paths) + "local M = {}\n\n"
        while n < self.size:
            c = self.r.random()
            if n < 2 or c < 0.35:
                self.record(n)
            elif c < 0.65:
                self.use(n)
            elif c < 0.92:
                self.untyped(n)
            else:
                self.mistake(n)
            n += 1
        return head + "\n".join(self.out) + "\nreturn M\n"


def build(kind, count, rng):
    """[(path, text)] of a project."""
    made = {}  # name -> exported types
    files = []

    def add(name, needs, size, mode=None):
        depth = name.count("/")
        uses, paths = [], []
        for i, n in enumerate(needs):
            alias = "d%d" % i
            uses.append((alias, made.get(n, [])))
            paths.append((alias, ("../" * depth if depth else "./") + n))
        m = Module(rng, name, uses, size, mode or rng.choice(["--!strict"] * 3 + ["--!nonstrict"]))
        m.paths = paths
        files.append((name + ".luau", m.text()))
        made[name] = m.types

    if kind == "chain":
        for i in range(count):
            add("m%d" % i, ["m%d" % (i - 1)] if i else [], rng.randrange(4, 10))
    elif kind == "star":
        add("core", [], 60)
        for i in range(count - 2):
            add("m%d" % i, ["core"], rng.randrange(4, 14))
        add("main", ["m%d" % i for i in range(count - 2)], 4)
    elif kind == "shared":
        few = max(3, count // 25)
        for i in range(few):
            add("util%d" % i, [], rng.randrange(12, 25))
        for i in range(count - few):
            add("m%d" % i, ["util%d" % u for u in rng.sample(range(few), min(few, rng.randrange(1, 6)))], rng.randrange(4, 14))
    elif kind == "layers":
        layers, left = [], count
        while left > 0:
            n = min(left, max(1, int(rng.uniform(0.08, 0.22) * count)))
            layers.append(n)
            left -= n
        for depth, n in enumerate(layers):
            for i in range(n):
                below = [m for m in made if int(m[1:m.index("/")]) < depth]
                near = [m for m in below if int(m[1:m.index("/")]) == depth - 1]
                needs = set(rng.sample(near, min(len(near), rng.randrange(1, 4)))) | set(rng.sample(below, min(len(below), rng.randrange(0, 5)))) if depth else set()
                pending.append(("l%d/m%d" % (depth, i), sorted(needs), rng.randrange(3, 18)))
            for p in pending:
                add(*p)
            pending.clear()
    elif kind == "cycles":
        i = 0
        before = []
        while i < count:
            n = min(count - i, rng.randrange(2, 6)) if rng.random() < 0.5 else 1
            names = ["m%d" % (i + k) for k in range(n)]
            for k, name in enumerate(names):
                needs = ([names[(k + 1) % n]] if n > 1 else []) + (rng.sample(before, min(len(before), rng.randrange(0, 3))))
                add(name, needs, rng.randrange(3, 9))
            before += names
            i += n
    elif kind == "flat":
        for i in range(count):
            add("m%d" % i, [], rng.randrange(4, 16))
    elif kind in ("tiny", "uneven"):
        if kind == "uneven":
            add("large", [], count * 2)
        for i in range(count - len(files)):
            need = "local other = require(\"./t%d\")\n" % rng.randrange(i) if i and rng.random() < 0.3 else ""
            text = "--!strict\n%slocal M = {}\nfunction M.add(x: number): number\n    return x + %d\nend\nM.size = %d\nreturn M\n" % (need, i, i)
            files.append(("t%d.luau" % i, text))
    elif kind == "corpus":
        ref = os.environ["LUAU_REF"]
        found = sorted(f for f in glob.glob(ref + "/bench/**/*.lua*", recursive=True) + glob.glob(ref + "/tests/conformance/*.lua*") if 2000 < os.path.getsize(f) < 60000)
        for i in range(count):
            f = found[i % len(found)]
            with open(f, "rb") as h:
                files.append(("c%d_%s" % (i, os.path.basename(f)), h.read()))
    else:
        sys.exit(__doc__)
    return files


pending = []


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    kind, count, folder = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    rng = random.Random("%s %d %s" % (kind, count, sys.argv[4] if len(sys.argv) > 4 else "0"))
    for path, text in build(kind, count, rng):
        path = os.path.join(folder, path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(text if isinstance(text, bytes) else text.encode())


if __name__ == "__main__":
    main()
