"""Programs that are mostly loops without calls, which machine code has a faster version of.

Such a loop keeps numbers in processor registers and stores them where it is left. So the programs carry several numbers from one
iteration to the next, swap them, leave from the middle, and at some iteration meet something that the fast version can't handle:
a hole, a string, an index at the edge or with a fraction, a frozen table, a metatable. Everything that a loop changed is shown
afterwards, also if it ended with an error.
"""

import runtime

EDGES = ["(-1/823543)", "0", "-0", "0.5", "-1", "1e300", "-1e300", "(0/0)", "math.huge", "-math.huge", "2147483647", "2147483648", "-2147483648", "4294967295", "4294967296", "9007199254740992", "5e-324"]
ODD = ["nil", '"7"', '"x"', "true", "false", "{}", "{1, 2, 3}", "meta", "vector.create(1, 2, 3)", "print", "buffer.create(4)"]

HELPERS = r"""
local meta = setmetatable({}, { __index = function(t, k) return 1 end, __add = function(a, b) return 3 end, __mul = function() return 4 end, __lt = function() return true end, __sub = function() return "s" end })
local asked = 0
local function lazy(n) return setmetatable({}, { __index = function(t, k) asked += 1 return if type(k) == "number" and k <= n then k * 2 else nil end, __newindex = function(t, k, v) asked += 1 rawset(t, k, v) end }) end
local function point(i) return { x = i, y = i * 0.5, z = -i, n = 0 } end
"""


