"""Coroutines that are resumed again and again, and protected calls, both of which machine code does by itself.

A few workers yield in loops: directly, from a function or a protected call below, from a metamethod or an iterator, or while they
resume another worker. Drivers resume them with other numbers of values than expected, up to more than machine code passes on.
At some of the rounds something else happens: an error, a deep recursion that moves the stack, a collection, many new threads, a
look at a stack, a coroutine that is closed or resumes itself. Upvalues of a coroutine that waits are used from outside.
"""

import runtime

VALUES = ["1", "2.5", "-3", '"s"', "nil", "true", "false", "T", "O", "vector.one", "2^40", "0/0", "round", "round", "round * 2"]
HANDLERS = ["function(e) return cap(e) end", "function(e) return cap(e), round end", "function(e) error(\"again\") end", "function(...) return select(\"#\", ...), ... end", "debug.traceback", "tostring", "function() end", "nil", "O", "print and type",
            "function(e) collectgarbage() return {cap(e)} end", "function(e) down(60) return cap(e) end"]

HELPERS = r"""local T, many, huge = {4, 5, 6}, table.create(100, 7), table.create(4000, 2)
local O = setmetatable({ n = 1 }, { __call = function(self, a, b) return b, a end })
local round, lines, kept = 0, 0, {}
local function say(...)
	lines += 1
	if lines > 250 then return ... end
	local seen, r = { n = 0 }, {}
	for j = 1, math.min(select("#", ...), 24) do r[j] = show(cap((select(j, ...))), seen, 2) end
	print(lines, select("#", ...), concat(r, " "))
	return ...
end
local function down(n, ...) if n <= 0 then return ... end return (down(n - 1, n, ...)) end
local function add(...) local s = 0 for j = 1, select("#", ...) do local x = select(j, ...) s += if type(x) == "number" and x == x then x else 1 end return s end
"""


