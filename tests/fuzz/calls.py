"""Calls between small functions that machine code makes by itself, and what can go wrong with them.

Call sites pass fewer and more arguments than there are parameters and want fewer and more results than there are, also up to
the top of the stack. The function behind a call site changes: another closure, a library function, a table with __call, nil.
In the middle of a chain of calls something else happens: the stack grows, a value has another type than before, an error, a
yield, a collection, a look at the stack. The calls repeat, so that functions are compiled while they are on the stack.
"""

import re

import runtime

LEAVES = ["bit32.band", "bit32.bor", "bit32.bxor", "bit32.lshift", "bit32.rshift", "bit32.extract", "bit32.bnot", "bit32.countlz", "math.max", "math.min", "math.floor", "math.abs", "select", "type", "rawequal", "tostring", "string.sub", "string.byte", "next", "rawget",
          "math.clamp", "math.sqrt", "table.unpack", "pcall", "rawlen", "string.len", "math.fmod", "vector.create", "getmetatable", "tonumber"]
VALUES = ["-1/823543", "1", "2", "3", "0", "-1", "2.5", '"7"', '"ab"', "nil", "true", "T", "O", "V", "0/0", "2^31", "2^53", "i", "i", "i"]

HELPERS = r"""local T, V, many = {4, 5, 6}, vector.create(1, 2, 3), table.create(200, 1)
local huge = table.create(5000, 2)
local O = setmetatable({}, { __call = function(self, a, b) return a, b, "called" end, __add = function(a, b) return 100 end, __index = function(t, k) return k end })
local depth, i = 0, 0
local lines = 0
local function say(...)
	lines += 1
	if lines > 200 then return ... end
	local seen, r = { n = 0 }, {}
	for j = 1, math.min(select("#", ...), 12) do r[j] = show(cap((select(j, ...))), seen, 2) end
	print(lines, select("#", ...), concat(r, " "))
	return ...
end
local function num(x) return if type(x) == "number" then x else 1 end
"""