class Loops:
    def __init__(self, rng):
        self.r = rng
        self.depth = 0
        self.nums, self.ints, self.arrays, self.rows, self.objects, self.buffers = [], [], [], [], [], []
        self.count = 0

    def chance(self, p):
        return self.r.random() < p

    def name(self, prefix):
        self.count += 1
        return "%s%d" % (prefix, self.count)

    # expressions

    def constant(self):
        r = self.r
        return r.choice(["0", "1", "2", "3", "0.5", "-1", "10", "0.25", "7"]) if self.chance(0.9) else "(" + r.choice(EDGES) + ")"

    def index(self):
        """Mostly an integer in reach."""
        r = self.r
        if not self.ints:
            return r.choice(["1", "2", "3"])
        i = r.choice(self.ints)
        return r.choice([i, i, i, i, i + " + 1", i + " - 1", i + " * 2", i + " // 2 + 1", i + " % 5 + 1", "1", "3", i + " + 0.5" if self.chance(0.2) else i,
                         "n - " + i, "bit32.band(%s, 7) + 1" % i, "math.floor(%s / 2) + 1" % i, r.choice(self.nums) if self.chance(0.2) and self.nums else i])

    def place(self):
        """Something that can be read and written."""
        r = self.r
        c = r.random()
        if c < 0.45 and self.arrays:
            return "%s[%s]" % (r.choice(self.arrays), self.index())
        if c < 0.65 and self.rows:
            return "%s[%s][%s]" % (r.choice(self.rows), self.index(), self.index())
        if c < 0.9 and self.objects:
            return "%s.%s" % (r.choice(self.objects), r.choice("xyzn"))
        if self.arrays:
            return "%s[%s]" % (r.choice(self.arrays), self.index())
        return r.choice(self.nums)

    def num(self, depth=0):
        r = self.r
        c = r.random()
        if depth > 2 or c < 0.3:
            pool = self.nums + self.ints
            return r.choice(pool) if pool and self.chance(0.75) else self.constant()
        if c < 0.55:
            return "(%s %s %s)" % (self.num(depth + 1), r.choice(["+", "+", "-", "*", "/", "%", "//"] if self.chance(0.9) else ["^"]), self.num(depth + 1))
        if c < 0.8:
            return self.place()
        if c < 0.93:
            f = r.choice(["math.floor(%s)", "math.sqrt(math.abs(%s))", "math.abs(%s)", "math.min(%s, 50)", "math.max(%s, -3)", "math.ceil(%s)", "bit32.band(%s, 255)", "bit32.bxor(%s, 5)", "bit32.lshift(%s, 3)", "math.sign(%s)", "math.round(%s)"])
            return f % self.num(depth + 1)
        if self.buffers and self.chance(0.7):
            return "buffer.read%s(%s, %s)" % (r.choice(["f64", "i32", "u8", "f32"]), r.choice(self.buffers), self.index())
        return "-" + self.num(depth + 1)

    def condition(self):
        r = self.r
        c = r.random()
        if c < 0.75:
            return "%s %s %s" % (self.num(1), r.choice(["<", "<=", ">", ">=", "==", "~="]), self.num(1))
        if c < 0.88:
            return r.choice(["", "not "]) + self.place()
        return "%s %s %s" % (self.condition(), r.choice(["and", "or"]), self.condition())

    # statements

    def statement(self):
        r = self.r
        c = r.random()
        if c < 0.3 and self.nums:
            v = r.choice(self.nums)
            return "%s %s %s\n" % (v, r.choice(["=", "+=", "-=", "*=", "+="]), self.num())
        if c < 0.38 and len(self.nums) > 1:
            a, b = r.sample(self.nums, 2)
            return r.choice(["%s, %s = %s, %s\n" % (a, b, b, a), "%s, %s = %s, %s + %s\n" % (a, b, b, a, b), "%s, %s = %s + %s, %s\n" % (a, b, b, a, a)])
        if c < 0.62:
            if self.arrays and self.chance(0.2):
                a, i, j = r.choice(self.arrays), self.index(), self.index()
                return "%s[%s], %s[%s] = %s[%s], %s[%s]\n" % (a, i, a, j, a, j, a, i)
            return "%s = %s\n" % (self.place(), self.num())
        if c < 0.7:
            v = self.name("v")
            s = "local %s = %s\n" % (v, self.num())
            self.nums.append(v)
            return s
        if c < 0.88 and self.depth < 4:
            self.depth += 1
            s = "if %s then\n%s" % (self.condition(), self.block(r.choice([1, 1, 2])))
            if self.chance(0.4):
                s += "else\n" + self.block(1)
            elif self.chance(0.35):
                s += r.choice(["break\n", "continue\n"])
            self.depth -= 1
            return s + "end\n"
        if c < 0.92 and self.arrays:
            # a comparison looks at a value of any type
            v = self.name("v")
            s = "local %s = %s %s %s\n" % (v, self.place(), r.choice(["==", "~="]), r.choice(["5", "0", '"x"', "nil", "true", "1.5"]))
            return s + r.choice(["%s = %s\n" % (self.place(), v), "if %s then %s\nend\n" % (v, self.statement().strip()), "%s = if %s then 1 else %s\n" % (r.choice(self.nums), v, self.num())])
        if self.depth < 3:
            return self.loop()
        if self.buffers:
            return "buffer.write%s(%s, %s, %s)\n" % (r.choice(["f64", "i32", "u8", "f32"]), r.choice(self.buffers), self.index(), self.num())
        return "%s = %s\n" % (self.place(), self.num())

    def block(self, count):
        saved = [list(x) for x in (self.nums, self.ints)]
        s = "".join(self.statement() for _ in range(count))
        self.nums, self.ints = saved
        return s

    def surprise(self):
        """Something that changes a type in the middle."""
        r = self.r
        if not self.ints:
            return ""
        i, at = r.choice(self.ints), r.choice([1, 2, 3, 5, 8, 13])
        c = r.random()
        what = r.choice(ODD + EDGES)
        if c < 0.4 and self.arrays:
            return "if %s == %d then %s[%s] = %s end\n" % (i, at, r.choice(self.arrays), self.index(), what)
        if c < 0.6 and self.objects:
            return "if %s == %d then %s.%s = %s end\n" % (i, at, r.choice(self.objects), r.choice("xyznw"), what)
        if c < 0.8 and self.nums:
            v = r.choice(self.nums)
            return r.choice(["if %s == %d then %s = %s end\n" % (i, at, v, what), "%s = %s\n%s = if %s == 3 then 2 else %s\n" % (v, self.place(), r.choice(self.nums), v, v)])
        if self.rows:
            return "if %s == %d then %s[%s] = %s end\n" % (i, at, r.choice(self.rows), self.index(), what)
        return ""

    def loop(self):
        r = self.r
        self.depth += 1
        saved = [list(x) for x in (self.nums, self.ints)]
        i = self.name("i")
        inner = self.depth > 1
        limit = r.choice(["n", "n", "6", "3", "n - 1", "n + 2"] if not inner else ["n", "3", "4", "2", "0"] + self.ints[-1:])
        body = ""
        kind = r.random()
        if kind < 0.72:
            head = r.choice(["1, " + limit, "1, " + limit, "2, " + limit, "0, " + limit, "%s, 1, -1" % limit, "1, %s, 2" % limit, "%s, %s" % (self.ints[-1] if self.ints else "1", limit), "1, 3, 0.5"])
            start, end = "for %s = %s do\n" % (i, head), "end\n"
        elif kind < 0.9:
            start, end = "local %s = %s\nwhile %s <= %s do\n" % (i, r.choice(["1", "0", "2"]), i, limit), "end\n"
            body = "%s += 1\n" % i
        else:
            start, end = "local %s = 0\nrepeat\n" % i, "until %s >= %s\n" % (i, limit)
            body = "%s += 1\n" % i
        self.ints.append(i)
        body += "".join(self.statement() for _ in range(r.choice([1, 2, 3, 4, 6]) if not inner else r.choice([1, 1, 2, 3])))
        if self.chance(0.25):
            body += self.surprise()
        self.nums, self.ints = saved
        self.depth -= 1
        # `n` may be anything, so the work has a limit of its own
        return start + body + end

    def data(self, kind):
        r = self.r
        n = r.choice([0, 1, 3, 6, 10, 16])
        if kind == "row":
            return "{%s}" % ", ".join(self.data("array") for _ in range(r.choice([1, 3, 6, 10])))
        if kind == "object":
            c = r.random()
            if c < 0.6:
                return "point(%s)" % r.choice(["1", "2.5", "-3", "0"])
            return r.choice(["{ x = 1, y = 2 }", "{ z = 1, n = 2, x = 3, y = 4, w = 5 }", '{ x = "4", y = 1, z = 1, n = 1 }', "setmetatable({ x = 1 }, { __index = point(5) })", "table.freeze(point(2))", "lazy(3)", "{}", "nil"])
        c = r.random()
        if c < 0.08:
            return r.choice(["lazy(6)", "table.freeze({1, 2, 3, 4, 5, 6})", "{}", "nil", "{[1] = 1, [2] = 2, [5] = 5}", "{x = 1, 1, 2, 3}", "setmetatable({1, 2, 3, 4, 5, 6, 7, 8}, {})", "7"])
        items = [r.choice(["1", "2", "3", "5", "0.5", "-4", "8", "13", "0", "21"]) if self.chance(0.93) else r.choice(ODD + EDGES) for _ in range(n)]
        return "{%s}" % ", ".join(items)

    def function(self):
        r = self.r
        self.nums, self.ints, self.depth = [], [], 0
        self.arrays, self.rows, self.objects, self.buffers = [], [], [], []
        params, kinds = ["n"], []
        for _ in range(r.choice([1, 2, 2, 3])):
            kind = r.choice(["array", "array", "array", "row", "object", "object", "num", "buffer"])
            p = self.name({"array": "a", "row": "m", "object": "o", "num": "p", "buffer": "b"}[kind])
            {"array": self.arrays, "row": self.rows, "object": self.objects, "num": self.nums, "buffer": self.buffers}[kind].append(p)
            annotation = {"array": "{number}", "num": "number", "buffer": "buffer"}.get(kind)
            params.append(p + (": " + annotation if annotation and self.chance(0.15) else ""))
            kinds.append(kind)
        f = self.name("f")
        state = [self.name("s") for _ in range(r.choice([1, 2, 3, 5, 11]))]
        s = "local function %s(%s)\n" % (f, ", ".join(params))
        s += "local %s = %s\n" % (", ".join(state), ", ".join(self.constant() for _ in state))
        self.nums += state
        # state that survives an error
        if self.chance(0.2):
            s += "local function get() return %s end\nescaped = get\n" % ", ".join(state[:3])
        for _ in range(r.choice([1, 1, 2])):
            s += self.loop()
        s += "return %s\nend\n" % ", ".join(state)
        for _ in range(r.choice([2, 3, 4])):
            args = []
            names = []
            s += "do\n"
            for j, kind in enumerate(kinds):
                a = "x%d" % (j + 1)
                names.append(a)
                value = self.constant() if kind == "num" else "buffer.create(%s)" % r.choice(["64", "9", "0"]) if kind == "buffer" else self.data(kind)
                args.append(value)
                s += "local %s: any = %s\n" % (a, value)
            if len(names) > 1 and self.chance(0.1):
                s += "%s = %s\n" % (names[0], names[1])
            n = r.choice(["3", "6", "10", "10", "16", "1", "0", "7.5", '"4"' if self.chance(0.1) else "5"])
            s += "local function run() return %s(%s) end\n" % (f, ", ".join([n] + names))
            for _ in range(r.choice([1, 1, 2, 4])):
                s += "out(\"%s\", pcall(run))\n" % f
            s += "if escaped then out(\"escaped\", escaped()) escaped = nil end\n"
            s += "out(\"after\", asked, %s)\nend\n" % ", ".join(names)
        return s

    def program(self):
        s = runtime.PRELUDE.replace("@SEED@", "1").replace("@FUEL@", "20000") + HELPERS + "local escaped = nil\n"
        for _ in range(self.r.choice([1, 2, 3])):
            s += self.function()
        return s


def program(rng):
    return Loops(rng).program().encode("utf-8")
