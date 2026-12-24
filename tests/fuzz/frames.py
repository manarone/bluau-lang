"""Programs in which functions enter each other in every way that there is, several levels deep.

A few functions form a graph. An edge is a plain call with too few or too many arguments, a tail call, pcall, a coroutine that
yields, ends or fails, or a metamethod behind an operator, an index, a loop, table.sort or string.gsub. What a function holds in
its registers has to survive what it enters, so it is shown again afterwards. Fuel ends the recursion.
"""

import runtime

ARITH = {"__add": "%s + %s", "__sub": "%s - %s", "__mul": "%s * %s", "__div": "%s / %s", "__idiv": "%s // %s", "__mod": "%s %% %s", "__pow": "%s ^ %s", "__concat": "%s .. %s"}
VALUES = ["-1/823543", "1", "2.5", "-3", '"s"', "nil", "true", "false", "{1, 2}", "vector.one", "2^40", '"long" .. count', "0/0"]

HELPERS = r"""local count = 0
local function note(...)
	local seen, r = { n = 0 }, {}
	for j = 1, math.min(select("#", ...), 20) do r[j] = show(cap((select(j, ...))), seen, 2) end
	count += 1
	if count < 250 then print(count, concat(r, " ")) end
end
local many = table.create(300, 7)
local M = {}
local function object(n) return setmetatable({ n = n }, M) end
local X, Y = object(1), object(2)
local co = {}
-- resumes a coroutine that is kept, and a new one once that has ended
local function step(i, f, ...)
	if not co[i] or costatus(co[i]) == "dead" then co[i] = coroutine.create(f) end
	return coroutine.resume(co[i], ...)
end
"""


