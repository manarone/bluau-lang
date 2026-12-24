"""Results that nobody uses, or only on some paths, of everything that can be done without a real call.

Built-in functions, operators, loops over tables and callbacks run in a loop until they are fast. At some iterations an argument is of
another type, missing, or has a metatable that can be seen. Whether the result is thrown away, kept for one path or used at once, the
error, the metamethod and the callback have to show in the same way.
"""

import runtime

N = ["-1 / (823543 + i)", "i", "i + 0.5", "-i", "3", "i % 5", "2^i", "0"]
S = ['"hello"', '"a" .. i', '"k=v, k2=v2"', '"x"', '""', '"12"', '"héé"']
T = ["list", "list", "map", "{i, i + 1}", "{}"]
F = ["function(k, v) seen += 1 %s end", "function(k, v) note(k) %s end", "function(...) seen += select(\"#\", ...) %s end"]
# name, kinds of arguments: n number, s string, t table, f callback, p pattern, r replacement, v anything, u small integer, b buffer, c vector
LIBRARY = """math.abs n|math.acos n|math.asin n|math.atan n|math.atan2 nn|math.ceil n|math.clamp nnn|math.cos n|math.cosh n|math.deg n|math.exp n|math.floor n|math.fmod nn|math.frexp n|math.ldexp nu|math.lerp nnn|math.log n|math.log nn|math.log10 n
math.map nnnnn|math.max nn|math.max nnn|math.min nn|math.min nnn|math.modf n|math.noise nnn|math.pow nn|math.rad n|math.round n|math.sign n|math.sin n|math.sinh n|math.sqrt n|math.tan n|math.tanh n|math.isnan n|math.isinf n|math.isfinite n
bit32.arshift nu|bit32.band nn|bit32.band nnn|bit32.bnot n|bit32.bor nn|bit32.btest nn|bit32.bxor nn|bit32.byteswap n|bit32.countlz n|bit32.countrz n|bit32.extract nu|bit32.extract nuu|bit32.lrotate nu|bit32.lshift nu|bit32.replace nnu|bit32.replace nnuu|bit32.rrotate nu|bit32.rshift nu
string.byte s|string.byte su|string.byte suu|string.char u|string.char uu|string.find sp|string.find spu|string.format sv|string.gmatch sp|string.gsub spr|string.gsub sprn|string.len s|string.lower s|string.match sp|string.match spu|string.rep su|string.rep sus|string.reverse s|string.split s|string.split ss|string.sub su|string.sub suu|string.upper s|string.pack sn|string.unpack ss|string.packsize s
table.clear t|table.clone t|table.concat t|table.concat ts|table.concat tsuu|table.create u|table.create uv|table.find tv|table.find tvu|table.foreach tf|table.foreachi tf|table.freeze t|table.getn t|table.insert tv|table.insert tuv|table.isfrozen t|table.maxn t|table.move tuuu|table.move tuuut|table.pack vv|table.remove t|table.remove tu|table.sort t|table.sort tf|table.unpack t|table.unpack tuu
assert vv|getmetatable v|ipairs t|pairs t|next t|next tv|rawequal vv|rawget tv|rawlen t|rawset tvv|select uvv|select svv|setmetatable tt|tonumber v|tonumber su|tostring v|type v|typeof v|unpack t|unpack tuu|newproxy v|error v|pcall f|xpcall ff|getfenv v
buffer.create u|buffer.len b|buffer.readu8 bu|buffer.readi32 bu|buffer.readf64 bu|buffer.writeu8 bun|buffer.writei16 bun|buffer.writef32 bun|buffer.tostring b|buffer.fromstring s|buffer.fill bun|buffer.copy bub|buffer.readstring buu|buffer.writestring bus|buffer.readbits buu|buffer.writebits buun
vector.create nn|vector.create nnn|vector.magnitude c|vector.normalize c|vector.dot cc|vector.cross cc|vector.floor c|vector.abs c|vector.max cc|vector.min cc|vector.clamp ccc|vector.sign c|utf8.char u|utf8.len s|utf8.codepoint s|utf8.codepoint suu|utf8.offset su|utf8.codes s
coroutine.create f|coroutine.wrap f|coroutine.status v|coroutine.isyieldable v|debug.info us|debug.info fs|debug.traceback s|debug.traceback su"""
CALLS = [tuple(x.split(" ")) for line in LIBRARY.split("\n") for x in line.split("|")]
ODD = ["nil", "true", '"x"', '"7"', "{}", "M", "M", "M", "0/0", "2^40", "-1", "print", "vector.one", "newproxy(false)", "coroutine.create(print)"]

