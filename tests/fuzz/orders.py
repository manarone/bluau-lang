"""Order functions for table.sort that compute more than their answer needs, for elements where that goes wrong.

The functions read keys in front of the comparison, use them only on some paths or not at all, and take branches. Some elements lack a
field, have a key of another type or a metatable that counts, fails or yields. How the call ended, the order of the elements and what the
metamethods saw are shown.
"""

import runtime

HELPERS = r"""local seen, U, N, S = {}, {k = 1, none = nil, v = 2, sub = {v = 3}}, nil, "s"
local function note(name, k) if #seen < 60 then seen[#seen + 1] = name .. ":" .. tostring(k) end return #seen end
local Counts = {__index = function(t, k) note("index", k) return rawget(t, "id") end, __lt = function(a, b) note("lt", rawget(a, "id")) return rawget(a, "id") < rawget(b, "id") end, __le = function(a, b) note("le", 0) return rawget(a, "id") <= rawget(b, "id") end,
	__len = function(t) note("len", t.id) return t.id end, __unm = function(t) note("unm", 0) return 1 end, __add = function(a, b) note("add", 0) return 1 end, __eq = function(a, b) note("eq", 0) return true end, __sub = function() return 2 end, __mul = function() return 3 end}
local Fails = {__index = function(t, k) if k == "none" or k == "v" then error("no field " .. k, 0) end return nil end}
local Yields = {__index = function(t, k) return coroutine.yield(k) end}
local Inherits = {__index = {v = 5, none = 6, sub = {v = 7}}}
local Leads = {}  -- to the table that is sorted
-- changes what the order function uses while the sort runs
local Changes = {__index = function(t, k) note("change", k) U.v = (tonumber(U.v) or 0) + 1 if #seen % 3 == 0 then U.none = {x = 1} N = 5 elseif #seen % 3 == 1 then U.none = nil N = nil end return if k == "v" then U.v else nil end}
-- calls that the compiler can put in place, and calls that it can't
local function subkey(x) return x.sub.v end
local function safekey(x) return x.v or 0 end
local function keyed(x) note("call", x.id) return x.k end
local function failing(x) if x.none then error("has none", 0) end return x.k end
local function yielding(x) if #seen % 4 == 3 then coroutine.yield(1) end return x.k end
local function names(list) local r = {} for i = 1, #list do local x = list[i] r[i] = if type(x) == "table" then tostring(rawget(x, "id")) else tostring(x) end return concat(r, " ") end
"""