class Frames:
    def __init__(self, rng, size):
        self.r = rng
        self.size = size
        self.n = 0
        self.count = rng.choice([2, 3, 4, 6])
        self.events = {}

    def chance(self, p):
        return self.r.random() < p

    def fresh(self, prefix="v"):
        self.n += 1
        return prefix + str(self.n)

    def value(self, have):
        r = self.r
        return r.choice(have) if have and self.chance(0.6) else r.choice(VALUES)

    def args(self, have, varargs):
        r = self.r
        found = [self.value(have) for _ in range(r.choice([0, 1, 2, 2, 3, 5]))]
        if varargs and self.chance(0.4):
            found.append("...")
        elif self.chance(0.05):
            found.append("table.unpack(many)")
        return ", ".join(found)

    def enter(self, have, varargs):
        """An expression that enters another function."""
        r = self.r
        f = "f%d" % r.randrange(1, self.count + 1)
        a = self.args(have, varargs)
        more = ", " + a if a else ""
        x, y = r.choice([("X", "Y"), ("X", "X"), ("X", "1"), ("2", "Y"), ("X", '"s"')])
        event = r.choice(list(ARITH))
        c = self.fresh("c")
        return r.choice([
            lambda: "%s(%s)" % (f, a), lambda: "%s(%s)" % (f, a), lambda: "(%s(%s))" % (f, a), lambda: "pcall(%s%s)" % (f, more), lambda: "pcall(%s%s)" % (f, more), lambda: "xpcall(%s, function(e) return cap(e), %s end%s)" % (f, r.choice(["1", "debug.info(2, \"l\")", "f1(e)"]), more),
            lambda: "coroutine.resume(coroutine.create(%s)%s)" % (f, more), lambda: "coroutine.wrap(%s)(%s)" % (f, a), lambda: "step(%d, %s%s)" % (r.randrange(3), f, more), lambda: "step(%d, %s%s)" % (r.randrange(3), f, more),
            lambda: ARITH[event] % (x, y), lambda: ARITH[event] % (x, y), lambda: ARITH[event] % (x, y), lambda: "(X %s Y)" % r.choice(["<", "<=", ">", ">=", "==", "~="]), lambda: "#X", lambda: "-X", lambda: "X(%s)" % a, lambda: "X[%s]" % r.choice(["1", '"key"', "count", "Y"]), lambda: "X.key", lambda: "X:method(%s)" % a,
            lambda: "tostring(X)", lambda: "pcall(table.sort, {3, 1, 2}, function(a, b) %s(%s) return a < b end)" % (f, a.replace("...", "a")), lambda: "pcall(string.gsub, \"ab\", \"%%w\", function(c) return (%s(c)) end)" % f, lambda: "pcall(table.sort, {Y, X, Y})",
            lambda: "string.gsub(\"ab\", \"%w\", X)" if self.chance(0.3) else "select(\"#\", %s(%s))" % (f, a), lambda: "select(2, %s(%s))" % (f, a), lambda: "math.max(1, (%s(%s)) and 2 or 3)" % (f, a), lambda: "{%s(%s)}" % (f, a), lambda: "{%s(%s), %s(%s)}" % (f, a, f, a),
            lambda: "(function(...) return %s(...) end)(%s)" % (f, a), lambda: "table.pack(pcall(pcall, %s%s))" % (f, more), lambda: "pcall(coroutine.wrap(%s)%s)" % (f, more), lambda: "pcall(step, %d, %s%s)" % (r.randrange(3), f, more),
        ])()

    def leave(self, have, varargs):
        """What ends a function."""
        r = self.r
        c = r.random()
        if c < 0.30:
            return "return %s\n" % ", ".join(self.value(have) for _ in range(r.choice([0, 1, 1, 2, 3, 6])))
        if c < 0.55:
            return "return %s\n" % self.enter(have, varargs)
        if c < 0.62:
            return "return %s, %s\n" % (self.value(have), self.enter(have, varargs))
        if c < 0.70:
            return "error(%s)\n" % r.choice(['"failed"', '"failed", 2', '"failed", 0', "{ code = 1 }", "nil", "X", '"failed", 3'])
        if c < 0.76 and varargs:
            return "return ...\n"
        if c < 0.82:
            return "return coroutine.yield(%s)\n" % self.args(have, varargs)
        return ""

    def stat(self, have, varargs):
        r = self.r
        self.size -= 1
        c = r.random()
        if c < 0.45:
            names = [self.fresh() for _ in range(r.choice([1, 1, 2, 3]))]
            s = "local %s = %s\n" % (", ".join(names), self.enter(have, varargs))
            have += names
            return s
        if c < 0.55:
            names = [self.fresh() for _ in range(r.choice([1, 2]))]
            s = "local %s = %s\n" % (", ".join(names), self.args(have, varargs) or "nil")
            have += names
            return s
        if c < 0.65:
            return "note(%s)\n" % (self.args(have, varargs) or "count")
        if c < 0.73:
            v = self.fresh()
            inner = have + [v]
            head = r.choice(["for %s = 1, %d do\n" % (v, r.choice([2, 3, 20])), "for %s in {5, 6} do\n" % v, "for %s in X do\n" % v, "for %s in coroutine.wrap(f%d) do\n" % (v, r.randrange(1, self.count + 1)), "for _, %s in f%d, 1, 2 do\n" % (v, r.randrange(1, self.count + 1))])
            return head + "tick()\n" + self.stat(inner, varargs) + ("if %s then break end\n" % r.choice(inner) if self.chance(0.3) else "") + "end\n"
        if c < 0.80:
            return "if %s then\n%s%send\n" % (r.choice(have) if have else "count % 2 == 0", self.stat(list(have), varargs), self.leave(have, varargs) if self.chance(0.5) else "")
        if c < 0.88:
            return r.choice(["coroutine.yield(%s)\n" % self.args(have, varargs), "note(coroutine.yield(%s))\n" % self.args(have, varargs), "note(coroutine.isyieldable())\n"])
        if c < 0.94:
            return r.choice(["collectgarbage()\n", "note(debug.traceback(\"\", 1))\n", "note(debug.info(1, \"nl\"))\n", "note(debug.info(2, \"l\"))\n", "note(select(\"#\", table.unpack(many)))\n", "co[%d] = nil\n" % r.randrange(3), "pcall(coroutine.close, co[%d])\n" % r.randrange(3)])
        if have:
            v = r.choice(have)
            k = self.fresh("k")
            return "local %s = function() %s = %s return %s end\nnote(%s(), %s)\n" % (k, v, self.value(have), v, k, v)
        return "X[count] = count\n"

    def deep(self, f):
        """A recursion of many calls, with something else at its end, that passes and returns different numbers of values."""
        r = self.r
        n = r.choice([5, 40, 190, 198, 199, 200, 201, 250, 3000, 19000, 19990, 19995, 20000, 25000])
        end = r.choice(["return 1, 2, 3", "return", "error(\"deep\")", "error({ code = n })", "error(\"deep\", 2)", "return coroutine.yield(n)", "collectgarbage() return 7", "return #debug.traceback() > 0, debug.info(1, \"nl\")", "return pcall(f1, 1, 2)", "return %s(n)" % f, "return debug.info(3, \"nl\")", "return X + 1"])
        params, again, back = r.choice([("n", "n - 1", "%s"), ("n, a, b", "n - 1, b", "%s"), ("n, a", "n - 1, a, 1, 2, 3", "%s"), ("n, ...", "n - 1, ...", "%s"), ("n, ...", "n - 1, n, ...", "%s") if n < 250 else ("n", "n - 1", "%s"), ("n", "n - 1", "(%s)"), ("n", "n - 1", "1 + %s"), ("n, a, b, c, d, e", "n - 1, n", "%s, n")])
        call = "g(%s)" % again
        if n <= 250:
            call = r.choice([call, call, "pcall(g, %s)" % again, "coroutine.wrap(g)(%s)" % again, "g2(%s)" % again, "select(2, pcall(g, %s))" % again])
        use = r.choice(["return " + back % call, "local x, y = %s return x, y, n" % call, "local x = %s if x then return x end return n" % call])
        s = "do\nlocal g2\nlocal function g(%s)\nif n <= 0 then %s end\n%s\nend\n" % (params, end if end.startswith("return") or end.startswith("error") else "do %s end" % end, use)
        s += "g2 = function(n, ...) local a, b, c = g(n, ...) return a, b, c end\n"
        return s + "for i = 1, %d do note(\"deep\", %s) end\nend\n" % (r.choice([1, 3, 12]) if n < 3000 else 2, r.choice(["pcall(g, %d, 5)" % n, "pcall(g, %d)" % n, "coroutine.resume(coroutine.create(g), %d, X)" % n, "pcall(function() return (g(%d)) end)" % n]))

    def function(self, name, assign=False):
        r = self.r
        params = [self.fresh("p") for _ in range(r.choice([0, 1, 2, 2, 3, 5]))]
        varargs = self.chance(0.3)
        have = list(params)
        body = "tick()\n"
        for _ in range(r.choice([1, 1, 2, 2, 3])):
            body += self.stat(have, varargs)
        if have and self.chance(0.6):
            body += "note(%s)\n" % ", ".join(r.sample(have, min(len(have), 5)))
        body += self.leave(have, varargs)
        return "%sfunction %s(%s)\n%send" % ("" if assign else "", name, ", ".join(params + ["..."] * varargs), body)

    def program(self):
        r = self.r
        s = runtime.PRELUDE.replace("@SEED@", "1").replace("@FUEL@", str(r.choice([40, 120, 400, 1500]))) + HELPERS
        s += "local %s\n" % ", ".join("f%d" % i for i in range(1, self.count + 1))
        for i in range(1, self.count + 1):
            s += self.function("f%d" % i) + "\n"
        for event in list(ARITH) + ["__eq", "__lt", "__le", "__len", "__unm", "__call", "__index", "__newindex", "__tostring", "__iter"]:
            if self.chance(0.85):
                s += "M.%s = %s\n" % (event, r.choice(["f%d" % r.randrange(1, self.count + 1), self.function("")]) if event != "__iter" or self.chance(0.5) else "function(t) return f%d, t, 1 end" % r.randrange(1, self.count + 1))
        if self.chance(0.4):
            s += "fuel = 300\n" + self.deep("f%d" % r.randrange(1, self.count + 1))
        n = r.choice([1, 2, 5, 20])
        f = "f%d" % r.randrange(1, self.count + 1)
        s += "for i = 1, %d do\n" % n
        if self.chance(0.5):
            s += "fuel = %d\n" % r.choice([30, 100])
        s += r.choice(["note(i, pcall(%s, i, X))\n" % f, "note(i, pcall(%s))\n" % f, "note(i, step(9, %s, i))\n" % f, "note(i, pcall(function() return %s end))\n" % self.enter(["i"], False), "note(i, pcall(function() local a, b = %s note(a, b, i) end))\n" % self.enter(["i"], False)])
        s += "end\nnote(count, costatus(co[9] or coroutine.create(print)))\n"
        return s


def program(rng, size=None):
    return Frames(rng, size or 30).program().encode("utf-8")