class Calls:
    def __init__(self, rng):
        self.r = rng
        self.n = 0
        self.count = rng.choice([2, 3, 4, 6])
        self.at = 0  # number of the function that is written, which only calls the ones before it

    def chance(self, p):
        return self.r.random() < p

    def fresh(self, prefix="v"):
        self.n += 1
        return prefix + str(self.n)

    def callee(self):
        r = self.r
        if self.at > 1 and self.chance(0.75):
            return "f%d" % r.randrange(1, self.at)
        return r.choice(["at", "at", "at", "O", "self", r.choice(LEAVES), "leaf"])

    def values(self, have, n):
        return [self.r.choice(have) if have and self.chance(0.6) else self.r.choice(VALUES) for _ in range(n)]

    def args(self, have, varargs, d=0):
        r = self.r
        found = self.values(have, r.choice([0, 1, 1, 2, 2, 3, 4, 6]))
        c = r.random()
        if varargs and c < 0.3:
            found.append("...")
        elif c < 0.5 and d < 2:
            found.append(self.call(have, varargs, d + 1))
        elif c < 0.54:
            found.append(r.choice(["table.unpack(many)", "table.unpack(huge)", "table.unpack(T)", "table.unpack(many, 1, 90)"]))
        return ", ".join(found)

    def call(self, have, varargs, d=0):
        f, a = self.callee(), self.args(have, varargs, d)
        c = self.r.random()
        if c < 0.12:
            return "pcall(%s)" % ", ".join(x for x in (f, a) if x)
        if c < 0.15:
            return "coroutine.wrap(%s)(%s)" % (f, a) if f != "O" else "O(%s)" % a
        return "%s(%s)" % (f, a)

    def event(self, have):
        """What happens in the middle, at some of the iterations."""
        r = self.r
        x = r.choice(have) if have else "depth"
        what = r.choice(["error(\"stop\")", "error(\"stop\", 2)", "error({i})", "error()", "collectgarbage()", "say(select(\"#\", table.unpack(huge)))", "say(debug.traceback(\"at\", 1))", "say(debug.info(1, \"sl\"))", "say(debug.info(2, \"nl\"))", "coroutine.yield(i)", "say(coroutine.yield())",
                         "%s = \"changed\"" % x, "%s = nil" % x, "%s = V" % x, "%s = 1.5" % x, "return", "return %s" % x, "return 1, 2, 3, 4, 5, 6", "at = %s" % r.choice(["f%d" % r.randrange(1, self.count + 1), "leaf", "nil", "O", "print and tostring", "function(...) return ... end"]), "leaf = %s" % r.choice(LEAVES),
                         "say(pcall(self, i, 1))", "setfenv(1, { })", "say(#debug.traceback() > 0)", "T[1] = %s" % r.choice(["{}", "\"s\"", "nil", "9"])])
        return "if i %s %d then %s end\n" % (r.choice(["==", "==", "%% 5 ==", "%% 3 ==", ">"]).replace("%%", "%"), r.choice([0, 1, 2, 3, 4, 7, 11, 23, 50]), what)

    def stat(self, have, varargs):
        r = self.r
        c = r.random()
        if c < 0.40:
            names = [self.fresh() for _ in range(r.choice([1, 1, 2, 3, 4, 5]))]
            s = "local %s = %s\n" % (", ".join(names), self.call(have, varargs))
            have += names
            return s
        if c < 0.50:
            return "%s\n" % self.call(have, varargs)
        if c < 0.62 and have:
            x = r.choice(have)
            return r.choice(["%s = num(%s) + 1\n", "%s = num(%s) * 2 - 1\n", "%s = %s\n"]) % (x, x)
        if c < 0.72:
            v = self.fresh("q")
            return "for %s = 1, %d do\ntick()\n%send\n" % (v, r.choice([2, 3, 8]), self.stat(have + [v], varargs))
        if c < 0.86:
            return self.event(have)
        if c < 0.92 and have:
            x, k = r.choice(have), self.fresh("k")
            return "local %s = function(...) %s = %s return %s, ... end\nlocal %sr = %s(%s)\n" % (k, x, self.values(have, 1)[0], x, k, k, self.args(have, False, 2))
        return "say(%s)\n" % (", ".join(self.values(have, 3)))

    def function(self, name):
        r = self.r
        params = [self.fresh("p") for _ in range(r.choice([0, 1, 1, 2, 2, 3, 4, 6]))]
        varargs = self.chance(0.3)
        have = list(params)
        body = ""
        body += "".join(self.stat(have, varargs) for _ in range(r.choice([0, 1, 1, 2, 3])))
        c = r.random()
        if c < 0.55:
            body += "return %s\n" % ", ".join(self.values(have, r.choice([0, 1, 1, 1, 2, 2, 3, 3, 4, 5])))
        elif c < 0.75:
            body += "return %s\n" % self.call(have, varargs)
        elif c < 0.85:
            body += "return %s\n" % ", ".join(self.values(have, r.choice([1, 2])) + [self.call(have, varargs)])
        elif c < 0.90 and varargs:
            body += "return ...\n"
        elif c < 0.95 and params:
            # down a few levels, or to the limit
            limit = r.choice([3, 20, 150, 300])
            body = "if depth > %d then depth = 0 return %s end\ndepth += 1\n" % (limit, ", ".join(self.values(have, 2))) + body + "return %s(%s)\n" % (name, ", ".join(self.values(params, len(params))))
            if self.chance(0.5):
                body = body[:body.rindex("return")] + "local z1, z2 = %s(%s)\ndepth = 0\nreturn z2, z1\n" % (name, ", ".join(self.values(params, len(params))))
        # these lead back here, and with a pcall each level goes on after the last
        if re.search(r"\b(at|self)\b", body) or re.search(r"\b%s\b" % name, body) and "depth > " not in body or self.chance(0.2):
            body = "tick()\n" + body
        return "%s = function(%s)\n%send\n" % (name, ", ".join(params + ["..."] * varargs), body.replace("self(", name + "(").replace("pcall(self", "pcall(" + name))

    def program(self):
        r = self.r
        s = runtime.PRELUDE.replace("@SEED@", "1").replace("@FUEL@", "1500") + HELPERS
        s += "local at, leaf, %s = O, %s\n" % (", ".join("f%d" % k for k in range(1, self.count + 1)), r.choice(LEAVES))
        for k in range(1, self.count + 1):
            self.at = k
            s += self.function("f%d" % k)
        self.at = self.count + 1
        s += "at = f%d\n" % r.randrange(1, self.count + 1)
        n = r.choice([5, 12, 30, 80])
        last = "f%d" % self.count
        inner = []
        body = "".join(self.stat(inner, False) for _ in range(r.choice([0, 1, 2]))).replace("self(", last + "(").replace("pcall(self", "pcall(" + last).replace("return\n", "break\n")
        if self.chance(0.3):  # the functions are made anew, while machine code of the ones before is there
            body += "if i == %d then\n%send\n" % (r.randrange(1, n + 1), self.function(last))
        call = r.choice(["say(pcall(%s, %s))\n", "say(pcall(%s, %s))\n", "say(pcall(function() local a, b, c = %s(%s) return c, b, a end))\n", "say(xpcall(%s, function(e) return cap(e), debug.traceback(\"\", 2) end, %s))\n", "say(pcall(function(...) return %s(...) end, %s))\n"]) % (last, ", ".join(self.values(["i"], r.choice([1, 2, 4]))))
        if self.chance(0.35):
            call = "local co = coroutine.create(%s)\nfor round = 1, 4 do\nsay(coroutine.resume(co, i, round))\nif costatus(co) == \"dead\" then break end\nend\n%s" % (last, r.choice(["", "say(debug.traceback(co))\n", "say(coroutine.close(co))\n"]))
        s += "for n = 1, %d do\ni = n\nlocal ok, e = pcall(function()\n%s%send)\nif not ok then say(e) end\nend\n" % (n, "while true do\n%sbreak\nend\n" % body, call)
        return s + "say(\"end\", depth, T)\n"


def program(rng, size=None):
    return Calls(rng).program().encode("utf-8")