class Switches:
    def __init__(self, rng):
        self.r = rng
        self.n = 0
        self.workers = rng.choice([1, 2, 2, 3, 4])
        self.at = 0  # number of the worker that is written, which only resumes the ones before it

    def chance(self, p):
        return self.r.random() < p

    def fresh(self, prefix="v"):
        self.n += 1
        return prefix + str(self.n)

    def value(self, have):
        return self.r.choice(have) if have and self.chance(0.55) else self.r.choice(VALUES)

    def values(self, have, varargs=False):
        r = self.r
        c = r.random()
        found = [self.value(have) for _ in range(r.choice([0, 1, 1, 1, 2, 2, 3, 4]) if c < 0.93 else r.choice([15, 17, 18, 19, 20, 21, 22, 30]))]
        c = r.random()
        if varargs and c < 0.3:
            found.append("...")
        elif c < 0.06:
            found.append("table.unpack(many, 1, %d)" % r.choice([1, 14, 16, 17, 18, 19, 20, 21, 40, 100]))
        elif c < 0.07:
            found.append("table.unpack(huge)")
        return ", ".join(found)

    def behind(self, args):
        return ", " + args if args else ""

    def bind(self, expression, have, assign=0.2):
        """A statement that uses 0 to 5 results, or all of them, of the expression."""
        r = self.r
        c = r.random()
        if c < 0.12:
            return expression + "\n"
        if c < 0.25:
            return "say(%s)\n" % expression
        if c < 0.32:
            return "total += add(%s)\n" % expression
        if c < 0.36:
            return "T = {%s}\n" % expression
        if c < 0.36 + assign and have:
            names = r.sample(have, min(len(have), r.choice([1, 1, 2, 3])))
            return "%s = %s\n" % (", ".join(names), expression)
        names = [self.fresh() for _ in range(r.choice([1, 2, 2, 3, 3, 4, 6]))]
        have += names
        return "local %s = %s\n" % (", ".join(names), expression)

    def target(self, have, varargs, d):
        """A function to protect, with its arguments."""
        r = self.r
        c = r.random()
        if c < 0.55:
            return "h%d" % r.randrange(1, 4), self.values(have, varargs)
        if c < 0.75 and d < 2:
            inner = list(have)
            return "function(...)\n%s%send" % (self.stat(inner, True, d + 1), self.leave(inner, True)), self.values(have, varargs)
        return r.choice(["coroutine.yield", "select", "error", "O", "nil", "type", "pcall", "coroutine.resume", "down", "say", "string.rep", "setmetatable", "table.unpack"]), self.values(have, varargs)

    def protect(self, have, varargs, d):
        r = self.r
        f, a = self.target(have, varargs, d)
        c = r.random()
        if c < 0.60:
            return "pcall(%s%s)" % (f, self.behind(a))
        if c < 0.90:
            return "xpcall(%s, %s%s)" % (f, r.choice(HANDLERS), self.behind(a))
        if c < 0.95:
            return "pcall(pcall, %s%s)" % (f, self.behind(a))
        return "pcall(xpcall, %s, %s%s)" % (f, r.choice(HANDLERS), self.behind(a))

    def resume(self, have, varargs):
        """Resumes a worker with a smaller number than the one that is written."""
        r = self.r
        if self.at < 2:
            return "add(%s)" % self.values(have, varargs)
        k = r.randrange(1, self.at)
        a = self.values(have, varargs)
        if self.chance(0.25):
            return "wrapped(%d)(%s)" % (k, a)
        return r.choice(["again(%d%s)", "coroutine.resume(live(%d)%s)", "coroutine.resume(live(%d)%s)", "pcall(wrapped(%d)%s)"]) % (k, self.behind(a))

    def event(self, have):
        r = self.r
        x = r.choice(have) if have else "total"
        k = r.randrange(1, self.workers + 1)
        what = r.choice(["error(\"stop\")", "error(\"stop\", 2)", "error({round})", "error()", "error(O)", "collectgarbage()", "collectgarbage()", "down(%d)" % r.choice([10, 50, 150]), "say(select(\"#\", table.unpack(huge)))", "say(debug.traceback(\"at\", 1))", "say(debug.info(1, \"sl\"))", "say(debug.info(2, \"nl\"))",
                         "for j = 1, %d do kept[j] = coroutine.wrap(function(a) local b = coroutine.yield(a) return b end) kept[j](j) end" % r.choice([5, 40, 200]), "table.clear(kept)", "say(coroutine.isyieldable(), costatus(coroutine.running()))", "say(pcall(coroutine.close, co[%d]))" % k, "co[%d] = nil" % k, "say(co[%d] and debug.traceback(co[%d]))" % (k, k),
                         "say(coroutine.resume(coroutine.running(), 1))", "say(coroutine.resume(co[%d] or coroutine.create(say)))" % k, "%s = \"changed\"" % x, "%s = nil" % x, "return", "return %s" % x, "return 1, 2, 3, 4", "say(coroutine.yield(%s))" % x, "say(co[%d] and costatus(co[%d]))" % (k, k), "say(table.sort({2, 1, 3}, function(a, b) %s return a < b end))" % r.choice(["down(5)", "coroutine.yield(a)", "error(a)"]),
                         "say((string.gsub(\"ab\", \"%%w\", function(c) return %s end)))" % r.choice(["coroutine.yield(c)", "down(3, c)", "add(again(%d, c))" % k])])
        return "if round %s %d then %s end\n" % (r.choice(["==", "==", "% 5 ==", "% 3 ==", ">"]), r.choice([0, 1, 2, 3, 4, 7, 11, 23, 50]), what)

    def stat(self, have, varargs, d=0):
        r = self.r
        c = r.random()
        if c < 0.30:
            return self.bind("coroutine.yield(%s)" % self.values(have, varargs), have)
        if c < 0.42:
            return self.bind(self.protect(have, varargs, d), have)
        if c < 0.52:
            return self.bind(self.resume(have, varargs), have)
        if c < 0.60:
            return self.bind("h%d(%s)" % (r.randrange(1, 4), self.values(have, varargs)), have)
        if c < 0.70 and d < 2:
            v = self.fresh("q")
            head = r.choice(["for %s = 1, %d do\n" % (v, r.choice([2, 5, 12])), "for %s in {5, 6, 7} do\n" % v, "for %s in coroutine.wrap(function(a, b) for j = 1, %d do a, b = coroutine.yield(j, a, b) end end) do\n" % (v, r.choice([3, 9])), "for %s in function(s, j) coroutine.yield(j) if j < 4 then return j + 1 end return nil end, 1, 1 do\n" % v])
            inner = have + [v]
            return head + "tick()\n" + self.stat(inner, varargs, d + 1) + ("if round %% %d == 1 then break end\n" % r.choice([2, 7]) if self.chance(0.2) else "") + "end\n"
        if c < 0.82:
            return self.event(have)
        if c < 0.88:
            return "total += %s\n" % r.choice(["1", "round", "add(%s)" % self.values(have, varargs)])
        if c < 0.95 and have:
            # an upvalue on the stack of this coroutine that others use
            x, y = r.choice(have), self.fresh("u")
            return "local %s = %s\nshared[%d] = function(z) if z then %s = z end return %s end\n" % (y, x, r.randrange(1, 4), y, y) + self.bind("coroutine.yield(%s)" % y, have) + "say(%s)\n" % y
        return "say(shared[%d] and shared[%d](%s))\n" % ((lambda k: (k, k, self.value(have)))(r.randrange(1, 4)))

    def leave(self, have, varargs):
        r = self.r
        c = r.random()
        if c < 0.55:
            return "return %s\n" % self.values(have, varargs)
        if c < 0.65:
            return "return coroutine.yield(%s)\n" % self.values(have, varargs)
        if c < 0.72:
            return "return %s\n" % self.protect(have, varargs, 2)
        if c < 0.78:
            return "error(%s)\n" % r.choice(["\"end\"", "round", "\"end\", 2", "nil", "T"])
        return ""

    def function(self, head, loop):
        r = self.r
        params = [self.fresh("p") for _ in range(r.choice([0, 1, 1, 2, 3, 5]))]
        varargs = self.chance(0.25)
        have = list(params)
        body = "local total = 0\ntick()\n"
        if loop:
            body += "".join(self.stat(have, varargs) for _ in range(r.choice([0, 0, 1])))
            inner = list(have)
            body += r.choice(["while true do\n", "for step = 1, %d do\n" % r.choice([3, 10, 40, 300]), "for step = 1, 1000 do\n"]) + "tick()\n" + "".join(self.stat(inner, varargs) for _ in range(r.choice([1, 1, 2, 3])))
            body += self.bind("coroutine.yield(%s)" % self.values(inner, varargs), inner, 0.6) if self.chance(0.7) else ""
            body += "end\n"
        else:
            body += "".join(self.stat(have, varargs) for _ in range(r.choice([0, 1, 1, 2])))
        return "%s(%s)\n%s%send\n" % (head, ", ".join(params + ["..."] * varargs), body, self.leave(have, varargs))

    def program(self):
        r = self.r
        s = runtime.PRELUDE.replace("@SEED@", "1").replace("@FUEL@", str(r.choice([300, 1500, 4000]))) + HELPERS
        s += "local total, shared, work, co, wraps = 0, {}, {}, {}, {}\n"
        s += "local function live(k) if not co[k] or costatus(co[k]) == \"dead\" then co[k] = coroutine.create(work[k]) end return co[k] end\n"
        s += "local function again(k, ...) return coroutine.resume(live(k), ...) end\n"
        s += "local function wrapped(k) if not wraps[k] or round % 16 == 0 then wraps[k] = coroutine.wrap(work[k]) end return wraps[k] end\n"
        s += "local h1, h2, h3\n"
        for k in range(1, 4):
            s += self.function("h%d = function" % k, False)
        for k in range(1, self.workers + 1):
            self.at = k
            s += self.function("work[%d] = function" % k, True)
        self.at = self.workers + 1
        n = r.choice([4, 12, 30, 80, 200])
        have = []
        body = "".join(self.stat(have, False) if self.chance(0.4) else self.bind(self.resume(have, False), have) for _ in range(r.choice([1, 1, 2, 3])))
        if self.chance(0.3):
            body += "if round %% %d == 0 then say(shared[%d] and shared[%d](round)) end\n" % (r.choice([2, 5]), *[r.randrange(1, 4)] * 2)
        s += "local function drive()\nfor n = 1, %d do\nround = n\n" % n + r.choice(["%s", "%s", "local ok, e = pcall(function()\n%send)\nif not ok then say(e) end\n"]) % body + "end\nend\n"
        # a yield of the main script ends the program
        direct = "yield" not in body and "h1" not in body and "h2" not in body and "h3" not in body or self.chance(0.1)
        s += r.choice(["say(pcall(drive))\n", "for j = 1, 3 do say(xpcall(drive, function(e) return cap(e), #debug.traceback() > 0 end)) end\n"] if direct and self.chance(0.6) else
                      ["local main = coroutine.wrap(drive)\nfor j = 1, 100 do say(pcall(main, j)) end\n", "local main = coroutine.create(drive)\nfor j = 1, 100 do say(coroutine.resume(main, j)) end\n"])
        return s + "for j = 1, 4 do say(co[j] and costatus(co[j]), shared[j] and shared[j]()) end\nsay(\"end\", total, T)\n"


def program(rng, size=None):
    return Switches(rng).program().encode("utf-8")
