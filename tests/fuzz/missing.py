"""Calls of every library function with too few or odd arguments, after code that leaves values in the registers behind.

A builtin that forgets to look how many arguments there are takes what the register had before.
"""

import runtime

DIRT = ["for q in T do end", "for q, w in pairs(T) do end", "for q = 1, 3 do end", "do local a, b, c, d = T, T, 2, 1 end", "do local a, b, c, d = \"abc\", 1, 2, T end", "do local a, b, c = B, 0, 1 end", "do local a, b, c = 5, 6, 7 end",
        "do local a, b = V, V end", "do local a, b = F, T end", "id(T, 1, 2)", "id(\"abc\", \"b\", 1)", "id(id, id(T, T, T), 3)", "local z = T.x", "local z = #T .. \"a\" .. 1", "do local a = {T, T, T} end", "id(O, \"x\", 1)", "do local a, b, c = C, C, 1 end", ""]
VALID = {"i": ["1", "2", "0", "-1"], "n": ["1", "2.5", "-3"], "s": ['"abc"', '"5"', '""'], "p": ['"%a"', '"(b)"'], "t": ["T", "{1, 2}", "{}"], "f": ["F", "id"], "v": ["T", "1", '"x"', "nil"], "b": ["B"], "k": ["1", '"x"'], "V": ["V"], "c": ["C"]}


def functions():
    """(name, kinds of its arguments) from the table in runtime.py."""
    out = []
    for line in runtime.LIBRARY:
        head = line.split(":")[0].split()
        out.append((head[0], [a.rstrip("?*") for a in head[1:]]))
    known = {name for name, _ in out}
    more = [("setmetatable", ["t", "t"]), ("next", ["t", "k"]), ("select", ["i", "v", "v"]), ("typeof", ["v"]), ("assert", ["v", "s"]), ("error", ["v", "i"]), ("pcall", ["f", "v"]), ("xpcall", ["f", "f", "v"]), ("newproxy", ["v"]), ("getfenv", ["i"]), ("setfenv", ["f", "t"])]
    return out + [f for f in more if f[0] not in known]


FUNCTIONS = functions()


def program(rng, size=None):
    s = runtime.PRELUDE.replace("@SEED@", "1").replace("@FUEL@", "1000")
    s += "local T, B, V, F, C = {5, 6, 7, x = 1}, buffer.create(8), vector.create(1, 2, 3), function(a, b) return a end, coroutine.create(function() end)\nlocal O = setmetatable({}, { __index = T })\nlocal function id(...) return ... end\n"
    for i in range(rng.choice([4, 10, 25])):
        name, kinds = rng.choice(FUNCTIONS)
        if name in ("os.clock", "os.time", "os.date", "os.getenv", "math.random", "tick", "gcinfo", "collectgarbage", "print"):
            continue
        n = rng.choice([0, 0, 0, 1, 1, 2, max(0, len(kinds) - 1), len(kinds)])
        args = [rng.choice(VALID.get(k, ["1"])) for k in kinds[:n]]
        if args and rng.random() < 0.25:
            args[rng.randrange(len(args))] = rng.choice(["nil", "T", "1", '"x"', "B", "V", "F", "0/0", "2^40", "true"])
        if rng.random() < 0.05:
            args.append("id()")
        f, before = name, ""
        if rng.random() < 0.25:
            before, f = "local f = %s " % name, "f"
        call = "%s(%s)" % (f, ", ".join(args))
        use = rng.choice(["return %s", "return %s", "local a = %s return a", "local a, b, c = %s return a, b, c", "%s return 1", "return id(%s)", "return {%s}", "return (%s)", "return select(\"#\", %s)", "local a, b = 1, %s return a, b", "if %s then return 2 end", "return id(%s, 1)"]) % call
        dirt = " ".join(rng.choice(DIRT) for _ in range(rng.choice([1, 1, 2])))
        times = rng.choice(["", "", "for r = 1, %d do " % rng.choice([3, 30])])
        s += "%sout(%d, pcall(function(...) %s%s %s end, T, 2, \"y\"))%s\n" % (times, i, before, dirt, use, " end" if times else "")
    return (s + "out(\"end\", T, B, V)\n").encode("utf-8")
