"""Many small functions without calls and loops, which an interpreter can run without a call frame, called from everywhere.

They compute with their parameters, constants, upvalues, globals and fields, with branches that go forward only. After a while an
argument, an upvalue or an element is something for which that isn't enough: a table with metamethods that look at the stack, fail or
yield, a string, nil. Call sites pass too few and too many arguments, want any number of results, have high register numbers, see
several closures of one function, and functions that are made anew, get another environment or are freed.
"""

import runtime

HELPERS = r"""local seen, count, yields = {}, 0, false
local function where(level) local s, l, n, a, v = debug.info(level, "slna") return s, l, n, a, v end
local function log(...) count += 1 if count < 150 then print("log", ...) end end
-- metamethods that look at who called them
local function event(name, result)
	return function(a, b)
		if count % 3 == 0 then log(name, where(2)) end
		if count % 7 == 0 then log(name, (string.gsub(debug.traceback("", 1), "\n", "|"))) end
		count += 1
		if count % 41 == 0 then error(name .. " failed") end
		if count % 29 == 0 then collectgarbage() end
		if yields and count % 5 == 0 then return coroutine.yield(name) or result end
		return result
	end
end
local O = setmetatable({ x = 5 }, { __add = event("add", 1), __sub = event("sub", 2), __mul = event("mul", 3), __div = event("div", 4), __mod = event("mod", 5), __pow = event("pow", 6), __idiv = event("idiv", 7), __unm = event("unm", 8),
	__index = event("index", 9), __newindex = event("newindex"), __len = event("len", 10), __lt = event("lt", true), __le = event("le", false), __eq = event("eq", true), __concat = event("concat", "c") })
local P = setmetatable({ y = 1 }, getmetatable(O))
local T, U = {1, 2, 3, x = 4, y = 5, n = 0}, {7, 8, x = 1}
local G1, G2 = 10, 20
"""

BINARY = ["+", "-", "*", "/", "%", "//", "^", "+", "-", "*"]
COMPARE = ["<", "<=", ">", ">=", "==", "~="]
FIELDS = ["x", "y", "n", "z"]
ODD = ["O", "P", "nil", '"7"', '"s"', "true", "false", "{}", "vector.one", "0/0", "2^53", "T", "U", "print"]


