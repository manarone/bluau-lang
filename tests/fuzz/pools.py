"""Elements of tables that are read and written while other things are made, which can move the memory with all elements.

Loops do several accesses to the same few tables, and between two of them, inside of one statement as well, make a table, a closure,
a string or a coroutine, or let a table grow or shrink over the sizes at which its memory comes from another place. Constructors of
many shapes run again and again. Closures capture themselves, each other and variables of loops, and functions are loaded from text
and thrown away. At some iterations there is a collection.
"""

import runtime

SIZES = [0, 1, 2, 3, 4, 7, 8, 9, 12, 15, 16, 17, 20, 24, 31, 32, 33, 40, 48, 63, 64, 65, 72, 127, 128, 129, 200, 257]
KEYS = ["a", "b", "c", "x", "y", "n", "next", "value"]
VALUES = ["-1 / (823543 + i)", "1", "2.5", "i", "i", "j", "i * 2", "true", "false", '"s"', '"s" .. i', "vector.create(i, 1, 2)", "{}", "{i}", "A", "nil", "0/0"]

HELPERS = r"""local A, B, C, D = {1, 2, 3}, {}, {a = 1, b = 2, c = 3}, {x = 1, y = 2, n = 0}
local total, made, f1, f2, f3 = 0, {}, nil, nil, nil
local function add(v) total += if type(v) == "number" and v == v and v < 2^53 and v > -2^53 then v elseif v == nil then 0.5 else 1 return v end
local function fill(n) local t = {} for k = 1, n do t[k] = k end return t end
local function keyed(n) local t = {} for k = 1, n do t["k" .. k] = k end return t end
local function num(x) return if type(x) == "number" then x else 1 end
local function sum(t) local s, n = 0, 0 for k, v in t do n += 1 if type(v) == "number" and v == v then s += v % 65536 end end return s, n, rawlen(t) end
"""


