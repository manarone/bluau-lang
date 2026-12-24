"""Programs for functions that are compiled to machine code while they run.

A few functions made for certain types are called in loops, so that they get hot. At some iterations something else happens:
an argument of another type or at the edge of what fits, a new metatable, a changed upvalue or environment, a collection. What
comes out must not depend on when a function was compiled, so the programs show results, errors with their lines, stack traces
and `debug.info`, and switch between functions through pcall, metamethods, coroutines, table.sort and string.gsub.
"""

import runtime

EDGES = runtime.EDGES + ["0", "1", "2", "255", "256", "nil", "true", '"3"', '"x"', '""', "{}", "vector.create(1, 2, 3)", "buffer.create(3)", "print", "Object.new(3)", "coroutine.create(print)", "newproxy(false)"]
NUMBERS = "-0.0000012142656789020123 (-1/823543) 0 1 2 3 4 5 7 8 10 16 31 32 33 64 100 255 256 -1 -2 -7 0.5 1.5 -0.5 0.1 1e10 2147483647 -2147483648 4294967295 4294967296 1e300 5e-324 (0/0) math.huge -math.huge -0".split()
EVENTS = {"__add": "a + b", "__sub": "a - b", "__mul": "a * b", "__div": "a / b", "__idiv": "a // b", "__mod": "a % b", "__pow": "a ^ b", "__concat": "a .. b", "__eq": "a == b", "__lt": "a < b", "__le": "a <= b"}
BUFFER = [("i8", 1), ("u8", 1), ("i16", 2), ("u16", 2), ("i32", 4), ("u32", 4), ("f32", 4), ("f64", 8)]

HELPERS = r"""local mt = debug
local shared, count, text, switch = 0, 0, "s", nil
local Object = {} Object.__index = Object
function Object.new(n) return setmetatable({ n = n, items = {n, n + 1, n + 2}, name = "o" }, Object) end
function Object:get(d) return self.n + (d or 0) end
function Object:set(v) self.n = v return self end
function Object.__add(a, b) return Object.new((type(a) == "table" and a.n or a) + (type(b) == "table" and b.n or b)) end
function Object.__lt(a, b) return a.n < b.n end
function Object.__eq(a, b) return a.n == b.n end
function Object:__len() return self.n end
function Object:__call(...) return self.n, ... end
function Object.__concat(a, b) return "o" end
function Object:__tostring() return "Object" .. tostring(self.n) end
local Point = {} Point.__index = function(t, k) if k == "w" then return 4 end return rawget(t, "x") end
Point.__newindex = function(t, k, v) rawset(t, k, v) count += 1 end
local function point(x, y) return setmetatable({ x = x, y = y }, Point) end
-- what a call gave: shown for the first iterations and for the special ones, and always part of the sum
local sum = 0
local function note(i, special, ...)
	local seen, r = { n = 0 }, {}
	for j = 1, math.min(select("#", ...), 12) do r[j] = show(cap((select(j, ...))), seen, 0) end
	local s = concat(r, " ")
	for j = 1, #s, #s // 24 + 1 do sum = (sum * 33 + sbyte(s, j)) % 4294967291 end
	if i <= 2 or special then lines += 1 if lines < 300 then print(i, s) end end
	return ...
end
local function handler(e) return cap(e), debug.traceback("trace", 1) end
"""


