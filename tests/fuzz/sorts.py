"""Sorting by random order functions, which decides where equal elements end up.

`table.sort` calls most order functions only in theory: it reads them as formulas, runs them in the loop of the interpreter, or
calls them, and has to end up with upstream's order in every case, also for order functions that contradict themselves, fail in
the middle, or change what they compare.
"""

import runtime

HELPERS = r"""local rank = {}
for i = 0, 40 do rank[i] = (i * 17) % 41 end
local count = 0
local shared = { __index = function(t, k) count += 1 return if k == "x" then 3 else nil end }
local parent = setmetatable({}, { __index = { x = 4, y = 2, s = "inherited" } })
local lessthan = { __lt = function(a, b) return a.id < b.id end, __eq = function(a, b) return true end }
local function sum(t)
	local h = 0
	for i = 1, #t do
		local v = t[i]
		local id = if type(v) == "table" then rawget(v, "id") else v
		local s = tostring(id)
		for j = 1, #s do h = (h * 31 + sbyte(s, j)) % 1000000007 end
	end
	return h
end
local function id(v) return if type(v) == "table" then rawget(v, "id") else #tostring(v) end
local function seen(a, b) count = (count * 31 + id(a) * 7 + id(b)) % 1000000007 end
local function many(n, f) local t = {} for i = 1, n do t[i] = f(i) end return t end
local function sorted(label, t, f)
	local r = { pcall(table.sort, t, f) }
	out(label, r[1], cap(r[2]), sum(t), count)
	pcall(function() table.sort(t, f) end)
	out(label, sum(t), count)
end
"""

NAMES = ["x", "y", "s", "z"]
SIZES = [0, 1, 2, 2, 3, 4, 5, 7, 11, 12, 16, 17, 31, 40, 64, 100, 257]


class Sorts:
    def __init__(self, rng):
        self.r = rng

    def term(self, v, d=0):
        """Something that depends on one argument, written twice the same way for both."""
        r = self.r
        return r.choice([lambda: "@.%s" % r.choice(NAMES), lambda: "@.%s" % r.choice("xy"), lambda: "@.%s" % r.choice("xy"), lambda: "@[%d]" % r.randrange(1, 4), lambda: "#@.s", lambda: "#@.l", lambda: "@.p.x", lambda: "rank[@.x]", lambda: "-@.x", lambda: "(@.z or 0)", lambda: "@.id", lambda: "(@.x and @.y)", lambda: "not @.x",
                         lambda: "@.x %s %s" % (r.choice("+-*/"), r.choice(["2", "0.5", "limit", "@.y"])), lambda: "limit - @.y", lambda: "tostring(@.y)", lambda: "math.abs(@.x - 5)", lambda: "string.len(@.s)", lambda: "@.x % 3", lambda: "@"])()

    def compare(self):
        r = self.r
        t = self.term(0)
        u = t if r.random() < 0.93 else self.term(0)
        a, b = t.replace("@", "a"), u.replace("@", "b")
        if r.random() < 0.3:
            a, b = b, a
        return a, b, r.choice(["<", "<", "<", ">", ">", "<=", ">="])

    def order(self):
        """The body of an order function."""
        r = self.r
        s = ""
        if r.random() < 0.1:
            s += "seen(a, b) "
        elif r.random() < 0.08:
            s += r.choice(["count += 1 ", "if a == b then return false end ", "local t = {a} ", "tick() ", "if count > 40 then error(\"stop\") end count += 1 ", "a.x = a.x ", "limit += 1 ", "table.sort({3, 1, 2}, function(a, b) return a < b end) "])
        for _ in range(r.choice([0, 0, 0, 1, 1, 2])):
            a, b, op = self.compare()
            s += r.choice(["if %s ~= %s then return %s %s %s end " % (a, b, a, op, b), "if %s == %s then return %s %s %s end " % ((a, b) + (lambda c: (c[0], c[2], c[1]))(self.compare()))])
        a, b, op = self.compare()
        last = "%s %s %s" % (a, op, b)
        if r.random() < 0.15:
            c, d, e = self.compare()
            last = r.choice(["%s or (%s == %s and %s %s %s)" % (last, a, b, c, e, d), "not (%s)" % last, "%s and %s %s %s" % (last, c, e, d)])
        return s + "return " + (last if r.random() < 0.96 else r.choice(["true", "false", "nil", "a", "", "%s, 1" % last]))

    def element(self):
        r = self.r
        k, m = r.choice([(4, 3), (20, 5), (1000, 100), (2, 2)])
        rare = r.choice(["", "", "", "if i == 3 then e.x = nil end ", "if i % 7 == 0 then e.x = \"str\" end ", "if i == 5 then e.y = nil setmetatable(e, shared) end ", "e.x = nil setmetatable(e, parent.x and { __index = parent }) ", "if i % 4 == 0 then e.x = 0 / 0 end ", "e.x = setmetatable({ id = i }, lessthan) ", "if i == 9 then e = i end "])
        return "function(i) local e = { %s, i, id = i, x = math.random(0, %d), y = math.random(1, %d), s = \"%s\" .. math.random(1, %d), p = { x = i %% 5 }, l = table.create(i %% 4, 1) } %sreturn e end" % ("i % 3", min(k, 40), m, r.choice(["", "k", "a common prefix of ", "a prefix that is longer than a slot "]), k, rare)

    def plain(self):
        r = self.r
        return "function(i) return %s end" % r.choice(["math.random(1, 9)", "math.random(-1000, 1000) / 7", "-i", "i", "\"k\" .. math.random(1, 50)", "string.rep(\"ab\", math.random(0, 20)) .. math.random(1, 3)", "string.char(math.random(0, 255), math.random(0, 255))", "if i % 5 == 0 then 0 / 0 else math.random(1, 20)", "if i % 2 == 0 then -0 else 0", "if i == 6 then \"x\" else i", "math.random() * 2 ^ math.random(-1000, 1000)"])

    def program(self):
        r = self.r
        s = runtime.PRELUDE.replace("@SEED@", str(r.randrange(1000))).replace("@FUEL@", "20000") + HELPERS + "local limit = %d\n" % r.randrange(0, 20)
        names = []
        for i in range(r.choice([1, 2, 3])):
            names.append("f%d" % i)
            s += "local function f%d(%s) %s end\n" % (i, r.choice(["a, b"] * 12 + ["a, b, c", "a, b, ..."]), self.order())
        for i in range(r.choice([2, 4, 7])):
            n = r.choice(SIZES)
            if r.random() < 0.3:
                s += "sorted(\"plain\", many(%d, %s)%s)\n" % (n, self.plain(), r.choice(["", ", nil", ", function(a, b) %sreturn a %s b end" % (r.choice(["", "", "seen(a, b) "]), r.choice(["<", ">", "<=", "=="]))]))
            else:
                f = r.choice(names)
                s += "sorted(\"%s\", many(%d, %s), %s)\n" % (f, n, self.element(), f)
            if r.random() < 0.2:
                s += "limit = %d\n" % r.randrange(0, 9)
        return s


def program(rng, size=None):
    return Sorts(rng).program().encode("utf-8")