class Orders:
    def __init__(self, rng):
        self.r = rng
        self.n = 0
        self.plain = False

    def chance(self, p):
        return self.r.random() < p

    def fresh(self):
        self.n += 1
        return "x%d" % self.n

    def key(self, side):
        """Something that depends on one argument, or on none."""
        r = self.r
        if side == "u":
            return r.choice(["U.k", "U.v", "U.none", "U.sub.v", "U.none.x", "N", "N.x", "#list", "list[1]", "U.list[2]", "list.none", "S", "1", "#S", "#N", "#U", "-N", "U.k + 1", "N + 1"])
        if self.plain:
            return r.choice([side, side, "-%s" % side, "%s + 1" % side, "%s * 2" % side, "#%s" % side, "%s.x" % side, "%s - U.k" % side, "list[%s]" % side, "list[%s]" % side, "#list - %s" % side, "U.list[%s]" % side])
        return r.choice(["%s.k", "%s.k", "%s.k", "%s.v", "%s.v", "%s.name", "%s.sub.v", "%s.sub", "%s.none", "%s.none.x", "#%s.name", "#%s.none", "#%s", "-%s.v", "%s.v + 1", "%s.k * 2", "%s.name.x", "%s[1]", "%s.v or 0", "%s.sub and %s.sub.v", "%s.k + %s.v", "(%s.v or 9) - 1", "%s[U.k]", "%s[S]", "list[%s.k]", "%s.list", "#%s.list", "%s.list[1]", "subkey(%s)", "safekey(%s)", "keyed(%s)", "failing(%s)", "yielding(%s)" if self.chance(0.3) else "%s.k"]).replace("%s", side)

    def compare(self, a, b):
        return "%s %s %s" % (a, self.r.choice(["<", "<", "<", ">", "<=", "==", "~="]), b)

    def pair(self, names):
        """The same key of both arguments, or two that don't fit."""
        if names and self.chance(0.4):
            return self.r.choice(names)
        k = self.key("a")
        return (k, k.replace("a.", "b.").replace("a[", "b[").replace("(a)", "(b)") if not self.plain else k.replace("a", "b", 1) if k != "a" else "b") if self.chance(0.9) else (k, self.key("b"))

    def answer(self, names):
        r = self.r
        a, b = self.pair(names)
        good = "%s %s %s" % (a, r.choice(["<", "<", ">"]), b)
        return r.choice([good, good, good, good, "not (%s)" % self.compare(a, b), "%s and %s" % (good, self.compare(*self.pair(names))), "%s or %s" % (good, self.compare(*self.pair(names))), "(%s or 0) < (%s or 0)" % (a, b), "if %s then %s else %s" % (self.compare(*self.pair(names)), good, "a.id < b.id" if not self.plain else "a < b"), "false"])

    def stats(self, names, d=0):
        r, s = self.r, ""
        for _ in range(r.choice([0, 1, 1, 1, 2, 3])):
            c = r.random()
            if c < 0.45:  # values that may never be used
                x, y = self.fresh(), self.fresh()
                a, b = self.pair([])
                s += r.choice(["local %s, %s = %s, %s\n" % (x, y, a, b), "local %s = %s local %s = %s\n" % (x, a, y, b)])
                names.append((x, y))
            elif c < 0.55:
                s += "local %s = %s\n" % (self.fresh(), self.key(r.choice(["a", "b", "u", "u"])))
            elif c < 0.62:
                s += "local %s = %s\n" % (self.fresh(), self.compare(*self.pair(names)))
            elif c < 0.75:
                a, b = self.pair(names)
                s += "if %s ~= %s then return %s < %s end\n" % (a, b, a, b)
            elif c < 0.95 and d < 2:
                s += "if %s then\n%s%send\n" % (r.choice([self.compare(*self.pair(names)), self.key(r.choice("abu")), "not %s" % self.key(r.choice("ab"))]), self.stats(list(names), d + 1), self.leave(names) if self.chance(0.6) else "")
            elif self.chance(0.3):
                s += r.choice(["U.v = 1\n", "note(\"called\", 1)\n"])
        return s

    def leave(self, names):
        """The answer, sometimes with more results."""
        return "return %s%s\n" % (self.answer(names), ", " + self.key(self.r.choice("abu")) if self.chance(0.12) else "")

    def behind(self, names):
        """The comparison first, then something else that may fail, then the answer."""
        r = self.r
        return "local answer = %s\nlocal %s = %s\n%sreturn answer\n" % (self.answer(names), self.fresh(), self.key(r.choice("abu")), r.choice(["", "", "if %s then return false end\n" % self.compare(*self.pair(names))]))

    def element(self, i):
        r = self.r
        if self.plain:
            return r.choice(["%d" % r.randrange(20)] * 12 + ["%s" % x for x in ("0.5", "0/0", "-0", "2^53", "nil or 3", '"7"')] if self.numbers else ['"%s"' % r.choice(["a", "b", "ab", "abc", "zz", "", "longer than eight", "longer than eight!"])] * 12 + ["1"])
        fields = ["id = %d" % i, "k = %s" % r.choice([str(r.randrange(6))] * 9 + ["nil"] + ['"s"'] * self.chance(0.1))]
        for f, values in (("v", ["1", "2", "3", "4.5"]), ("name", ['"a"', '"b"', '"abc"', '"b"']), ("sub", ["{v = %d}" % r.randrange(4), "{}", "{v = %d}" % r.randrange(4)])):
            if self.chance(self.complete):
                fields.append("%s = %s" % (f, r.choice(values)))
        t = "{%s}" % ", ".join(fields)
        return "setmetatable(%s, %s)" % (t, r.choice(["Counts", "Counts", "Fails", "Inherits", "Changes", "Leads", "Yields" if self.chance(0.3) else "Inherits"])) if self.chance(self.special) else t

    def program(self):
        r = self.r
        s = runtime.PRELUDE.replace("@SEED@", "1").replace("@FUEL@", "3000") + HELPERS
        for case in range(r.choice([2, 4, 8])):
            self.plain, self.numbers = self.chance(0.25), self.chance(0.6)
            self.complete, self.special = r.choice([1, 1, 0.95, 0.8]), r.choice([0, 0, 0, 0.1, 0.5, 1])
            names = []
            body = self.stats(names)
            f = "function(a, b)\n%s%send" % (body, self.behind(names) if self.chance(0.2) else self.leave(names))
            n = r.choice([0, 1, 2, 3, 5, 9, 20, 40])
            s += "do\nlocal list\nlocal f = %s\nlist = {%s}\nU.list = list Leads.__index = list\n" % (f, ", ".join(self.element(i) for i in range(n)))
            if self.chance(0.15):
                s += "for i, x in list do if type(x) == \"table\" then rawset(x, \"list\", list) end end\n"
            if self.chance(0.15):
                s += r.choice(["list[#list + 3] = list[1]\n", "list[#list] = nil\n", "for i = 1, 5 do list[#list + 1] = list[1] end for i = 1, 5 do list[#list] = nil end\n", "setmetatable(list, Leads)\n", "table.freeze(list)\n"])
            s += r.choice(["print(%d, pcall(table.sort, list, f))\n" % case, "print(%d, pcall(table.sort, list, f))\n" % case, "print(%d, pcall(function() table.sort(list, f) end))\n" % case, "local co = coroutine.create(function() table.sort(list, f) end) print(%d, coroutine.resume(co)) print(coroutine.resume(co, 1))\n" % case,
                           "print(%d, xpcall(table.sort, function(e) return e, debug.traceback(\"\", 2) end, list, f))\n" % case])
            s += "print(names(list)) print(#seen, concat(seen, \" \")) table.clear(seen)\n"
            if self.chance(0.4):  # the same function again, for other elements or upvalues
                s += r.choice(["U.k = 2 S = \"k\"\n", "N = {x = 1}\n", "U.none = {x = 3}\n", "for _, x in list do if type(x) == \"table\" and not getmetatable(x) then x.none = {x = 1} x.sub = nil end end\n"]) + "print(pcall(table.sort, list, f)) print(names(list)) print(#seen) table.clear(seen)\n"
            s += "end\n"
        return s


def program(rng, size=None):
    return Orders(rng).program().encode("utf-8")