# built-in functions with arguments that the quick way takes, and valid ones that it leaves to a real call
QUICK = {
    "math.floor": (["i", "2.5"], ['"5.5"', '"0x10"']), "math.ceil": (["i + 0.5"], ['"5.5"']), "math.abs": (["-i"], ['"-3"']), "math.sqrt": (["i"], ['"9"']), "math.sign": (["-i"], ['"-3"']), "math.round": (["i + 0.5"], ['"2.5"']),
    "math.max": (["i, 2", "1, i, 3"], ['"4", "7"', '1, "7"', "1, 2, 3, 4, 5"]), "math.min": (["i, 2", "1, i, 3"], ['"4", "7"', '"0", 2, 3']), "math.clamp": (["i, 1, 5"], ['"7", 1, 5', '7, "1", 5']), "math.pow": (["i, 2"], ['"3", 2', '3, "2"']), "math.fmod": (["i, 3"], ['"7", 4', '7, "4"']),
    "math.exp": (["1"], ['"1"']), "math.log": (["i", "i, 2", "i, 10"], ['"8", 2', '8, "2"', "8, 3"]), "math.log10": (["i"], ['"100"']), "math.deg": (["i"], ['"3"']), "math.rad": (["i"], ['"180"']), "math.lerp": (["1, i, 0.5"], ['"1", 3, 0.5']), "math.ldexp": (["i, 2"], ['"3", 2', '3, "2"']),
    "math.modf": (["i + 0.5"], ['"2.5"']), "math.frexp": (["i"], ['"8"']), "math.isnan": (["i"], ['"1"']), "math.isinf": (["i"], ['"1"']), "math.isfinite": (["i"], ['"1"']), "math.atan2": (["0, i"], ['"0", 1']),
    "bit32.band": (["i, 3", "i, 7, 3"], ['"12", "10"', '12, "10"', "1, 2, 3, 4", ""]), "bit32.bor": (["i, 3"], ['"12", 3', "1, 2, 3, 4"]), "bit32.bxor": (["i, 3"], ['"12", 3', "1, 2, 3, 4"]), "bit32.bnot": (["i"], ['"12"']), "bit32.btest": (["i, 1"], ['"1", 1', "3, 2, 2, 2"]),
    "bit32.lshift": (["i, 1"], ['"1", 3', "1, 40", "1, -1"]), "bit32.rshift": (["i, 1"], ['"8", 1', "8, 40"]), "bit32.arshift": (["i, 1"], ['"8", 1', "8, 40", "-8, -1"]), "bit32.lrotate": (["i, 1"], ['"8", 1']), "bit32.rrotate": (["i, 1"], ['"8", 1']),
    "bit32.extract": (["i, 1", "i, 1, 2"], ['"255", 1', '255, "1", 2']), "bit32.replace": (["i, 1, 2"], ['"255", 1, 2', '255, 1, "2"']), "bit32.countlz": (["i"], ['"8"']), "bit32.countrz": (["i"], ['"8"']), "bit32.byteswap": (["i"], ['"8"']),
    "type": (["i"], ["M", "newproxy(true)"]), "typeof": (["i"], ["M", "vector.one"]), "tostring": (["i", '"s"', "-1 / (823543 + i)"], ["-1 / 823543", "M", "nil", "true"]), "tonumber": (["i"], ['"12"', '"zz"', '"11", 2']), "rawget": (["list, 1"], ["M, 1", 'list, "x"']), "rawset": (["list, 1, i"], ["{}, 1, 2"]), "rawlen": (["list"], ["M", '"abc"']),
    "rawequal": (["i, 1"], ["M, M", "list, list"]), "select": (['"#", 1, i', "2, 1, i"], ['"2", 5, 6', "-1, 5, 6"]), "table.unpack": (["{i, 2}", "list"], ["setmetatable({5}, {})", "{1, 2, 3}, 2", "{1, 2, 3}, 2, 9", '{1, 2, 3}, "2"']), "table.insert": (["list2, i"], ["setmetatable({}, {}), 1", "{1, 2}, 1, 5"]),
    "string.len": (['"abc"', "-1 / (823543 + i)"], ["123", "-1 / 823543"]), "string.rep": (['"ab", 2'], ["-1 / 823543, 2", '"ab", 2, -1 / 823543']), "string.upper": (['"ab"'], ["-1 / 823543"]), "string.reverse": (['"ab"'], ["-1 / (823543 + i)"]), "table.concat": (["{i, 2}", '{"a", i}, ","'], ["{-1 / 823543}", "{-1 / (823543 + i), 1, -1 / 823543}, i", '{"a", 1}, -1 / 823543']), "string.byte": (['"abc", 1', '"abc"'], ['"abc", 1, 3', '"abc", "2"', "65"]), "string.char": (["65"], ['"65"', "65, 66", ""]), "string.sub": (['"hello", 2', '"hello", 2, 3'], ['"hello", "2"', "12345, 2"]), "getmetatable": (["list"], ["M", '"s"', "i"]), "setmetatable": (["{}, nil"], ["{}, {}"]),
    "assert": (["i"], ["1, 2", "M"]), "vector.create": (["i, 1, 2"], ['"1", 2, 3', "1, 2"]), "vector.magnitude": (["vector.one"], []), "vector.dot": (["vector.one, vector.one"], []), "vector.floor": (["vector.one"], []), "vector.max": (["vector.one, vector.zero"], ["vector.one, vector.zero, vector.one"]),
    "buffer.readu8": (["buf, 1"], ['buf, "1"', "buf, 1.5"]), "buffer.readi32": (["buf, 0"], ['buf, "4"']), "buffer.readf64": (["buf, 0"], ['buf, "8"']), "buffer.writeu8": (["buf, 1, i"], ['buf, "1", 5', 'buf, 1, "5"', "buf, 1, 2^40"]), "buffer.writef32": (["buf, 0, i"], ['buf, 0, "1.5"']),
}

