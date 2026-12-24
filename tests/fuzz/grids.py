"""Loops over arrays and rows of a matrix, whose arrays and indexes machine code keeps in registers.

A few functions with one to three loops read and write neighbours like `a[i - 1]`, whole rows and elements of rows. They become hot with
ordinary data. Then come the arguments for which that isn't enough: limits near 2^31, fractions and steps that count down, arrays with holes,
the same array twice, and rows that are missing, too short, frozen or have a metatable. Arrays and rows change places in the loop, grow or are
replaced. After each call all data is shown, also if the loop ended with an error.
"""

import runtime

LIMITS = [("1", "n", "1"), ("1", "n", "1"), ("2", "n - 1", "1"), ("n", "1", "-1"), ("n - 1", "2", "-1"), ("1", "n", "2"), ("n", "1", "-2"), ("0", "n + 1", "1"), ("-2", "3", "1"), ("0.5", "n", "1"), ("1", "n - 0.5", "1"), ("1.5", "4.5", "0.5"), ("1", "3", "0.25"), ("n + 0.5", "1", "-1"),
          ("2147483645", "2147483649", "1"), ("2147483649", "2147483645", "-1"), ("2147483647", "2147483648", "1"), ("-2147483650", "-2147483646", "1"), ("4294967294", "4294967298", "1"), ("9007199254740985", "9007199254740991", "1"), ("1", "0/0", "1"), ("0/0", "3", "1"), ("1", "3", "0/0"), ("3", "1", "1"),
          ("-0", "3", "1"), ("1", "4", "1"), ("1", "n", "1.0000000001"), ("2^31 - 2", "2^31 + 1", "1"), ("1", "2^31", "2^30"), ("-1", "-4", "-1")]
ITEMS = ["1", "2", "3", "0.5", "-4", "7", "0", "11", "2.25"]
ODD = ["nil", "nil", '"5"', '"x"', "true", "{}", "0/0", "M", "vector.one", "print"]

HELPERS = r"""local M = setmetatable({}, {__add = function() return 100 end, __mul = function() return 7 end, __sub = function() return -1 end, __lt = function() return true end, __index = function(t, k) return k end})
local asked = 0
local function seen(t) return setmetatable({}, {__index = function(_, k) asked += 1 return t[k] end, __newindex = function(_, k, v) asked += 1 t[k] = v end, __len = function() asked += 1 return #t end}) end
local function row(n, f) local t = {} for i = 1, n do t[i] = i * f % 7 end return t end
local function matrix(n, k) local t = {} for i = 1, n do t[i] = row(k, i) end return t end
local function full(t) if type(t) ~= "table" then return tostring(t) end local r, c = {}, 0 for k, v in next, t do c += 1 if c < 40 then r[c] = `{tostring(k)}={if type(v) == "table" then "{" .. (if getmetatable(v) then "m" else "") .. (if table.isfrozen(v) then "f" else "") .. table.concat(v, " ", 1, math.min(rawlen(v), 12)) .. "}" else tostring(v)}` end end return (gsub(`#{rawlen(t)} ` .. concat(r, ","), "0x%x+", "ADDR")) end
"""