class Pools:
    def __init__(self, rng):
        self.r = rng
        self.n = 0

    def chance(self, p):
        return self.r.random() < p

    def fresh(self, prefix="v"):
        self.n += 1
        return prefix + str(self.n)

    def table(self):
        return self.r.choice(["A", "A", "B", "C", "D"])

    def value(self, have):
        r = self.r
        c = r.random()
        if c < 0.35 and have:
            return r.choice(have)
        if c < 0.55:
            return self.read(have)
        if c < 0.70:
            return self.make(have)
        return r.choice(VALUES)

    def number(self, have):
        r = self.r
        return r.choice(["1", "2", "0.5", "i", "j", "#A", "rawlen(B)", "(tonumber(%s) or 3)" % self.read(have)])

    def index(self):
        return self.r.choice(["i", "i", "j", "i + 1", "i - 1", "1", "2", "#A", "#A + 1", "i % 8 + 1", "i % 17", str(self.r.choice(SIZES)), "i / 2"])

    def place(self):
        """An element that can be read and written."""
        r = self.r
        t = self.table()
        return r.choice(["%s[%s]" % (t, self.index()), "%s[%s]" % (t, self.index()), "%s.%s" % (t, r.choice(KEYS)), "%s.%s" % (t, r.choice(KEYS)), "%s[\"k\" .. %s]" % (t, r.choice(["i", "j", "i % 20"]))])

    def read(self, have):
        return self.place()

    def constructor(self, have, d=0):
        """Shapes of many sizes. Those that are known when compiling are copies of a table, or made with the right size."""
        r = self.r
        c = r.random()
        if c < 0.15:
            return "{}"
        if c < 0.45:
            keys = r.sample(KEYS, r.randrange(1, len(KEYS) + 1)) + ["f%d" % k for k in range(r.choice([0, 0, 0, 10, 25, 60]))]
            return "{%s}" % ", ".join("%s = %s" % (k, r.choice(["1", "true", '"t"', "i", "0", "nil"]) if self.chance(0.8) or d > 1 else self.simple(have, d + 1)) for k in keys)
        if c < 0.75:
            return "{%s}" % ", ".join(r.choice(["1", "i", "2", "j", '"e"']) if self.chance(0.85) or d > 1 else self.simple(have, d + 1) for _ in range(r.choice([1, 2, 3, 4, 5, 8, 15, 16, 17, 33, 65])))
        if c < 0.85:
            return "{%s, %s = i, [%s] = j}" % (", ".join(["i"] * r.choice([1, 3, 16])), r.choice(KEYS), r.choice(["i", "0", "2.5", "true"]))
        return "{table.unpack(A, 1, %d)}" % r.choice([0, 1, 5, 16, 17, 64])

    def simple(self, have, d):
        return self.constructor(have, d) if self.chance(0.5) else self.r.choice(have) if have else "i"

    def make(self, have):
        """Something new, as an expression."""
        r = self.r
        v = r.choice(have) if have else "i"
        return r.choice([lambda: self.constructor(have), lambda: self.constructor(have), lambda: self.constructor(have), lambda: "table.create(%s, %s)" % (r.choice(SIZES), r.choice(["0", "i", "nil", "false"])), lambda: "table.clone(%s)" % self.table(), lambda: "table.pack(i, %s)" % v,
                         lambda: "function() return %s end" % v, lambda: "function(a) %s = a return %s end" % (v, v) if have else "function(a) return a end", lambda: "fill(%d)" % r.choice(SIZES), lambda: "keyed(%d)" % r.choice(SIZES), lambda: "setmetatable({n = i}, {__index = %s})" % self.table(),
                         lambda: "coroutine.create(function() return %s end)" % v, lambda: '"a" .. i .. "b"', lambda: "string.split(\"a,b,c\", \",\")", lambda: "buffer.create(%d)" % r.choice([0, 8, 100]), lambda: "select(2, pcall(function() return {%s} end))" % v])()

    def grow(self):
        """A table gets larger or smaller."""
        r = self.r
        t, n = self.table(), r.choice(SIZES)
        return r.choice(["table.insert(%s, i)\n" % t, "table.insert(%s, i)\n" % t, "table.insert(%s, 1, i)\n" % t, "table.remove(%s)\n" % t, "table.remove(%s, 1)\n" % t, "%s[#%s + 1] = i\n" % (t, t), "%s[#%s] = nil\n" % (t, t), "table.clear(%s)\n" % t, "for k = 1, %d do %s[k] = k end\n" % (n, t),
                         "for k = %d, 1, -1 do %s[k] = nil end\n" % (n, t), "for k = 1, %d do %s[\"k\" .. k] = k end\n" % (n, t), "for k = 1, %d do %s[\"k\" .. k] = nil end\n" % (n, t), "table.move(%s, 1, %d, %d, %s)\n" % (self.table(), n, r.choice([1, 2, 17]), t), "%s = fill(%d)\n" % (t, n), "%s = keyed(%d)\n" % (t, n),
                         "%s = %s\n" % (t, self.constructor([]))])

    def closure(self, have):
        r = self.r
        f, v = r.choice(["f1", "f2", "f3"]), r.choice(have) if have else "i"
        name = self.fresh("g")
        return r.choice([
            "local function %s(k) if k <= 0 then return %s end return %s(k - 1) end\nadd(%s(3))\n%s = %s\n" % (name, v, name, name, f, name),
            "%s = function(a) if a then return %s, %s end return %s end\n" % (f, f, v, self.place()),
            "local %s = coroutine.wrap(function(a) local b = coroutine.yield(%s) return a, b end)\nadd(%s(1)) add(%s(i))\n" % (name, v, name, name),
            "if %s then add((%s())) end\n" % (f, f),
            "made[i %% 7] = {function() return i end, function(a) i = a end}\nmade[i % 7][2](i)\nadd(made[i % 7][1]())\n".replace("%%", "%"),
            "local %s = string.gmatch(\"a b c\", \"%%a\")\nadd(%s()) add(%s())\n" % (name, name, name),
            "local %s = loadstring(\"local a, b = ... local t = {%s = a, b} return t.%s, t[1], function() return b end\")\nif %s then local a, b, c = %s(i, j) add(a) add(b) add(c()) end\n" % (name, r.choice(KEYS), r.choice(KEYS), name, name),
            "local %s = setfenv(function() return n end, {n = i})\nadd(%s())\n" % (name, name),
            "local %s = setfenv(function(a) x = a return x end, setmetatable({}, {__newindex = function(t, k, v) rawset(t, k, v) end}))\nadd(%s(i))\n" % (name, name),
        ])

    def block(self, have):
        """Accesses to one or two elements, and several new objects between them, without a branch, a call or a loop."""
        r = self.r
        v = r.choice(have) if have else "i"
        places = [r.choice(["A[%s]" % r.choice(["1", "2", "3", "i", "i + 1"]), "A[%s]" % r.choice(["1", "2", "i"]), "C.a", "C.b", "D.x", "D.n", "B[%s]" % r.choice(["1", "i"])]) for _ in range(r.choice([1, 1, 2]))]
        s = ""
        for step in range(r.choice([3, 4, 5, 7])):
            p, x = r.choice(places), self.fresh("n")
            s += r.choice([
                lambda: "local %s = {%s}\n" % (x, ", ".join("%s = %s" % (k, r.choice(["1", "0", '"t"', "true", "i"])) for k in r.sample(KEYS, r.choice([1, 2, 3, 5])))),
                lambda: "local %s = {%s}\n" % (x, ", ".join(r.choice(["1", "i", '"e"']) for _ in range(r.choice([1, 2, 3, 6, 17])))),
                lambda: "local %s = {}\n" % x, lambda: "local %s = function() return %s end\n" % (x, r.choice([v, "i", "A", "total"])), lambda: "local %s = function(a) %s = a return a end\n" % (x, v),
                lambda: "%s = {%s = i}\n" % (r.choice(["B.y", "D.y", "C.c", p]), r.choice(KEYS)), lambda: "%s = function() return %s end\n" % (r.choice(["f1", "f2", "D.next"]), v),
                lambda: "%s = %s\n" % (p, r.choice(["i", "1", "i + 0.5"])), lambda: "%s = %s\n" % (p, r.choice(["i", "2"])), lambda: "%s += 1\n" % p, lambda: "local %s = %s\n" % (x, p), lambda: "%s, %s = %s, %s\n" % (p, r.choice(places), r.choice(places), "i"),
            ])()
        # what the elements hold now shows whether all of that went to the right place
        return s + "add(%s)\n" % ") add(".join(dict.fromkeys(places))

    def stat(self, have, d=0):
        r = self.r
        if self.chance(0.25):
            return "A[1], A[2], A[3], A[i], A[i + 1], C.a, C.b, D.x, D.n, B[1], B[i] = 1, 2, 3, i, 0, 1, 2, 3, 4, 5, 6\n" * self.chance(0.7) + self.block(have)
        c = r.random()
        if c < 0.14:
            # the same element before and after something is made
            p = self.place()
            return "%s = %s\n%s\n%s = %s\n" % (p, self.number(have), self.made(have), p, r.choice(["(tonumber(%s) or 0) + 1" % p, "%s" % p, self.value(have)]))
        if c < 0.24:
            return "%s, %s = %s, %s\n" % (self.place(), self.place(), self.value(have), self.value(have))
        if c < 0.34:
            v = self.fresh()
            s = "local %s = %s\n" % (v, self.value(have))
            have.append(v)
            return s
        if c < 0.42:
            v = self.fresh()
            s = "local %s = {%s, %s, x = %s}\n" % (v, self.read(have), self.make(have), self.read(have))
            have.append(v)
            return s + "add(%s[1]) add(%s.x)\n" % (v, v)
        if c < 0.50:
            return "%s = %s\n" % (self.place(), self.value(have))
        if c < 0.56:
            p = self.place()
            return "if type(%s) == \"number\" then %s += %s end\n" % (p, p, self.number(have))
        if c < 0.68:
            return self.grow()
        if c < 0.78:
            return self.closure(have)
        if c < 0.86 and d < 2:
            inner = list(have)
            v = self.fresh("q")
            head = r.choice(["for j = 1, %d do\n" % r.choice([2, 5, 16]), "for j = %d, 1, -1 do\n" % r.choice([3, 8]), "for j, %s in ipairs(%s) do\nif j > 20 then break end\n" % (v, self.table()), "for j = 1, #A do\nif j > 40 then break end\n"])
            return head + "tick()\n" + "".join(self.stat(inner, d + 1) for _ in range(r.choice([1, 2, 3]))) + "end\n"
        if c < 0.90:
            return "if i %% %d == %d then %s end\n" % (r.choice([3, 7, 16]), r.choice([0, 1]), r.choice(["collectgarbage()", "collectgarbage()", "A = fill(3)", "B = {}", "made = {}", "f1, f2, f3 = nil", "error(\"stop\")", "add(string.rep(\"x\", i))"]))
        return "add(%s)\n" % self.value(have)

    def made(self, have):
        r = self.r
        return r.choice(["local _ = %s" % self.make(have), "add(%s)" % self.make(have), "B[i % 5] = {}", "f1 = function() return i end", "table.insert(B, i)", self.grow().rstrip("\n")])

    def line(self, k):
        """A function whose loop has no branch and no call: it reads elements of tables in registers, makes new things, and writes to the
        same elements. It runs so often that the memory with the elements grows a few times."""
        r = self.r
        places = r.sample(["t[1]", "t[2]", "t[3]", "t.x", "t.y", "t.n", "u[1]", "u.x", "u[2]"], r.choice([1, 2, 3, 4]))
        held, things, body = [], ["first"], ""
        new = ["function() return %s, i end", "{%s, i}", "{x = %s, y = i}", "{x = 1, y = 2}", "{x = 0, y = 0, n = 0, value = i}", "{}", "table.create(9, i)", "table.pack(%s, i)", "{%s, %s, ...}", "function(a) %s = a end", "{i}", "{x = {i}}", '"k" .. i', "coroutine.create(print)", "table.clone(u)", "buffer.create(4)"]

        def thing():
            v = r.choice(held + things)
            x = self.fresh("g")
            text = r.choice(new)
            s = "local %s = %s\n" % (x, text.replace("%s", v))
            if self.chance(0.4):
                things.append(x)
                if self.chance(0.5):
                    s += r.choice(["all[i] = %s\n", "all[i % 60 + 1] = %s\n", "all[#all + 1] = %s\n"]).replace("%s", x)
            return s
        for _ in range(r.choice([1, 2, 3])):
            for p in places:
                if self.chance(0.7):
                    x = self.fresh("e")
                    body += "local %s = %s\n" % (x, p)
                    held.append(x)
            body += "".join(thing() for _ in range(r.choice([1, 1, 2, 3])))
            for p in places:
                if self.chance(0.75) and held:
                    body += "%s = %s\n" % (p, r.choice(["num(%s) + 1" % r.choice(held)] * self.chance(0.1) + ["%s + 1" % r.choice(held), "%s + 2" % r.choice(held), "i", "%s" % r.choice(held)]))
            if self.chance(0.3):
                body += r.choice(["table.insert(other, i)\n", "other[#other + 1] = i\n", 'other["k" .. i % 90] = i\n', "rawset(other, i % 70, i)\n", "table.clear(other)\n"])
        types = self.chance(0.3)
        s = "local function line%d(t%s, u%s, n, other, ...)\nlocal all, s, first = {}, 0, 0\nfor i = 1, n do\n%ss = (s + %s) %% 1000003\nend\nreturn s, #all\nend\n" % (k, ": {[any]: any}" if types else "", ": {number}" if self.chance(0.2) else "", body, " + ".join(places))
        return s + "do local t, u, other = {1, 2, 3, x = 4, y = 5, n = 6}, {7, 8, x = 9}, {}\nfor round = 1, %d do out(\"line\", pcall(line%d, t, u, %d, other, 1, 2, 3)) out(\"line\", t, u, sum(other)) end end\n" % (r.choice([1, 1, 3]), k, r.choice([300, 1500, 3000]))

    def program(self):
        r = self.r
        s = runtime.PRELUDE.replace("@SEED@", "1").replace("@FUEL@", str(r.choice([2000, 6000]))) + HELPERS
        s += "local function show2(label) out(label, total, A, B, C, D) out(\"sums\", sum(A)) out(\"sums\", sum(B)) out(\"sums\", sum(C)) out(\"sums\", sum(D)) end\n"
        for k in range(r.choice([0, 1, 1, 2])):
            s += self.line(k)
        have = []
        body = "".join(self.stat(have) for _ in range(r.choice([1, 2, 3, 4, 6])))
        s += "local j = 1\nlocal function work(i)\ntick()\n%send\n" % body
        n = r.choice([5, 20, 60, 200])
        if self.chance(0.5):
            inner = []
            s += "local function main()\nfor i = 1, %d do\ntick()\n%s%send\nend\n" % (n, "".join(self.stat(inner) for _ in range(r.choice([1, 2, 3]))), "work(i)\n" if self.chance(0.6) else "")
        else:
            s += "local function main() for i = 1, %d do work(i) end end\n" % n
        s += "for round = 1, %d do out(\"round\", pcall(main)) show2(\"state\") end\n" % r.choice([1, 2, 4])
        return s + "collectgarbage()\nshow2(\"end\")\nout(\"kept\", f1 and pcall(f1), f2 and pcall(f2), f3 and pcall(f3))\n"


def program(rng, size=None):
    return Pools(rng).program().encode("utf-8")