HELPERS = r"""local seen, notes = 0, {}
local function note(x) seen += 1 if #notes < 40 then notes[#notes + 1] = tostring(cap(tostring(x))) end return seen end
local function event(name, result, fails) return function(a, b) note(name) if fails and seen % 5 == 0 then error(name, 0) end return result end end
local M = setmetatable({3, 1, 2, x = 1}, { __index = event("index", 1, true), __newindex = event("newindex"), __len = event("len", 2, true), __add = event("add", 1), __sub = event("sub", 1, true), __mul = event("mul", 1), __div = event("div", 1), __mod = event("mod", 1), __pow = event("pow", 1), __idiv = event("idiv", 1), __unm = event("unm", 1, true),
	__concat = event("concat", "c", true), __eq = event("eq", true), __lt = event("lt", true, true), __le = event("le", true), __call = event("call", 1, true), __tostring = event("tostring", "M"), __iter = function(t) note("iter") return next, {1, 2} end })
local list, map, buf = {5, 3, 9, 1}, {a = 1, b = 2, x = 3}, buffer.create(16)
local total = 0
local function use(...) for k = 1, select("#", ...) do local x = select(k, ...) total = (total * 7 + (if type(x) == "number" and x == x and math.abs(x) < 1e9 then x // 1 elseif type(x) == "string" then #x elseif x then 3 else 1)) % 1000003 end end
"""