class Small:
    def __init__(self, rng):
        self.r = rng
        self.n = 0
        self.functions = []  # names, with the number of parameters

    def chance(self, p):
        return self.r.random() < p

    def fresh(self, prefix="v"):
        self.n += 1
        return prefix + str(self.n)

    def leaf(self, have, d=0):
        """An expression without calls."""
        r = self.r
        c = r.random()
        if c < 0.40 and have:
            return r.choice(have)
        if c < 0.55 or d > 2:
            return r.choice(["0", "1", "2", "0.5", "-1", "nil", "true", "false", '"k"', "100000", "G1", "u1", "u2", "u3", "global", "math.pi"])
        if c < 0.75:
            return "(%s %s %s)" % (self.leaf(have, d + 1), r.choice(BINARY), self.leaf(have, d + 1))
        if c < 0.88:
            t = r.choice(have + ["T", "U", "u3"])
            return r.choice(["%s.%s" % (t, r.choice(FIELDS)), "%s[%s]" % (t, r.choice(["1", "2", "3"] + have)), "#%s" % t])
        if c < 0.92:
            return "(%s %s %s)" % (self.leaf(have, d + 1), r.choice(["and", "or"]), self.leaf(have, d + 1))
        if c < 0.96:
            return "(%s %s %s)" % (self.leaf(have, d + 1), r.choice(COMPARE), self.leaf(have, d + 1))
        return r.choice(["-%s", "not %s"]) % r.choice(have + ["u1"])

    def body(self, have, d=0):
        r = self.r
        s = ""
        for _ in range(r.choice([0, 1, 1, 2, 3])):
            c = r.random()
            if c < 0.25:
                v = self.fresh()
                s += "local %s = %s\n" % (v, self.leaf(have))
                have.append(v)
            elif c < 0.45:
                s += "%s = %s\n" % (r.choice(have + ["u1", "u2", "global"]), self.leaf(have))
            elif c < 0.62:
                t = r.choice(have + ["T", "U", "u3"])
                s += "%s%s = %s\n" % (t, r.choice([".x", ".y", ".z", "[1]", "[2]", "[4]"] + ["[%s]" % x for x in have]), self.leaf(have))
            elif d < 2:
                s += "if %s then\n%s" % (r.choice([self.leaf(have), "%s %s %s" % (self.leaf(have, 2), r.choice(COMPARE), self.leaf(have, 2))]), self.body(list(have), d + 1))
                if self.chance(0.4):
                    s += "else\n%s" % self.body(list(have), d + 1)
                s += "end\n"
        if self.chance(0.35 if d else 0.85):
            s += "do return %s end\n" % ", ".join(self.leaf(have) for _ in range(r.choice([0, 1, 1, 1, 1, 2, 3, 5])))
        return s

    def function(self, many=False):
        r = self.r
        params = [self.fresh("p") for _ in range(r.choice([0, 1, 1, 2, 2, 3, 4]))]
        have = list(params)
        s = "function(%s)\n" % ", ".join(params)
        if many:  # needs a lot of registers
            names = [self.fresh("w") for _ in range(r.choice([20, 60, 100, 180]))]
            s += "local %s = %s\n" % (", ".join(names), r.choice(have + ["1"]))
            have += names[:2] + names[-2:]
        return s + self.body(have) + "end"

    def argument(self, have):
        r = self.r
        return r.choice(have) if have and self.chance(0.5) else r.choice(["i", "i", "1", "2.5", "T", "U", "a", "b"]) if self.chance(0.85) else "(if i == %d then %s else i)" % (r.choice([1, 5, 17, 18, 25, 33]), r.choice(ODD))

    def call(self, have, d=0):
        r = self.r
        f = r.choice(self.functions)
        args = [self.call(have, d + 1) if d < 2 and self.chance(0.2) else self.argument(have) for _ in range(r.choice([0, 1, 1, 2, 2, 3, 5]))]
        return "%s(%s)" % (f, ", ".join(args))

    def use(self, have):
        """A statement with calls."""
        r = self.r
        c = r.random()
        if c < 0.30:
            names = [self.fresh("c") for _ in range(r.choice([1, 1, 2, 3, 5]))]
            s = "local %s = %s\n" % (", ".join(names), self.call(have))
            have += names
            return s
        if c < 0.42:
            return "%s = %s\n" % (r.choice(have + ["a", "b"]), self.call(have))
        if c < 0.50:
            return self.call(have) + "\n"
        if c < 0.58:
            return "keep(%s)\n" % self.call(have)
        if c < 0.64:
            return "if %s then a = i end\n" % self.call(have)
        if c < 0.70:
            return "a = {%s, %s}\n" % (self.call(have), self.call(have))
        if c < 0.75:
            # a variable of the caller that the function changes
            f, v = self.fresh("h"), self.fresh("c")
            self.functions.append(f)
            s = "local %s = i\nlocal function %s(x) %s = x return %s end\nkeep(%s(%s), %s)\n" % (v, f, v, r.choice([v, "%s, x" % v, ""]), f, self.argument(have), v)
            s += "for q = 1, 3 do keep(%s(q), %s) end\n" % (f, v)
            self.functions.pop()
            have.append(v)
            return s
        if c < 0.80:
            return "keep(pcall(%s, %s))\n" % (r.choice(self.functions), self.argument(have))
        if c < 0.84:
            return "for q = 1, %d do b = %s end\n" % (r.choice([2, 20]), self.call(have))
        if c < 0.88:
            return "local %s = %s\n" % (", ".join(self.fresh("r") for _ in range(r.choice([30, 90, 150]))), self.call(have))
        k = r.randrange(len(self.made))
        f, make = self.made[k]
        return "if i %% %d == 0 then %s end\n" % (r.choice([3, 7, 19]), r.choice(["%s = %s" % (f, make), "%s = make%d(i, O)" % (f, k), "%s = other%d" % (f, k), "%s = nil collectgarbage() %s = make%d(i, T)" % (f, f, k), "setfenv(%s, {global = i})" % f, "%s = print and type" % f, "u1 = O", "u1 = i", "u3 = U", "u3 = T", "T.x = O", "T.x = i", "u2 = nil", "global = i", "collectgarbage()",
                                                                               "%s = loadstring(\"local a, b = ... return b, a\")" % f, "%s = setmetatable({}, {__call = function(self, x) return x, i end})" % f]))

    def places(self):
        """Call sites that see one function after another: some that stay, some that are freed and made again, some that aren't functions
        in Luau at all. Often enough that a site is given up."""
        r = self.r
        k = r.choice([2, 2, 3, 5])
        s = "do\nlocal fs = {}\nlocal function make(k, u1, u3)\nlocal u2 = k\n"
        for j in range(k):
            s += "if k == %d then return %s end\n" % (j + 1, self.function(self.chance(0.05)) if self.chance(0.85) else r.choice(["math.abs", "tostring", "O", "type", "loadstring(\"local a, b = ... return b, a, 1\")"]))
        n = r.choice([40, 300, 1500, 4000])
        s += "end\nfor k = 1, %d do fs[k] = make(k, k, T) end\n" % k
        args = r.choice(["i", "i, 2", "", "i, T, 3", "T, i", "a, b"])
        wanted = r.choice(["local x = %s keep(x)", "local x, y, z = %s keep(x, y, z)", "keep(%s)", "%s", "a = %s", "if %s then b = i end", "local t = {%s} keep(#t)"])
        which = r.choice(["fs[i %% %d + 1]" % k, "fs[if i %% 17 == 0 then %d else 1]" % k, "fs[i // 40 %% %d + 1]" % k, "fs[(i * i) %% %d + 1]" % k, "fs[if i < %d then 1 else %d]" % (n // 2, k)])
        again = r.choice(["", "if i %% %d == 0 then fs[i %% %d + 1] = make(i %% %d + 1, i, U) end\n" % (r.choice([1, 7, 50]), k, k), "if i %% %d == 0 then fs[1] = nil collectgarbage() fs[1] = make(1, i, T) end\n" % r.choice([20, 100, 501]), "if i %% %d == 0 then table.clear(fs) collectgarbage() for k = 1, %d do fs[k] = make(k, i, T) end end\n" % (r.choice([33, 400]), k)])
        s += "local bad = 0\nfor i = 1, %d do\n%slocal ok, e = pcall(function() local f = %s %s end)\nif not ok then bad += 1 if bad < 5 then print(i, cap(e)) end end\nend\n" % (n, again, which, wanted % ("f(%s)" % args))
        # the same without a function around each call, so that it stays one place
        s += "local function site(f, i) %s end\nfor i = 1, %d do\n%slocal ok, e = pcall(site, %s, i)\nif not ok then bad += 1 if bad < 9 then print(i, cap(e)) end end\nend\nprint(\"places\", bad, total, count)\nend\n" % (wanted % ("f(%s)" % args), n, again, which)
        return s

    def program(self):
        r = self.r
        s = runtime.PRELUDE.replace("@SEED@", "1").replace("@FUEL@", "6000") + HELPERS
        s += "local a, b, u1, u2, u3 = 1, 2, 3, 4, T\nglobal = 5\nlocal total = 0\nlocal function keep(...) for k = 1, select(\"#\", ...) do local x = select(k, ...) total = (total * 3 + (if type(x) == \"number\" and x == x and math.abs(x) < 1e6 then x elseif x then 7 else 1)) % 1000003 end return ... end\n"
        self.made = []
        for k in range(r.choice([1, 2, 3, 5])):
            make = self.function(self.chance(0.12))
            self.made.append(("f%d" % k, make))
            self.functions.append("f%d" % k)
        s += "local %s\n" % ", ".join(f for f, _ in self.made)
        for k, (f, make) in enumerate(self.made):
            # several closures of one function, with other upvalues
            s += "local function make%d(u1, u3) local u2 = u1 return %s end\nlocal other%d = make%d(2, U)\n%s = %s\n" % (k, make, k, k, f, r.choice(["make%d(1, T)" % k, make]))
        callers = []
        for k in range(r.choice([1, 2, 3])):
            have, name = [], "g%d" % k
            pre = "local %s\n" % ", ".join(self.fresh("r") for _ in range(r.choice([50, 120, 190]))) if self.chance(0.12) else ""  # high register numbers
            body = pre + "".join(self.use(have) for _ in range(r.choice([1, 2, 3, 4])))
            if self.chance(0.4):
                body += "do return %s end\n" % r.choice([self.call(have), "%s, %s" % (self.argument(have), self.call(have)), "(%s)" % self.call(have)])
            s += "local function %s(i)\ntick()\n%send\n" % (name, body)
            callers.append(name)
        if self.chance(0.4):
            s += "local function deep(i) local x = %s return deep(i + 1) end\n" % self.call([])
            callers.append("function(i) if i % 50 == 40 then return deep(i) end end")
        n = r.choice([10, 25, 60, 200])
        ways = ["pcall(g, i)", "pcall(g, i)", "xpcall(g, function(e) return cap(e), (string.gsub(debug.traceback(\"\", 2), \"\\n\", \"|\")) end, i)", "pcall(function() return g(i) end)"]
        s += "for i = 1, %d do\nfor k, g in {%s} do\n" % (n, ", ".join(callers))
        if self.chance(0.25):
            s += "yields = true\nlocal co = coroutine.create(g)\nlocal ok, e = coroutine.resume(co, i)\nfor step = 1, 6 do if costatus(co) ~= \"suspended\" then break end ok, e = coroutine.resume(co, step) end\nyields = false\n"
        else:
            s += "local ok, e, t = %s\n" % r.choice(ways)
        s += "if not ok and count < 400 then count += 1 print(i, k, cap(e)%s) end\nkeep(ok, e)\nend\nif i %% 20 == 0 then print(i, total, count) end\nend\n" % (", t" if "xpcall" in s[-400:] else "")
        for _ in range(r.choice([0, 0, 1, 1, 2])):
            s += self.places()
        return s + "out(\"end\", total, count, a, b, u1, u2, T, U, global)\n"


def program(rng, size=None):
    return Small(rng).program().encode("utf-8")