class Grids:
    def __init__(self, rng):
        self.r = rng
        self.n = 0

    def chance(self, p):
        return self.r.random() < p

    def fresh(self, prefix):
        self.n += 1
        return prefix + str(self.n)

    def at(self, i):
        """An index near the loop's variable."""
        return self.r.choice([i, i, i, i, i + " - 1", i + " + 1", i + " - 1", i + " + 1", i + " + 2", i + " - 2", "n - " + i, "n + 1 - " + i, i + " * 2", i + " + 0.5", "1", "k", i + " + k", i + " % 3 + 1", "2 * " + i + " - 1"])

    def element(self):
        r = self.r
        c = r.random()
        i = r.choice(self.ints)
        if c < 0.50 or not self.rows and c < 0.72:
            return "%s[%s]" % (r.choice(["a", "a", "b"] + self.arrays), self.at(i))
        if c < 0.72:
            return "%s[%s]" % (r.choice(self.rows), self.at(r.choice(self.ints)))
        return "m[%s][%s]" % (self.at(i), self.at(r.choice(self.ints)))

    def value(self, d=0):
        r = self.r
        c = r.random()
        if c < 0.45 or d > 1:
            return self.element() if self.chance(0.75) else r.choice(["x", "s", "1", "0.5", "2"] + self.ints)
        if c < 0.85:
            return "%s %s %s" % (self.value(d + 1), r.choice(["+", "+", "-", "*", "*"]), self.value(d + 1))
        if c < 0.92:
            return "math.%s(%s, %s)" % (r.choice(["max", "min"]), self.value(d + 1), self.value(d + 1))
        return "(%s or 0)" % self.element()

    def statement(self, d):
        r = self.r
        c = r.random()
        if c < 0.30:
            return "s %s %s\n" % (r.choice(["+=", "+=", "-=", "="]), self.value())
        if c < 0.58:
            return "%s %s %s\n" % (self.element(), r.choice(["=", "=", "=", "+=", "-="]), self.value())
        if c < 0.66:
            p, q = self.element(), self.element()
            return "%s, %s = %s, %s\n" % (p, q, q, p)
        if c < 0.72:
            return r.choice(["a, b = b, a\n", "a = m[%s]\n" % self.at(r.choice(self.ints)), "b = {%s}\n" % self.value(), "m[%s], m[%s] = m[%s], m[%s]\n" % tuple(self.at(self.ints[-1]) for _ in range(4)), "m[%s] = a\n" % self.at(self.ints[-1]), "a, m[1] = m[1], a\n"])
        if c < 0.82:
            return "if %s %s %s then\n%send\n" % (self.value(1), r.choice(["<", "<=", ">", "==", "~="]), self.value(1), self.statement(d) if self.chance(0.7) else r.choice(["break\n", "continue\n", "return s\n"]))
        if c < 0.90:
            return "if %s == %s then %s end\n" % (self.ints[-1], r.choice(["2", "3", "n", "n - 1"]), r.choice(["a[#a + 1] = 9", "a[%s] = nil" % self.at(self.ints[-1]), "table.insert(b, 3)", "table.remove(a)", "m[2] = nil", "a[2] = \"7\"", "table.freeze(a)", "setmetatable(b, getmetatable(M))", "n = 3", "%s = 2" % self.ints[-1], "x = \"2\"", "table.clear(b)", "k = 0.5"] + ["collectgarbage()"] * self.chance(0.2)))
        v = self.fresh("v")
        return "local %s = %s\ns += %s\n" % (v, self.value(), v)

    def loop(self, d=1):
        r = self.r
        i = self.fresh("i")
        lo, hi, step = r.choice(LIMITS[:12]) if d > 1 or self.chance(0.45) else ("lo", "hi", "step")
        if d > 1 and self.chance(0.3):
            lo, hi, step = r.choice([("%s", "%s + 3", "1"), ("%s - 1", "%s + 1", "1"), ("%s + 2", "%s", "-1")])
            lo, hi = lo % self.ints[-1], hi % self.ints[-1]
        head = "for %s = %s, %s%s do\n" % (i, lo, hi, ", " + step if step != "1" or self.chance(0.1) else "")
        arrays, rows = list(self.arrays), list(self.rows)
        s = ""
        if self.chance(0.35):  # a row that stays the same in the loop
            v = self.fresh("r")
            s += "local %s = %s\n" % (v, "m[%s]" % self.at(self.ints[-1]) if self.ints else r.choice(["m[1]", "m[k]", "m[n]"]))
            self.rows.append(v)
        self.ints.append(i)
        body = ""
        if self.chance(0.4):
            v = self.fresh("r")
            body += "local %s = m[%s]\n" % (v, self.at(i))
            self.rows.append(v)
        for _ in range(r.choice([1, 1, 2, 3])):
            body += self.loop(d + 1) if d < 3 and self.chance(0.35) else self.statement(d)
        self.ints.pop()
        self.arrays, self.rows = arrays, rows
        return s + head + body + "end\n"

    def array(self):
        r = self.r
        c = r.random()
        n = r.choice([0, 1, 3, 5, 6, 6, 8, 12])
        if c < 0.55:
            return "{%s}" % ", ".join(r.choice(ITEMS) for _ in range(n))
        if c < 0.75:
            return "{%s}" % ", ".join(r.choice(ITEMS) if self.chance(0.8) else r.choice(ODD) for _ in range(n))
        return r.choice(["table.freeze({1, 2, 3, 4, 5, 6})", "seen({1, 2, 3, 4, 5, 6})", "setmetatable({1, 2, 3, 4}, {__index = {9, 9, 9, 9, 9, 9, 9}})", "setmetatable({1, 2, 3, 4, 5, 6}, {})", "table.create(6)", "table.create(6, 1)", "{[3] = 1, [4] = 2, [5] = 3}", "nil", "5", '"abc"', "{[2147483647] = 1, [2147483648] = 2, [2147483646] = 3}", "{[0] = 1, 2, 3, 4, [-1] = 5}", "buffer.create(8)"])

    def matrix(self):
        r = self.r
        c = r.random()
        if c < 0.35:
            return "matrix(%d, %d)" % (r.choice([3, 6, 6, 8]), r.choice([1, 4, 6, 8]))
        if c < 0.90:  # a row that is something else
            return "(function() local t = matrix(6, 6) t[%d] = %s %s return t end)()" % (r.choice([1, 2, 3, 6]), self.array(), "t[%d] = t[%d]" % (r.randrange(1, 7), r.randrange(1, 7)) if self.chance(0.3) else "")
        return r.choice(["{}", "nil", "seen(matrix(6, 6))", "table.freeze(matrix(6, 6))", "setmetatable(matrix(3, 6), {__index = function() return {1, 1, 1, 1, 1, 1} end})"])

    def program(self):
        r = self.r
        s = runtime.PRELUDE.replace("@SEED@", "1").replace("@FUEL@", "0") + HELPERS
        for k in range(r.choice([1, 2, 3])):
            self.ints, self.arrays, self.rows = [], [], []
            types = self.chance(0.35)
            head = "a%s, b%s, m%s, n%s, k, x, lo, hi, step" % ((": {number}", ": {number}", ": {{number}}", ": number") if types else ("", "", "", ""))
            s += "local function f%d(%s)\nlocal s = 0\n%s%sreturn s, a == b\nend\n" % (k, head, self.loop(), self.loop() if self.chance(0.3) else "")
            usual = r.choice(LIMITS[:7])
            hot = r.choice([1, 3, 40, 300])
            s += "do local a, b, m = row(6, 2), row(6, 3), matrix(6, 6)\nfor i = 1, %d do pcall(f%d, a, b, m, 6, 2, 1.5, %s) if i %% 50 == 0 then a, b, m = row(6, 2), row(6, 3), matrix(6, 6) end end\nout(\"hot\", full(a), full(b), full(m)) end\n" % (hot, k, ", ".join(u.replace("n", "6") for u in usual))
            for _ in range(r.choice([3, 6, 12])):
                lo, hi, step = r.choice(LIMITS)
                n = r.choice(["6", "6", "6", "5", "3", "8", "0", "2.5", "6.5"])
                s += "do local a, b, m = %s, %s, %s\n%sasked = 0\nout(\"call\", pcall(f%d, a, b, m, %s, %s, %s, %s))\nout(\"data\", asked, full(a), full(b), full(m)) end\n" % (
                    self.array(), self.array(), self.matrix(), r.choice(["", "", "", "b = a\n", "if type(m) == \"table\" and not table.isfrozen(m) then m[1] = a end\n"]), k, n, r.choice(["2", "1", "0", "3", "-1", "0.5"]), r.choice(["1.5", "2", '"3"', "nil", "0/0"] if self.chance(0.2) else ["1.5", "2"]),
                    ", ".join(u.replace("n", n) if "n" in u else u for u in (lo, hi, step)))
        return s


def program(rng, size=None):
    return Grids(rng).program().encode("utf-8")