class Unused:
    def __init__(self, rng):
        self.r = rng
        self.n = 0

    def chance(self, p):
        return self.r.random() < p

    def fresh(self):
        self.n += 1
        return "x%d" % self.n

    def argument(self, kind):
        r = self.r
        if kind == "f":
            return r.choice(F) % r.choice(["", "", "", "return", "return nil", "return 1", "return false", "return k", "if seen % 7 == 0 then error(\"callback\") end", "if seen % 11 == 0 then coroutine.yield(k) end", "list[#list + 1] = 1 list[9] = nil", "map[k] = nil", "return {}", "return {} < {}"])
        if kind == "r":
            return r.choice(['"<%0>"', '"%1"', "map", "M", "setmetatable({}, {__index = function(t, k) note(k) return nil end})", self.argument("f"), self.argument("f"), '"%9"'])
        return r.choice({"n": N, "s": S, "t": T, "p": ['"l+"', '"(%w)(%w)"', '"x"', '"()"', '"[a"', '"%s*"', '"k"'], "u": ["1", "2", "0", "i % 4", "3", "-1"], "v": ["i", '"s"', "list", "nil", "true"], "b": ["buf"], "c": ["vector.one", "vector.create(i, 1, 2)"]}[kind])

    def odd(self, normal):
        """Usually an ordinary argument, and at some iterations something else."""
        r = self.r
        c = r.random()
        if c < 0.55:
            return normal
        if c < 0.90:
            return "(if i %s then %s else %s)" % (r.choice(["== 3", "== 40", "% 9 == 7", "> 50", "== 61"]), r.choice(ODD), normal)
        return r.choice(ODD)

    def call(self):
        r = self.r
        name, kinds = r.choice(CALLS)
        args = [self.odd(self.argument(k)) for k in kinds]
        if self.chance(0.06):
            args = args[:r.randrange(len(args) + 1)]
        elif self.chance(0.06):
            args.append(r.choice(ODD))
        if name.startswith("string.") and args and self.chance(0.3):
            return "(%s):%s(%s)" % (args[0], name[7:], ", ".join(args[1:]))
        if self.chance(0.12) and name.split(".")[-1] in self.locals:
            name = "l_" + name.split(".")[-1]
        return "%s(%s)" % (name, ", ".join(args))

    def from_local(self):
        """A built-in function in a local or an upvalue, and a branch between loading and calling it. The arguments are often valid, but
        nothing that the quick way takes."""
        r = self.r
        g, x = self.fresh(), self.fresh()
        name, args = r.choice([
            ("table.unpack", ["setmetatable({1, 2}, {})", "{1, 2, 3}, 2", "{1, 2, 3}, 1, 9", "M", "list, 1, 2"]), ("select", ['"#", 1, 2', "2, 5, 6", '"2", 5, 6', "-1, 5, 6"]), ("math.floor", ['"2.5"', "i", '"0x10"']), ("math.max", ['"7", 2', "1, 2, 3, i", "i"]), ("math.abs", ['"-3"', "-i"]), ("math.sqrt", ['"16"', "i"]),
            ("math.min", ['"3", i', "i, 1"]), ("math.fmod", ['"7", 2', "i, 3"]), ("math.clamp", ['"5", 1, 3', "i, 1, 3"]), ("bit32.band", ['"7", 3', "2^40, 3", "-1, 255", "1.5, 3"]), ("bit32.lshift", ['"1", 3', "1, 40", "1, -1"]), ("bit32.extract", ['"255", 1, 3', "i, 1"]), ("bit32.btest", ['"1", 1', "i, 1"]),
            ("string.sub", ["12345, 2, 3", '"hello", "2"', '"hello", 2', "i, 1"]), ("string.byte", ["65", '"abc", 1, -1', '"abc", "2"']), ("string.len", ["12345", '"abc"']), ("string.char", ['"65"', "65, 66", "65"]), ("type", ["M", "i"]), ("typeof", ["M", "vector.one"]), ("tostring", ["M", "i"]), ("tonumber", ['"0x1F"', "i", '" 5 "', '"zz"']),
            ("rawget", ["M, 1", "list, i"]), ("rawset", ["setmetatable({}, {}), 1, 2", "list, 1, 2"]), ("rawlen", ["M", '"abc"', "list"]), ("rawequal", ["M, M", "i, i"]), ("getmetatable", ["M", '"s"', "i"]), ("setmetatable", ["{}, nil", "{}, {}"]), ("assert", ["i, 2", "M"]),
            ("table.insert", ["setmetatable({1}, {}), 1", "list, 1", "{1, 2}, 1, 5"]), ("next", ["M", "list", "list, 1"]), ("vector.create", ['"1", 2, 3', "1, 2", "i, 2, 3"]), ("vector.dot", ["vector.one, vector.one"]), ("buffer.readu8", ['buf, "1"', "buf, 1"]), ("buffer.writeu8", ['buf, "1", 300', "buf, 1, i"]),
        ])
        where = "l_" + name.split(".")[-1] if self.chance(0.5) and name.split(".")[-1] in self.locals else name
        a = r.choice(args)
        if self.chance(0.3):
            a = "(if i %s then %s else %s)" % (r.choice(["== 3", "% 9 == 7", "> 50"]), r.choice(ODD), a.split(",")[0]) + a[len(a.split(",")[0]):] if "{" not in a and "(" not in a else a
        between = r.choice(["if i % 2 == 0 then seen += 1 end\n", "if i > 30 then total += 1 end\n", "for q = 1, i % 3 do total += q end\n", "local c = i > 20 and 1 or 2\ntotal += c\n", "while total < 0 do total += 1 end\n", ""])
        return "local %s = %s\n%s" % (g, where, between) + r.choice(["local %s = %s(%s)\nuse(%s)\n" % (x, g, a, x), "use(%s(%s))\n" % (g, a), "use((%s(%s)))\n" % (g, a), "local %s = %s(%s)\n" % (x, g, a), "use(pcall(%s, %s))\n" % (g, a), "do return (%s(%s)) end\n" % (g, a)])

    def commas(self, args):
        """How many arguments follow the first one."""
        depth = found = 0
        for c in args:
            depth += (c in "({") - (c in ")}")
            found += c == "," and depth == 0
        return found

    def leaves(self, k):
        """A function that calls a built-in one from a variable, often in the quick way, and then with something that needs a real call."""
        r = self.r
        name = r.choice(list(QUICK))
        quick, slow = QUICK[name]
        slow = slow + [", ".join([r.choice(ODD)] + (quick[0].split(", ")[1:] if "{" not in quick[0] else [])) for _ in range(2)] + ([""] if self.chance(0.1) else [])
        params = ["a", "b", "c", "d"]
        usual = r.choice(quick)
        count = max(r.choice([1, 2, 3]), self.commas(usual) + 1)
        args = ", ".join(params[:count])
        kind = self.chance(0.6)
        branch = r.choice(["if e then e = 1 end\n", "if e then e = 1 end\n", "for q = 1, (e or 0) do e = q end\n", "local w = e and 1 or 2\n", "while e do e = nil end\n", "", "if e then return nil end\n"])
        load = r.choice(["local g = %s\n%s", "local g = %s\n%s", "local z, g = 1, %s\n%s", "local g = e and print or %s\n%s"]) % ("up%d" % k if kind else name, branch)
        end = r.choice(["return (g(%s))", "return (g(%s))", "return g(%s)", "local x, y, z = g(%s) return x, y, z", "local x = g(%s) return x, a", "g(%s) return a, b", "local x = {g(%s)} return #x, x[1]", "return 1, (g(%s)), 2", "local x = 1 x = g(%s) return x", "return g(%s) == nil"]) % args
        s = "local up%d = %s\nlocal function leaf%d(a, b, c, d, e)\n%s%s\nend\n" % (k, name, k, load, end) if kind else "local function leaf%d(a, b, c, d, e)\n%s%s\nend\n" % (k, load, end)
        n = r.choice([3, 60, 150, 2500, 6500]) if self.chance(0.4) else r.choice([3, 40])
        call = r.choice(["leaf%d(%s)", "leaf%d(%s)", "pcall(leaf%d, %s)"])
        fast = (call % (k, usual)).replace(", )", ")")
        s += "do local list2 = {}\nfor i = 1, %d do use(%s) end\nfor i = 1, %d do\n" % (n, fast, r.choice([2, 4, 30]))
        for a in r.sample(slow, min(len(slow), 3)):
            s += "dirty(%s)\n" % ", ".join(r.choice(['"a"', "{}", "true", "4", "print", "nil", "M", "i"]) for _ in range(5)) if self.chance(0.7) else ""
            s += ("local r = table.pack(pcall(leaf%d, %s))\nif i < 4 then out(\"leaf\", table.unpack(r, 1, r.n)) end use(table.unpack(r, 1, r.n))\n" % (k, a)).replace(", ))", "))")
        return s + "end end\n"

    def operator(self):
        r = self.r
        a, b = self.odd(r.choice(N + ["list.x", "map.x", "list[i]", "#list"])), self.odd(r.choice(N))
        t = self.odd(r.choice(["list", "map"]))
        return r.choice(["%s %s %s" % (a, r.choice("+-*/%^"), b), "%s // %s" % (a, b), "%s %s %s" % (a, r.choice(["<", "<=", ">", "==", "~="]), b), "-%s" % (a if a[0] == "(" else "(%s)" % a), "#%s" % t, "%s.x" % t.replace("list", "(list)") if t[0] != "(" else t + ".x", "(%s)[%s]" % (t, b), "%s .. %s" % (self.odd('"a"'), b), "not %s" % a])

    def expression(self):
        return self.operator() if self.chance(0.3) else self.call()

    def statement(self, d=0):
        r = self.r
        if self.chance(0.22):
            return self.from_local()
        c = r.random()
        e = self.expression()
        x, y = self.fresh(), self.fresh()
        if c < 0.20:
            return "local %s = %s\n" % (x, e)  # never used
        if c < 0.32:
            return "%s\n" % self.call() if self.chance(0.5) else "local _ = %s\n" % e
        if c < 0.44:
            return "local %s = %s\nif %s then use(%s) end\n" % (x, e, r.choice(["i % 2 == 0", "i > 30", "i == 1000", "seen < 0"]), x)
        if c < 0.52:
            return "local %s = %s\nlocal %s = %s\nuse(%s)\n" % (x, e, y, self.expression(), y)
        if c < 0.58:
            return "local %s = %s\nnote(\"between\")\nuse(%s)\n" % (x, e, x)
        if c < 0.64:
            return "use(%s)\n" % e
        if c < 0.70:
            return "local %s, %s = %s\nuse(%s)\n" % (x, y, self.call(), r.choice([x, y]))
        if c < 0.75:
            return "local %s = %s and %s\n" % (x, r.choice(["i % 3 == 0", "list", "map.zz", "i > 20"]), e)
        if c < 0.80:
            return "if %s then end\n" % e
        if c < 0.92 and d < 2:
            t = self.odd(r.choice(["list", "map", "{1, 2, 3}", "{}"]))
            head = r.choice(["for k, v in pairs(%s) do", "for k, v in ipairs(%s) do", "for k, v in next, %s do", "for k, v in %s do", "for k in pairs(%s) do", "for _ in %s do", "for k, v in pairs(%s), 1 do", "for w in string.gmatch(%s, \"%%a\") do" if t[0] != "{" else "for k, v in ipairs(%s) do", "for k = 1, %s do" if self.chance(0.3) else "for k, v in pairs(%s) do"]).replace("%s", t).replace("%%", "%")
            return head + "\n" + r.choice(["", "", "tick()\n", "seen += 1\n", "list[k] = nil\n" if " k" in head else "", "if seen > 90 then break end\n", self.statement(d + 1)]) + "end\n"
        if c < 0.96:
            if any(w in e for w in ("concat", "rep", "..", "format")):
                e = "cap((%s))" % e  # or the text of a whole table in the same table doubles until the memory is full
            return "%s[%s] = %s\n" % (r.choice(["list", "map", "(if i == 45 then M else list)"]).replace("(if", "local z = (if").replace("list)", "list) z") if self.chance(0.2) else r.choice(["list", "map"]), r.choice(["i % 6 + 1", '"x"', "1"]), e)
        return "local %s = %s\n%s = nil\n" % (x, e, x)

    def program(self):
        r = self.r
        self.long = self.chance(0.12)  # until functions are hot without being asked to
        s = runtime.PRELUDE.replace("@SEED@", "1").replace("@FUEL@", "4000" if not self.long else "60000") + HELPERS
        self.locals = r.sample(["floor", "sub", "insert", "max", "band", "pairs", "ipairs", "unpack", "type", "select", "byte", "clone", "find", "gsub", "foreach"], 5)
        where = {n.split(".")[-1]: n for n, _ in CALLS}
        s += "local %s = %s\n" % (", ".join("l_" + n for n in self.locals), ", ".join(where[n] for n in self.locals))
        s += "local function dirty(a, b, c, d, e) local p, q, r, s, t = e, d, c, b, a local u, v, w = a, b, c return p, q, r, s, t, u, v, w end\n"
        for k in range(r.choice([0, 0, 1, 2, 4, 8])):
            s += self.leaves(k)
        for k in range(r.choice([1, 2, 3])):
            self.n = 0
            body = "".join(self.statement() for _ in range(r.choice([1, 1, 2, 3])))
            s += "local function f%d(i)\ntick()\n%send\n" % (k, body)
            inner = r.choice(["pcall(f%d, i)", "pcall(f%d, i)", "pcall(function() f%d(i) end)", "coroutine.resume(coroutine.create(f%d), i)"]) % k
            s += "for i = 1, %d do\nlocal before, ok, e = seen, %s\nif (not ok and (i < 130 or i %% 997 == 0)) or i < 3 or seen - before > 200 then print(i, ok, cap(e)) end\nend\n" % (r.choice([5, 70, 70, 120]) if not self.long else r.choice([2500, 7000]), inner)
            s += "print(%d, seen, total, concat(notes, \" \")) table.clear(notes) out(\"list\", list, map, buf)\nlist, map = {5, 3, 9, 1}, {a = 1, b = 2, x = 3}\n" % k
        return s


def program(rng, size=None):
    return Unused(rng).program().encode("utf-8")