class Hot:
    def __init__(self, rng, size):
        self.r, self.size = rng, size
        self.vars = []  # (name, kind) in scope
        self.functions = []  # (name, kinds of parameters, whether it yields)
        self.n = 0
        self.loops = 0
        self.yields = False
        self.vararg = False

    def chance(self, p):
        return self.r.random() < p

    def fresh(self, prefix="v"):
        self.n += 1
        return prefix + str(self.n)

    def have(self, kind):
        return [n for n, k in self.vars if k == kind]

    def readable(self):
        """A number. The counter of a loop is one that nothing may assign, or the loop could go on forever."""
        found = [n for n, k in self.vars if k in "ni"]
        return self.r.choice(found[-6:]) if found else None

    def var(self, kind):
        found = self.have(kind)
        return self.r.choice(found[-6:]) if found else None

    # -- expressions --
    def num(self, d=0):
        r = self.r
        c = r.random()
        if d > 3 or c < 0.32:
            return self.readable() or r.choice(NUMBERS[:12])
        if c < 0.40:
            return r.choice(NUMBERS)

        def n():
            return self.num(d + 1)

        if c < 0.66:
            return "(%s %s %s)" % (n(), r.choice("+ + + - - * * / // % ^".split()), n())
        if c < 0.69:
            return "(- %s)" % n()
        if c < 0.72:
            return "(if %s then %s else %s)" % (self.cond(d + 1), n(), n())
        t, b, v, o, s = self.var("t"), self.var("b"), self.var("v"), self.var("o"), self.var("s")
        options = [lambda: "math.floor(%s)" % n(), lambda: "math.max(%s, %s)" % (n(), n()), lambda: "math.min(%s, %s, %s)" % (n(), n(), n()), lambda: "math.abs(%s)" % n(), lambda: "math.sqrt(%s)" % n(),
                   lambda: "math.%s(%s)" % (r.choice("ceil round sign exp log floor".split()), n()), lambda: self.coarse("math.%s(%s)" % (r.choice(["sin", "cos", "tan", "atan"]), n())), lambda: "math.clamp(%s, 0, 9)" % n(), lambda: "math.%s(%s, %s)" % (r.choice(["fmod", "pow", "ldexp"]), n(), n()),
                   lambda: "bit32.%s(%s, %s)" % (r.choice("band bor bxor lshift rshift arshift lrotate rrotate btest".replace(" btest", "").split()), n(), n()), lambda: "bit32.%s(%s)" % (r.choice(["bnot", "countlz", "countrz", "byteswap"]), n()),
                   lambda: "bit32.extract(%s, %s, %s)" % (n(), r.choice(["0", "3", "31", n()]), r.choice(["1", "8", n()])), lambda: "bit32.replace(%s, %s, %s)" % (n(), n(), r.choice(["0", "7"])), lambda: "(tonumber(%s) or 0)" % n(), lambda: "shared", lambda: "count",
                   lambda: "select(\"#\", %s, %s)" % (n(), n()), lambda: "math.lerp(%s, %s, 0.5)" % (n(), n())]
        if t:
            options += [lambda: "%s[%s]" % (t, self.index()), lambda: "#%s" % t, lambda: "(%s[%s] or 0)" % (t, n()), lambda: "%s[%s]" % (t, self.index()), lambda: "rawlen(%s)" % t, lambda: "(table.find(%s, %s) or 0)" % (t, n())]
        if b:
            options += [lambda: "buffer.read%s(%s, %s)" % (r.choice(BUFFER)[0], b, self.offset()), lambda: "buffer.read%s(%s, %s)" % (r.choice(BUFFER)[0], b, self.offset()), lambda: "buffer.len(%s)" % b, lambda: "buffer.readbits(%s, %s, %s)" % (b, n(), r.choice(["1", "8", "32"]))]
        if v:
            options += [lambda: "%s.%s" % (v, r.choice("xyzXYZ")), lambda: "vector.dot(%s, %s)" % (v, v), lambda: self.coarse("vector.angle(%s, %s)" % (v, v)), lambda: "vector.magnitude(%s)" % v]
        if o:
            options += [lambda: "%s.n" % o, lambda: "%s:get(%s)" % (o, n()), lambda: "%s.items[%s]" % (o, self.index()), lambda: "#%s" % o]
        if s:
            options += [lambda: "#%s" % s, lambda: "string.byte(%s, %s)" % (s, r.choice(["1", "2", n()])), lambda: "(string.byte(%s, 1) or 0)" % s]
        leaf = [f for f in self.functions if f[1] and all(k in "ntsovb" for k in f[1]) and not f[2]]
        if leaf and self.loops == 0 and d < 2 and self.chance(0.3):
            return "(%s)" % self.call(r.choice(leaf), d)
        return r.choice(options)()

    def coarse(self, x):
        """The last bit of trigonometry is another one upstream, see docs/differences.md."""
        return "math.floor(%s * 65536)" % x

    def index(self):
        return self.r.choice([self.var("i") or "1", self.var("i") or "2", "1", "2", "3", self.num(3)])

    def offset(self):
        i = self.var("i")
        return self.r.choice(["0", "1", "8", "12", "15", "16", "-1", i and "%s * 4" % i or "4", i or "3", self.num(3)])

    def cond(self, d=0):
        r = self.r
        c = r.random()
        if c < 0.55:
            return "%s %s %s" % (self.num(d + 1), r.choice("< <= > >= == ~=".split()), self.num(d + 1))
        if c < 0.65 and d < 3:
            return "(%s %s %s)" % (self.cond(d + 1), r.choice(["and", "or"]), self.cond(d + 1))
        x = r.choice(self.vars)[0] if self.vars else "shared"
        return r.choice(["%s", "not %s", "%s == nil", "%s ~= nil", "type(%s) == \"number\"", "typeof(%s) == \"vector\"", "%s == shared", "rawequal(%s, text)", "type(%s) == \"table\""]) % x

    def value(self, kind, d=0):
        r = self.r
        if kind in ("n", "i"):
            return self.num(d)
        found = self.var(kind)
        if found and self.chance(0.5):
            return found
        if kind == "s":
            return r.choice(['"abc"', '"x"', "text", "tostring(%s)" % self.num(d + 1), "(%s .. %s)" % (found or "text", self.num(d + 1)), "string.sub(%s, %s)" % (found or "text", self.num(d + 2)), '`{%s}-{%s}`' % (self.num(d + 1), found or "1"), "string.char(65 + %s %% 20)" % r.choice(["1", "3"])])
        if kind == "t":
            return r.choice(["{%s, %s, %s}" % (self.num(d + 1), self.num(d + 1), self.num(d + 1)), "table.create(4, %s)" % self.num(d + 1), "{}", "{ x = %s, y = 2, %s }" % (self.num(d + 1), self.num(d + 1)), "table.pack(%s)" % self.num(d + 1)])
        if kind == "b":
            return r.choice(["buffer.create(16)", "buffer.create(%s)" % r.choice(["0", "3", "8", "17"]), 'buffer.fromstring("0123456789abcdef")'])
        if kind == "v":
            return r.choice(["vector.create(%s, %s, %s)" % (self.num(d + 1), self.num(d + 1), self.num(d + 1)), "vector.one", "(%s %s %s)" % (found or "vector.one", r.choice("+-*/"), r.choice([found or "vector.zero", self.num(d + 1)])), "(- %s)" % (found or "vector.one"), "vector.%s(%s)" % (r.choice(["floor", "abs", "sign", "normalize"]), found or "vector.one")])
        if kind == "o":
            return r.choice(["Object.new(%s)" % self.num(d + 1), "Object.new(1)", "(%s + %s)" % (found or "Object.new(2)", self.num(d + 1)), "point(%s, 2)" % self.num(d + 1)])
        return self.value(r.choice("nnstbvo"), d + 1)

    def call(self, f, d=0):
        name, kinds, _ = f
        return "%s(%s)" % (name, ", ".join(self.value(k, d + 1) for k in kinds))

    # -- statements --
    def block(self, n):
        saved = len(self.vars)
        s = "".join(self.stat() for _ in range(n))
        del self.vars[saved:]
        return s

    def stat(self):
        r = self.r
        self.size -= 1
        c = r.random()
        if c < 0.20:
            kind = r.choice("nnnnstbvo")
            value = self.value(kind)
            name = self.fresh()
            self.vars.append((name, kind))
            return "local %s = %s\n" % (name, value)
        if c < 0.34:
            v = self.var("n")
            if not v:
                return "shared += 1\n"
            return r.choice(["%s = %s\n", "%s += %s\n", "%s -= %s\n", "%s *= %s\n", "%s //= %s\n", "%s %%= %s\n", "%s = %s\n"]) % (v, self.num())
        if c < 0.40:
            return r.choice(["shared = %s\n" % self.num(), "count += 1\n", "shared += %s\n" % self.num(2), "text = string.sub(text .. %s, -20)\n" % self.value("s"), "count = shared\n", "if shared ~= shared or math.abs(shared) > 1e9 then shared = 1 end\n"])
        if c < 0.56:
            return self.access()
        if c < 0.66:
            s = "if %s then\n%s" % (self.cond(), self.block(r.choice([1, 1, 2])))
            if self.loops and self.chance(0.25):
                s += r.choice(["break\n", "continue\n"])
            elif self.chance(0.12):
                s += "return %s\n" % self.results()
            if self.chance(0.4):
                s += "else\n" + self.block(1)
            return s + "end\n"
        if c < 0.82 and self.loops < 2:
            return self.running() if self.loops == 0 and self.chance(0.4) else self.loop()
        if c < 0.90:
            return self.special()
        found = [f for f in self.functions if self.yields or not f[2]]
        if found and self.loops < 2:
            f = r.choice(found)
            names = [self.fresh() for _ in range(r.choice([1, 1, 2]))]
            s = "local %s = %s\n" % (", ".join(names), self.call(f) if self.chance(0.7) else "pcall(%s, %s)" % (f[0], ", ".join(self.value(k) for k in f[1]) or "1"))
            self.vars.append((names[-1], "k"))
            return "tick()\n" + s
        return "count += 1\n"

    def access(self):
        r = self.r
        t, b, o, v = self.var("t"), self.var("b"), self.var("o"), self.var("s")
        options = []
        if t:
            options += ["%s[%s] = %s\n" % (t, self.index(), self.num()), "%s[#%s + 1] = %s\n" % (t, t, self.num()), "table.insert(room(%s), %s)\n" % (t, self.num()), "table.remove(%s)\n" % t, "%s[%s] += 1\n" % (t, self.index()), "%s.x = %s\n" % (t, self.num()),
                        "%s.x = (%s.x or 0) + 1\n" % (t, t), "table.insert(%s, 1, %s)\n" % (t, self.num()), "%s[%s] = nil\n" % (t, self.index()), "table.clear(%s)\n" % t if self.chance(0.2) else "%s[%s] = %s\n" % (t, self.index(), self.value("s")),
                        "%s[text] = (%s[text] or 0) + 1\n" % (t, t), "table.move(%s, 1, 3, 2)\n" % t, "table.sort(%s)\n" % t]
        if b:
            k = r.choice(BUFFER)[0]
            options += ["buffer.write%s(%s, %s, %s)\n" % (k, b, self.offset(), self.num())] * 3 + ["buffer.fill(%s, %s, %s)\n" % (b, self.offset(), self.num()), "buffer.copy(%s, %s, %s)\n" % (b, self.offset(), b), "buffer.writestring(%s, %s, text)\n" % (b, self.offset())]
        if o:
            options += ["%s.n = %s\n" % (o, self.num()), "%s:set(%s)\n" % (o, self.num()), "%s.n += 1\n" % o, "%s.items[%s] = %s\n" % (o, self.index(), self.num()), "%s.extra = %s\n" % (o, self.num()), "%s.name = %s.name .. \"\"\n" % (o, o)]
        return r.choice(options) if options else "count += 1\n"

    def special(self):
        """What has to work the same in machine code: errors, information about the stack, closures, variable arguments."""
        r = self.r
        x = r.choice(self.vars)[0] if self.vars else "shared"
        n = self.fresh("w")
        options = ["note(9, true, debug.info(1, \"sln\"))\n", "note(9, true, debug.info(2, \"l\"))\n", "if %s then error(\"e\" .. count) end\n" % self.cond(), "if %s then error({ code = count }) end\n" % self.cond(), "if %s then error(\"level2\", 2) end\n" % self.cond(),
                   "assert(%s, \"assertion\")\n" % self.cond(), "local %s = function(a) shared += 1 return %s, a end\nnote(9, false, %s(%s))\n" % (n, x, n, self.num()), "local %s = debug.traceback()\nif count %% 7 == 0 then note(9, true, %s) end\n" % (n, n),
                   "note(9, false, getfenv(1) == getfenv(0))\n", "if %s then collectgarbage() end\n" % self.cond(), "switch = %s\n" % x, "if type(switch) == \"function\" then\nlocal other = switch\nswitch = nil\nnote(9, false, pcall(other, 1))\nend\n",
                   "local %s = {}\nfor q = 1, 3 do %s[q] = function() q += 1 return q + shared end end\nnote(9, false, %s[1](), %s[2](), %s[1]())\n" % (n, n, n, n, n),
                   "local a%s, b%s = %s, %s\na%s, b%s = b%s, a%s\nnote(9, false, a%s, b%s)\n" % (n, n, self.num(), self.value("k"), n, n, n, n, n, n), "string.gsub(\"abc\", \"%%w\", function(c) count += 1 return %s end)\n" % self.value("s"),
                   "for q in string.gmatch(\"a1b2\", \"%d\") do shared = (tonumber(q) :: number) end\n"]
        if self.vararg:
            options += ["note(9, false, select(\"#\", ...), (...))\n", "local %s = { ... }\nnote(9, false, #%s)\n" % (n, n), "note(9, false, select(2, ...))\n", "note(9, false, ...)\n"]
        if self.yields:
            options += ["note(9, false, coroutine.yield(%s))\n" % self.value("k"), "coroutine.yield()\n", "shared = (coroutine.yield(shared) or 1)\n", "note(9, false, pcall(function() coroutine.yield(%s) error(\"after\") end))\n" % x,
                        "note(9, false, pcall(coroutine.yield, 1))\n"] * 2
        return r.choice(options)

    def loop(self):
        r = self.r
        self.loops += 1
        saved = len(self.vars)
        c = r.random()
        i = self.fresh("i")
        n = r.choice([3, 5, 9, 12] if self.loops == 1 else [2, 3])
        if c < 0.45:
            self.vars.append((i, "i"))
            bounds = r.choice(["1, %d" % n, "1, %d" % n, "%d, 1, -1" % n, "0, %d, 2" % n, "1, %d, 0.5" % (n // 2), "-1, -%d, -1" % n, "%s, %s + %d" % (self.var("n") and "1" or "0", "1", n)])
            s = "for %s = %s do\n%send\n" % (i, bounds, self.block(r.choice([1, 2, 3])))
        elif c < 0.75:
            v = self.fresh("x")
            t = self.var("t")
            source = r.choice(["%s", "pairs(%s)", "ipairs(%s)", "next, %s"]) % (t or "{5, 6, 7, x = 1}")
            self.vars += [(i, "i"), (v, "n")]
            stop = "tick() if #%s > 40 then break end\n" % t if t else ""
            s = "for %s, %s in %s do\n%s%send\n" % (i, v, source, stop, self.block(r.choice([1, 2])))
        else:
            self.vars.append((i, "i"))
            body = self.block(r.choice([1, 2]))
            if c < 0.88:
                s = "local %s = 0\nwhile %s < %d do\n%s += 1\n%send\n" % (i, i, n, i, body)
            else:
                s = "local %s = 0\nrepeat\n%s += 1\n%suntil %s >= %d\n" % (i, i, body.replace("continue\n", "count += 1\n"), i, n)
        del self.vars[saved:]
        self.loops -= 1
        return s

    def running(self):
        """A loop that goes on long enough to be compiled in the middle, and in which something changes after that."""
        r = self.r
        self.loops += 1
        saved = len(self.vars)
        i, c = self.fresh("i"), self.fresh("c")
        n = r.choice([4, 10, 25, 60, 150])
        fns = self.fresh("fs")
        s = "local %s = 0\nlocal %s = {}\n" % (c, fns)
        state = [(self.fresh("n"), "n", r.choice(["0", "1", "1.5", "-3"])), (self.fresh("k"), r.choice("nstvb"), None)]
        for name, kind, value in state:
            s += "local %s = %s\n" % (name, value or self.value(kind, 2))
            self.vars.append((name, kind))
        head = r.randrange(12)
        inner = [(i, "i")]
        if head < 4:
            step = r.choice([("1, %d" % n), ("%d, 1, -1" % n), ("0, %g, 0.25" % (n / 4)), ("%s, %s" % (state[0][0], n)), ("1, #%s + %d" % (state[1][0], n) if state[1][1] in "ts" else "1, %d" % n), ("2^53 - %d, 2^53 + 2" % n), ("-%d, -1" % n)])
            open_, close = "for %s = %s do\n" % (i, step), "end\n"
        elif head < 6:
            v = self.fresh("x")
            t = r.choice(["table.create(%d, 1.5)" % n, "{1, 2, nil, 4, x = 5, y = 6, [100] = 7}", "string.split(string.rep(\"a,\", %d), \",\")" % n, "Object.new(3).items", state[1][0] if state[1][1] == "t" else "{3, 4, 5}"])
            open_, close = "for %s, %s in %s do\n" % (i, v, r.choice(["%s", "ipairs(%s)", "pairs(%s)", "next, %s"]) % t), "end\n"
            inner.append((v, "k"))
        elif head == 6:  # an iterator with a state of its own
            v = self.fresh("x")
            it = self.fresh("it")
            s += "local function %s(limit)\nlocal at = 0\nreturn function(%s)\nat += 1\nif at == %d then collectgarbage() end\nif at > limit then return nil end\nreturn at, %s, at * 2\nend\nend\n" % (it, r.choice(["", "a, b", "..."]), r.randrange(2, n + 1), r.choice(["at", "tostring(at)", "{at}", "shared"]))
            open_, close = "for %s, %s in %s(%d) do\n" % (i, v, it, n), "end\n"
            inner.append((v, "k"))
        elif head == 7:  # __iter, or __call as the iterator
            v = self.fresh("x")
            meta = r.choice(["__iter = function(t) return next, {10, 20, 30, a = 1} end", "__iter = function(t) return function(s, k) k = (k or 0) + 1 if k <= %d then return k, k / 2 end return nil end, t, nil end" % n, "__call = function(t, s, k) k = (k or 0) + 1 if k <= %d then return k, t end return nil end" % n])
            open_, close = "for %s, %s in setmetatable({}, { %s }) do\n" % (i, v, meta), "end\n"
            inner.append((v, "k"))
        elif head == 8:  # a coroutine as the iterator
            v = self.fresh("x")
            open_ = "for %s, %s in coroutine.wrap(function() for q = 1, %d do coroutine.yield(q, %s) end return nil end) do\n" % (i, v, n, r.choice(["q", "tostring(q)", "vector.create(q, 0, 0)", "nil"]))
            close = "end\n"
            inner.append((v, "k"))
        elif head < 11:
            open_, close = "local %s = 0\nwhile %s < %d do\n%s += 1\n" % (i, r.choice(["%s", "(%s + 0)", "%s and %s" % (state[0][0], "%s")]) % i, n, i), "end\n"
        else:
            open_, close = "local %s = 0\nrepeat\n%s += 1\nlocal done = %s >= %d\n" % (i, i, i, n), "until done\n"
        self.vars += inner
        body = "%s += 1\nif %s > 400 then break end\n" % (c, c)  # next to 2^53 a counter stands still
        at = r.randrange(1, n + 1)
        name, kind, _ = r.choice(state)
        change = r.choice(["%s = %s" % (name, self.odd()), "%s = %s" % (name, self.odd()), "%s = %s" % (name, self.value(kind)), "shared = %s" % self.odd(), "collectgarbage()", "break", "continue" if head < 11 else "count += 1", "error(\"in the loop\")", "text = \"\"",
                          "note(8, true, debug.info(1, \"sl\"), debug.traceback())", "%s = nil" % name, "return %s" % name, "setfenv(1, setmetatable({}, { __index = getfenv(1) }))", "%s = {%s}" % (name, name), "Object.get = function(self) return 7 end"])
        body += "if %s %s %d then %s end\n" % (c, r.choice(["==", "==", ">", "%% 7 =="]).replace("%%", "%"), at, change)
        if self.chance(0.35):
            body += "%s[#%s + 1] = function(q) %s return %s end\n" % (fns, fns, r.choice(["", "%s += 1" % state[0][0], "if type(%s) == \"number\" then %s += 1 end" % (i, i)]), r.choice([i, state[0][0], "%s, %s" % (i, name), "q"]))
        if self.chance(0.25) and self.loops < 2:  # another one inside
            body += self.running()
        body += self.block(r.choice([1, 1, 2]))
        if self.yields and self.chance(0.6):
            body += r.choice(["coroutine.yield(%s)\n" % i, "%s = coroutine.yield(%s) or %s\n" % (name, name, name), "if %s %% 3 == 0 then coroutine.yield() end\n" % c])
        body += r.choice(["%s += 1\n" % state[0][0], "%s = %s\n" % (state[0][0], self.num()), "note(7, false, %s, %s)\n" % (name, i), "if type(%s) == \"number\" then %s = %s * 0.5 + 1 end\n" % (state[0][0], state[0][0], state[0][0])])
        if head == 11:
            body = body.replace("continue\n", "count += 1\n")
        s += open_ + body + close
        del self.vars[saved + len(state):]
        s += "note(8, %s, %s, %s, %s, #%s)\n" % (r.choice(["true", "false"]), c, state[0][0], state[1][0], fns)
        s += "for q = 1, math.min(#%s, 3) do note(8, false, pcall(%s[q], q)) end\nif #%s > 1 then note(8, false, pcall(%s[#%s], 1), pcall(%s[1], 1)) end\n" % (fns, fns, fns, fns, fns, fns)
        self.loops -= 1
        return s

    def results(self):
        return ", ".join(self.value(self.r.choice("nnnstkov")) for _ in range(self.r.choice([1, 1, 1, 2, 3, 0])))

    def function(self):
        r = self.r
        name = self.fresh("f")
        kinds = [r.choice("nnnnttsbvok") for _ in range(r.choice([1, 2, 2, 3, 4]))]
        names = [self.fresh("p") for _ in kinds]
        saved = self.vars, self.loops, self.yields, self.vararg
        self.vars, self.loops, self.yields, self.vararg = list(zip(names, kinds)), 0, self.chance(0.15), self.chance(0.15)
        types = {"n": "number", "s": "string", "t": "{number}", "b": "buffer", "v": "vector"}
        noted = self.chance(0.35)
        params = [n + (": " + types[k] if noted and k in types and self.chance(0.7) else "") for n, k in zip(names, kinds)]
        native = "@native " if self.chance(0.05) else ""
        body = "tick()\n" if self.functions and self.chance(0.6) else ""
        body += self.block(r.choice([1, 2, 3, 4, 6])) + "return %s\n" % self.results()
        yields = self.yields
        s = "%slocal function %s(%s)\n%send\n" % (native, name, ", ".join(params + ["..."] * self.vararg), body)
        self.vars, self.loops, self.yields, self.vararg = saved
        self.functions.append((name, kinds, yields))
        return s

    def odd(self):
        return self.r.choice(EDGES)

    def mutation(self, f):
        """Something that changes what machine code may have relied on."""
        r = self.r
        return r.choice([
            "collectgarbage()", "shared = %s" % self.odd(), "shared = 0", "text = \"\"", "pcall(setmetatable, args[1], Point)", "pcall(table.freeze, args[1])", "Object.get = function(self, d) return %s end" % self.num(2), "Object.get = nil", "Object.__add = nil",
            "Object.__index = function(t, k) return %s end" % self.num(2), "Object.__index = Object", "%s = %s" % (f, r.choice(self.functions)[0]), "setfenv(%s, setmetatable({}, { __index = getfenv() }))" % f, "setfenv(%s, { })" % f, "getfenv(%s).extra = 1" % f, "switch = %s" % f,
            "count = %s" % r.choice(["0", "7", "1e300"]), "args[1] = %s" % self.odd(), "args[2] = %s" % self.odd(), "Object.__eq = function() return true end", "table.clear(Object.new(1).items)", "for q = 1, 60 do args[2] = {args[2], q} end args[2] = 1", "coroutine.wrap(function() %s = %s end)()" % (f, f)])

    def driver(self):
        """A loop that makes a function hot."""
        r = self.r
        name, kinds, yields = r.choice(self.functions)
        n = r.choice([6, 12, 30, 80, 200])
        self.vars, self.loops, self.yields, self.vararg = [], 1, False, False
        i = self.fresh("d")
        args = ["args[%d]" % (j + 1) for j in range(len(kinds))]
        special = sorted(r.sample(range(3, n + 1), min(n - 3, r.choice([1, 2, 3]))))
        s = "do\nlocal args = { %s }\n" % ", ".join(self.value(k) if k not in "ni" else r.choice(["1", "2.5", "3", "-4", "100"]) for k in kinds)
        self.vars = [("i", "i")]
        body = ""
        for at in special:
            if self.chance(0.5):
                j = r.randrange(len(kinds)) + 1
                body += "%s i == %d then args[%d] = %s\n" % ("elseif" if body else "if", at, j, self.odd())
            else:
                body += "%s i == %d then %s\n" % ("elseif" if body else "if", at, self.mutation(name))
        numbers = [j + 1 for j, k in enumerate(kinds) if k == "n"]
        if numbers and self.chance(0.7):
            j = r.choice(numbers)
            body += "%s type(args[%d]) == \"number\" then args[%d] += %s\n" % ("elseif" if body else "if", j, j, r.choice(["1", "0.5", "1e8", "2^30", "-1"]))
        body += "end\n" if body else ""
        special = "i > %d and i < %d" % (special[0] - 1, special[-1] + 2)
        call = "%s, %s" % (name, ", ".join(args))
        how = r.choice(["pcall", "pcall", "xpcall", "direct", "sort", "gsub", "add", "index", "resume"]) if not yields else r.choice(["resume", "resume", "wrap", "pcall"])
        if how == "pcall":
            body += "note(i, %s, pcall(%s))\n" % (special, call)
        elif how == "xpcall":
            body += "note(i, %s, xpcall(%s, handler, %s))\n" % (special, name, ", ".join(args))
        elif how == "direct":
            body += "local ok, e = pcall(function() local a, b = %s(%s) note(i, %s, a, b) return a end)\nif not ok then note(i, true, e) end\n" % (name, ", ".join(args), special)
        elif how == "sort":
            body += "note(i, %s, pcall(table.sort, {3, 1, 2}, function(a, b) %s(%s) return a < b end))\n" % (special, name, ", ".join(args))
        elif how == "gsub":
            body += "note(i, %s, pcall(string.gsub, \"ab\", \"%%w\", function(c) local x = %s(%s) return if type(x) == \"string\" then x else nil end))\n" % (special, name, ", ".join(args))
        elif how == "add":
            event = r.choice(list(EVENTS))
            body += "local a, b = setmetatable({}, { %s = function(a, b) return (%s(%s)) end }), 2\nif %d == 1 then b = setmetatable({}, getmetatable(a)) end\nnote(i, %s, pcall(function() return %s end))\n" % (event, name, ", ".join(args), r.randrange(2), special, EVENTS[event])
        elif how == "index":
            body += "local a = setmetatable({}, { __index = function(t, k) return (%s(%s)) end, __newindex = function(t, k, v) %s(%s) end })\nnote(i, %s, pcall(function() a.x = 1 return a.y, a[1] end))\n" % (name, ", ".join(args), name, ", ".join(args), special)
        elif how == "resume":
            body += "local co = coroutine.create(%s)\nlocal r = table.pack(coroutine.resume(co, %s))\nlocal rounds = 0\nwhile true do\nnote(i, %s, table.unpack(r, 1, r.n))\nrounds += 1\nif rounds > 4 or coroutine.status(co) ~= \"suspended\" then break end\nr = table.pack(coroutine.resume(co, rounds))\nend\nnote(i, %s, coroutine.status(co), %s)\n" % (
                name, ", ".join(args), special, special, r.choice(["coroutine.close(co)", "1", "debug.traceback(co)", "debug.info(co, 0, \"sl\")"]))
        else:
            body += "local w = coroutine.wrap(%s)\nnote(i, %s, pcall(w, %s))\nnote(i, %s, pcall(w, i))\n" % (name, special, ", ".join(args), special)
        if self.chance(0.3):
            body += self.block(1).replace("continue\n", "count += 1\n")
        c = r.random()
        if c < 0.6:
            s += "for i = 1, %d do\n%send\n" % (n, body)
        elif c < 0.8:
            s += "local i = 0\nwhile i < %d do\ni += 1\n%send\n" % (n, body)
        else:
            s += "local function %s(i)\n%sif i < %d then return %s(i + 1) end\nend\n%s(1)\n" % (i, body, min(n, 80), i, i)
        return s + "out(\"%s\", sum, shared, count, text)\nend\n" % i

    def program(self):
        r = self.r
        s = runtime.PRELUDE.replace("@SEED@", "1").replace("@FUEL@", "20000") + HELPERS
        for _ in range(r.choice([1, 1, 2, 3, 4])):
            s += self.function()
        for _ in range(r.choice([1, 2, 3])):
            s += self.driver()
        # loops in the main chunk, which is only entered once
        for _ in range(r.choice([0, 1, 1, 2])):
            self.vars, self.loops, self.vararg, self.yields = [("args", "k")], 0, True, False
            s += "do\nlocal args = 1\nout(\"loop\", pcall(function(...)\n%send))\nend\n" % self.running() if self.chance(0.5) else "do\nlocal args = 1\n%send\n" % self.running().replace("error(\"in the loop\")", "shared = 3")
        if self.chance(0.4):
            self.vars, self.loops, self.vararg, self.yields = [], 0, True, False
            s += "out(\"main\", pcall(function(...)\n" + self.block(3) + "end))\n" if self.chance(0.8) else "do\nlocal a = 1\n%send\n" % self.block(3)
        return s + "out(\"end\", sum, shared, count, text)\n"


def program(rng, size=None):
    return Hot(rng, size or 40).program().encode("utf-8")
