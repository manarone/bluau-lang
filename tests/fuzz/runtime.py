"""Random programs that run: they print what they compute, always end and never print an address or a time.

A program has shared tables, functions, coroutines and buffers. Its functions, which also serve as metamethods, comparators,
gsub replacements and iterators, do random things to that state: raise, yield, resize the table being traversed, collect
garbage. A fuel counter ends loops and recursion, and `cap` and `room` keep strings and tables small.
"""

PRELUDE = r"""math.randomseed(@SEED@)
local type, next, rawlen, tostring, print, pcall, select, error = type, next, rawlen, tostring, print, pcall, select, error
local fmt, concat, sbyte, ssub, frozen = string.format, table.concat, string.byte, string.sub, table.isfrozen
local gsub, find = string.gsub, string.find
local costatus, coclose, blen, bu8 = coroutine.status, coroutine.close, buffer.len, buffer.readu8
local fuel = @FUEL@
local function tick() fuel -= 1 if fuel < 0 then error("out of fuel", 0) end end
-- the text of a table or function has its address
local function cap(v)
	if type(v) ~= "string" then return v end
	if #v > 3000 then v = ssub(v, 1, 3000) end
	return if find(v, "0x%x%x%x%x%x%x%x%x") then (gsub(v, "0x%x+", "ADDR")) else v
end
local function room(t) tick() if type(t) == "table" and rawlen(t) > 1500 then error("no room", 0) end return t end
local function show(v, seen, depth)
	local t = type(v)
	if t == "number" then return if v ~= v then "nan" else fmt("%.17g", v)
	elseif t == "string" then
		if #v > 100 then
			local h = 0
			for i = 1, #v, #v // 64 + 1 do h = (h * 31 + sbyte(v, i)) % 4294967291 end
			return fmt("str[%d:%d]", #v, h)
		end
		return fmt("%q", v)
	elseif t == "table" then
		if seen[v] then return "<" .. seen[v] .. ">" end
		seen.n += 1
		seen[v] = seen.n
		local r, n = {}, 0
		for k, x in next, v do
			n += 1
			if n > 16 or depth > 3 then r[#r + 1] = "..." break end
			r[#r + 1] = show(k, seen, depth + 1) .. "=" .. show(x, seen, depth + 1)
		end
		return "{#" .. rawlen(v) .. (if frozen(v) then "f " else " ") .. concat(r, ",") .. "}"
	elseif t == "thread" then return "thread:" .. costatus(v)
	elseif t == "buffer" then
		local r = {}
		for i = 0, math.min(blen(v), 24) - 1 do r[i + 1] = fmt("%02x", bu8(v, i)) end
		return "buffer[" .. blen(v) .. ":" .. concat(r) .. "]"
	elseif t == "function" or t == "userdata" then return t
	end
	return tostring(v)
end
local lines = 0
local function out(label, ...)
	lines += 1
	if lines > 400 then return end
	local seen, r = { n = 0 }, {}
	for i = 1, math.min(select("#", ...), 40) do r[i] = show((select(i, ...)), seen, 0) end
	print(label, concat(r, " "))
end
"""

INTS = "0 1 2 3 4 5 6 7 8 9 10 12 16 20 24 31 32 33 63 64 65 100 127 128 255 256".split()
EDGES = """-0.0000012142656789020123 (-1/823543) -0.0000046705182874143545 0.0000012142656789020123 -1 -2 -3 -5 -8 -32 -33 -100 -0 0.5 -0.5 1.5 2.5 -1.5 2.9999 1e-300 5e-324 1e15 1e16 1e100 1.7976931348623157e308 -1e308 (0/0)
(-(0/0)) math.huge -math.huge 2147483647 2147483648 2147483649 -2147483647 -2147483648 -2147483649 4294967295 4294967296
4294967297 -4294967296 1073741823 1073741824 1073741825 67108863 67108864 67108865 134217728 9007199254740991 9007199254740992
9007199254740993 -9007199254740992 9223372036854775807 9223372036854775808 -9223372036854775808 18446744073709551615
18446744073709551616 65535 65536 32767 32768 -32768 -32769 16777215 16777216 8000 7999 8001 1e6""".split()
STRINGS = [r'""', '"a"', '"abc"', '"hello world"', r'"a\0b"', r'"\0"', r'"\255\254"', '"0x10"', '"10"', '" 12 "', '"1e5"', '"-0"', '"nan"', '"inf"',
           r'"line\nline\n"', '"key=val, k2=v2"', '"The quick brown fox"', '"aaaaaaaaab"', '"((a)(b(c)))"', '"%d"', '"héllo"', r'"\u{10FFFF}\u{7FF}"',
           r'"\xed\xa0\x80"', r'"\xc0\x80"', r'"\xf4\x90\x80\x80"', '"__index"', '"x"', '"y"', '"n"', '"aAbBcC123"', r'"\t \v\f\r"', '"0b101"', '"99999999999999999999"',
           'string.rep("ab", 40)', 'string.rep("x", 255)', 'string.rep("x", 256)', 'string.rep("z", 2000)', '"1_000"', '"0x"', '"1e"', '"0x1p4"', '"infinity"']
PATTERNS = ['"%a+"', '"(%a+)"', '"(%w+)=(%w+)"', '"."', '".-"', '"(.-)b"', '"%s*$"', '"^%s*(.-)%s*$"', '"%b()"', '"%f[%w]%w+"', '"()"', '"()a()"', '"(a*(.)%w(%s*))"',
            '"[^%s]+"', '"[a-c]+"', '"[%a_][%w_]*"', '"[]]"', '"[^]]"', '"[a-]"', '"[%"', '"["', '"[a"', '"%"', '"(a"', '"a)"', '"%1"', '"(a)%1"', '"(.)%1"', '"%b"', '"%bx"', '"%f"', '"%fa"',
            '"^"', '"$"', '"^$"', '"a?b?c?"', '"a-$"', '".*.*.*x"', r'"\0"', r'"[%z\1]"', '"%z"', '"%g+"', '"%p"', '"%x+"', '"%C%S"', '"[%-%]]"', '""', '"x*"', '"a+b"', '"(((((((((())))))))))"',
            '"' + "(a)" * 33 + '"', '"' + "a?" * 30 + '"', '"%d%d?"', '"[0-9]-[a-z]"', '"[z-a]"', '"%%"', '"a%"', '"[%"']
REPLACEMENTS = ['""', '"x"', '"%0"', '"%1"', '"<%0%0>"', '"%%"', '"%2"', '"%"', '"%9"', '"%a"', '"[%1]"']
FORMATS = ["%d", "%5d", "%-5d", "%05d", "%+d", "% d", "%.3d", "%i", "%u", "%c", "%x", "%X", "%#x", "%o", "%#o", "%e", "%.0e", "%E", "%f", "%.0f", "%.3f", "%10.4f", "%-10.2f",
           "%g", "%G", "%.17g", "%.99f", "%.20g", "%a", "%A", "%.3a", "%s", "%10s", "%-10s", "%.2s", "%.0s", "%q", "%%", "%*", "%5*", "%", "%y", "%100d", "%.100f", "%99d", "%#.3g", "%+.3e",
           "%ld", "%lld", "%5.2s", "%05s", "%-05d", "%+-5d", "%  d", "%0+5d", "%.d", "%.", "%5", "%-", "%#s", "%5c", "%99.99f", "%.50e", "%5%", "%s%s", "%d%s%g"]
PACKS = ["b", "B", "h", "H", "i", "I", "l", "L", "j", "J", "T", "f", "d", "n", "s", "s1", "s2", "s4", "s8", "s16", "z", "x", "X", "Xi", "Xi4", "Xb", "i1", "i2", "i3", "i4", "i5", "i7", "i8", "i9",
         "i15", "i16", "I1", "I3", "I8", "I16", "i0", "i17", "I99", "c0", "c1", "c5", "c10", "c", "c2147483648", ">", "<", "=", "!", "!1", "!2", "!4", "!8", "!16", "!17", "!3", " ", "y", "s3", "s0", "i99999999999"]
DATES = ["%Y-%m-%d", "*t", "!*t", "!%c", "!%x %X", "!%a %A %b %B %d %H %I %j %m %M %p %S %U %w %W %y %Y %Z %%", "%", "!%", "!%E", "!%Q", "", "!", "!%H:%M", "!*tx"]
INFO = ["s", "l", "n", "a", "f", "sln", "slnaf", "x", "", "aa", "ss", "lsnaf"]

# argument types: i integer, n number, s string, p pattern, t table, f function, v anything, b buffer, k key, V vector, c coroutine; ? optional, * any number
LIBRARY = """
math.abs n:n
math.acos n:n
math.asin n:n
math.atan n:n
math.atan2 n n:n
math.ceil n:n
math.floor n:n
math.clamp n n n:n
math.cos n:n
math.deg n:n
math.exp n:n
math.fmod n n:n
math.frexp n:n
math.ldexp n i:n
math.lerp n n n:n
math.log n n?:n
math.log10 n:n
math.map n n n n n:n
math.max n n*:n
math.min n n*:n
math.modf n:n
math.noise n n? n?:n
math.pow n n:n
math.rad n:n
math.random i? i?:n
math.round n:n
math.sign n:n
math.sqrt n:n
math.isnan n:v
math.isinf n:v
math.isfinite n:v
bit32.arshift i i:n
bit32.band i i*:n
bit32.bnot i:n
bit32.bor i i*:n
bit32.btest i i*:v
bit32.bxor i i*:n
bit32.byteswap i:n
bit32.countlz i:n
bit32.countrz i:n
bit32.extract i i i?:n
bit32.lrotate i i:n
bit32.lshift i i:n
bit32.replace i i i i?:n
bit32.rrotate i i:n
bit32.rshift i i:n
string.byte s i? i?:n
string.char i*:s
string.find s p i? v?:v
string.gsub s p r i?:s
string.len s:n
string.lower s:s
string.upper s:s
string.match s p i?:v
string.rep S N:s
string.reverse s:s
string.split s s?:t
string.sub s i i?:s
string.format F:s
string.pack P:s
string.unpack U:v
string.packsize Q:n
table.clone t:t
table.concat t s? i? i?:s
table.create N v?:t
table.find t v i?:v
table.freeze t:t
table.isfrozen t:v
table.maxn t:n
table.pack v*:t
table.unpack t i? i?:v
table.insert R v:v
table.insert R i v:v
table.remove t i?:v
table.sort t f?:v
table.clear t:v
table.move M:t
table.getn t:n
table.foreach t f:v
table.foreachi t f:v
buffer.create N:b
buffer.fromstring s:b
buffer.tostring b:s
buffer.len b:n
buffer.copy b i b i? i?:v
buffer.fill b i i i?:v
buffer.readi8 b i:n
buffer.readu8 b i:n
buffer.readi16 b i:n
buffer.readu16 b i:n
buffer.readi32 b i:n
buffer.readu32 b i:n
buffer.readf32 b i:n
buffer.readf64 b i:n
buffer.readbits b i i:n
buffer.readstring b i i:s
buffer.writei8 b i n:v
buffer.writeu8 b i n:v
buffer.writei16 b i n:v
buffer.writeu16 b i n:v
buffer.writei32 b i n:v
buffer.writeu32 b i n:v
buffer.writef32 b i n:v
buffer.writef64 b i n:v
buffer.writebits b i i n:v
buffer.writestring b i s i?:v
buffer.readvectorf32x2 b i:V
buffer.readvectorf32x3 b i:V
buffer.writevectorf32x2 b i V:v
buffer.writevectorf32x3 b i V:v
coroutine.create f:c
coroutine.resume c v*:v
coroutine.status c:v
coroutine.close c:v
coroutine.isyieldable :v
coroutine.wrap f:f
coroutine.running :c
utf8.char i*:s
utf8.codepoint s i? i?:n
utf8.len s i? i?:v
utf8.offset s i i?:v
vector.create n n n?:V
vector.magnitude V:n
vector.normalize V:V
vector.cross V V:V
vector.dot V V:n
vector.floor V:V
vector.ceil V:V
vector.abs V:V
vector.sign V:V
vector.clamp V V V:V
vector.max V V*:V
vector.min V V*:V
vector.lerp V V n:V
os.date D:v
os.difftime n n?:n
debug.info I:v
debug.traceback s? i?:s
assert v v?:v
tostring v:s
tonumber s i?:v
type v:s
typeof v:s
rawequal v v:v
rawget t k:v
rawset t k v:v
rawlen t:n
getmetatable v:v
setmetatable t t:t
select i v*:v
next t k?:v
ipairs t:v
pairs t:v
pcall f v*:v
xpcall f f v*:v
unpack t i? i?:v
newproxy v?:v
error v i?:v
""".strip().splitlines()
SPECS = []
for line in LIBRARY:
    name, rest = line.split(" ", 1)
    args, result = rest.rsplit(":", 1)
    SPECS.append((name, args.split(), result))
BY_RESULT = {}
for spec in SPECS:
    BY_RESULT.setdefault(spec[2], []).append(spec)

EVENTS = ["__index", "__newindex", "__call", "__concat", "__unm", "__add", "__sub", "__mul", "__div", "__idiv", "__mod", "__pow", "__eq", "__lt", "__le", "__len", "__iter", "__tostring"]
OPERATORS = ["+", "-", "*", "/", "//", "%", "^", "..", "==", "~=", "<", "<=", ">", ">="]


class Runtime:
    def __init__(self, rng, size):
        self.r = rng
        self.size = size
        self.scopes = [[]]  # (name, type)
        self.n = 0
        self.vararg = [False]
        self.depth = 0
        self.nt = rng.randrange(2, 6)
        self.nf = rng.randrange(3, 9)
        self.wild = rng.choice([0.02, 0.05, 0.12])  # how often an argument has another type
        self.edge = rng.choice([0.05, 0.15, 0.35])  # how often a number is an extreme one

    def chance(self, p):
        return self.r.random() < p

    def fresh(self, ty, prefix="v"):
        self.n += 1
        name = prefix + str(self.n)
        self.scopes[-1].append((name, ty))
        return name

    def local(self, *types):
        found = [n for scope in self.scopes for n, t in scope if t in types]
        return self.r.choice(found[-8:]) if found else None

    # -- values --
    def integer(self):
        return self.r.choice(EDGES if self.chance(self.edge) else INTS)

    def number(self, d=0):
        c = self.r.random()
        if c < 0.35:
            v = self.local("n")
            if v:
                return v
        if c < 0.6 or d > 3:
            return self.integer()
        if c < 0.7:
            return repr(round(self.r.uniform(-50, 50), 3))
        if c < 0.88:
            return "(%s %s %s)" % (self.number(d + 1), self.r.choice(["+", "-", "*", "/", "//", "%", "^"]), self.number(d + 1))
        if c < 0.91:
            return "#%s" % self.r.choice([self.table(d + 1, True), "(%s)" % self.string(d + 1)])
        if c < 0.93:
            return "(-%s)" % self.number(d + 1)
        return self.library_value("n", d)

    def string(self, d=0):
        c = self.r.random()
        if c < 0.25:
            v = self.local("s")
            if v:
                return v
        if c < 0.65 or d > 3:
            return self.r.choice(STRINGS)
        if c < 0.8:
            return "cap(%s .. %s)" % (self.string(d + 1), self.r.choice([self.string, self.number, self.number])(d + 1))
        if c < 0.86:
            return "`%s{%s}%s`" % (self.r.choice(["", "a", "%d "]), self.any(d + 1), self.r.choice(["", "\\n", "%"]))
        return "cap(%s)" % self.library_value("s", d)

    def table(self, d=0, simple=False):
        c = self.r.random()
        if c < 0.75 or simple or d > 3:
            v = self.local("t")
            return v if v and self.chance(0.4) else "T[%d]" % self.r.randrange(1, self.nt + 1)
        if c < 0.9:
            return self.constructor(d)
        return self.r.choice(["table.clone(%s)" % self.table(d + 1, True), "table.pack(%s)" % self.values(d + 1), "string.split(%s, %s)" % (self.string(d + 1), self.string(d + 1))])

    def constructor(self, d):
        items = []
        for _ in range(self.r.choice([0, 1, 2, 3, 5, 9, 17])):
            c = self.r.random()
            if c < 0.6:
                items.append(self.any(d + 1))
            elif c < 0.8:
                items.append("%s = %s" % (self.r.choice("x y z n a b".split()), self.any(d + 1)))
            else:
                items.append("[%s] = %s" % (self.safe_key(), self.any(d + 1)))
        return "{%s}" % ", ".join(items)

    def safe_key(self):
        return self.r.choice(["1", "2", "3", "4", "5", "7", "8", "9", "16", "17", "100", "-1", "0", "1.5", '"x"', '"y"', '"n"', '"k%d"' % self.r.randrange(20), "true", "false", "vector.create(1, 2, 3)", "2^53", "-0"])

    def key(self):
        c = self.r.random()
        if c < 0.12:
            return self.local("n", "s", "k") or "1"
        if c < 0.15:
            return self.r.choice(["nil", "(0/0)", self.integer()])
        return self.safe_key()

    def function(self, d=0):
        c = self.r.random()
        if c < 0.8 or d > 2 or self.depth > 3:
            v = self.local("f")
            return v if v and self.chance(0.3) else "F[%d]" % self.r.randrange(1, self.nf + 1)
        if c < 0.9:
            return self.r.choice(["print", "type", "next", "rawget", "select", "error", "pcall", "math.max", "string.rep", "table.unpack", "coroutine.yield", "coroutine.wrap(%s)" % self.function(3),
                                  "string.gsub", "rawlen", "tonumber", "setmetatable", "string.format"])
        return self.closure()

    def buffer(self, d=0):
        return "B[%d]" % self.r.randrange(1, 4) if self.chance(0.9) else self.r.choice(["buffer.create(%d)" % self.r.randrange(40), "buffer.fromstring(%s)" % self.string(3)])

    def vector(self, d=0):
        v = self.local("V")
        if v and self.chance(0.4):
            return v
        if d < 3 and self.chance(0.4):
            return self.r.choice(["(%s %s %s)" % (self.vector(d + 1), self.r.choice("+ - * / //".split()), self.r.choice([self.vector, self.number])(d + 1)), "(-%s)" % self.vector(d + 1), self.library_value("V", d)])
        return "vector.create(%s, %s, %s)" % (self.integer(), self.integer(), self.integer())

    def coroutine(self, d=0):
        v = self.local("c")
        if v and self.chance(0.5):
            return v
        return "C[%d]" % self.r.randrange(1, 4) if self.chance(0.8) else "coroutine.create(%s)" % self.function(2)

    def any(self, d=0):
        c = self.r.random()
        if c < 0.1:
            return self.r.choice(["nil", "true", "false"])
        if c < 0.2:
            v = self.local("v", "k")
            if v:
                return v
        if c < 0.5:
            return self.number(d)
        if c < 0.68:
            return self.string(d)
        if c < 0.82:
            return self.table(d)
        if c < 0.88:
            return self.function(d)
        if c < 0.91:
            return self.vector(d)
        if c < 0.93:
            return self.buffer(d)
        if c < 0.95:
            return self.coroutine(d)
        if d > 3:
            return "nil"
        if c < 0.97:
            return self.operation(d)
        return "%s[%s]" % (self.table(d + 1, True), self.key())

    def operation(self, d):
        """An operator on anything, which is how most metamethods get called."""
        op = self.r.choice(OPERATORS + ["#", "-", "()", "[]", "and", "or"])
        a = self.table(d + 1, True) if self.chance(0.7) else self.any(d + 1)
        if op == "#" or op == "-" and self.chance(0.5):
            return "(%s%s)" % (op, "(%s)" % a if a.startswith("-") else a)
        if op == "()":
            return "(%s)(%s)" % (a, self.values(d + 1))
        if op == "[]":
            return "(%s)[%s]" % (a, self.key())
        b = self.table(d + 1, True) if self.chance(0.5) else self.any(d + 1)
        if self.chance(0.3):
            a, b = b, a
        return "cap(%s %s %s)" % (a, op, b) if op == ".." else "(%s %s %s)" % (a, op, b)

    def values(self, d=0, most=4):
        out = [self.any(d + 1) for _ in range(min(self.r.randrange(most + 1), self.r.randrange(most + 1)))]
        if self.chance(0.08):
            out.append("..." if self.vararg[-1] else "table.unpack(%s)" % self.table(d + 1, True))
        return ", ".join(out)

    # -- library calls --
    def small(self):
        return self.r.choice(["0", "1", "2", "7", "33", "300", "-1", "1.9", "nil", "2e9", "1e300", "(0/0)", "-math.huge", "math.huge", "4294967296", "1073741825", "68719476736"])

    def argument(self, kind, d):
        r = self.r
        if self.chance(self.wild) and kind not in "SNRM":
            return self.any(d + 1)
        if kind == "i":
            v = self.local("n") if self.chance(0.15) else None
            return v or self.integer()
        if kind == "n":
            return self.number(d + 1)
        if kind == "s":
            return self.string(d + 1)
        if kind == "p":
            return r.choice(PATTERNS)
        if kind == "r":
            return r.choice([r.choice(REPLACEMENTS), self.function(3), self.table(3, True)])
        if kind == "t":
            return self.table(d + 1)
        if kind == "f":
            return self.function(d + 1)
        if kind == "b":
            return self.buffer(d + 1)
        if kind == "V":
            return self.vector(d + 1)
        if kind == "c":
            return self.coroutine(d + 1)
        if kind == "k":
            return self.key()
        if kind == "S":
            return r.choice(['"x"', '"ab"', '""', '"a%d"' % r.randrange(10), self.integer()])
        if kind == "N":
            return self.small()
        if kind == "R":
            return "room(%s)" % self.table(3, True)
        if kind == "M":  # a move with few elements, at any place
            start = r.choice(["1", "2", "0", "-1", "5", "2147483640", "-2147483648", "1.5", "2147483647", "-2147483640", "1e10"])
            to = r.choice(["1", "2", "3", "0", "-3", "10", "2147483640", "-2147483648", "2147483647", "1.5"])
            args = ["room(%s)" % self.table(3, True), start, "%s + %s" % (start, r.choice(["-1", "0", "1", "2", "5", "7", "2147483647"])), to]
            if self.chance(0.6):
                args.append(self.table(3, True))
            return ", ".join(args)
        if kind == "F":
            spec = "".join(r.choice(FORMATS) + r.choice(["", " ", "|"]) for _ in range(r.randrange(1, 4)))
            values = [r.choice([self.number, self.number, self.string, self.any])(d + 1) for _ in range(max(0, spec.count("%") + r.choice([0, 0, 0, -1, 1])))]
            return ", ".join(['"%s"' % spec] + values)
        if kind == "P":
            spec, values = [], []
            for _ in range(r.randrange(1, 5)):
                p = r.choice(PACKS)
                spec.append(p)
                if p[0] in "bBhHiIlLjJTfdn":
                    values.append(self.number(3))
                elif p[0] in "szc":
                    values.append(self.string(3))
            if self.chance(0.1) and values:
                values.pop()
            return ", ".join(['"%s"' % "".join(spec)] + values)
        if kind == "U":
            return '"%s", %s%s' % ("".join(r.choice(PACKS) for _ in range(r.randrange(1, 4))), self.string(3), ", " + self.integer() if self.chance(0.4) else "")
        if kind == "Q":
            return '"%s"' % "".join(r.choice(PACKS) for _ in range(r.randrange(1, 5)))
        if kind == "D":
            return '"!%s", %s' % (r.choice(DATES).lstrip("!"), r.choice(["0", "86400", "1e9", "951782400", "-1", "4102444800", "1e12", "1e18", "253402300800", "0.5", "(0/0)"]))
        if kind == "I":
            return r.choice(['%s, "%s"' % (self.function(3), r.choice(INFO)), '%d, "%s"' % (r.randrange(-1, 5), r.choice(INFO)), '%s, %d, "%s"' % (self.coroutine(3), r.randrange(4), r.choice(INFO))])
        return self.any(d + 1)

    def call(self, spec, d):
        name, kinds, _ = spec
        args = []
        for kind in kinds:
            if kind[-1] == "?" and self.chance(0.4):
                break
            count = self.r.randrange(5) if kind[-1] == "*" else 1
            args += [self.argument(kind[0], d) for _ in range(count)]
        if args and self.chance(self.wild / 3):
            args.pop()
        # the method syntax takes another path through the interpreter
        if name.startswith("string.") and args and args[0][0] == '"' and self.chance(0.4) and name not in ("string.pack", "string.char", "string.packsize"):
            first, rest = args[0], args[1:]
            if '", ' not in first:
                return "(%s):%s(%s)" % (first, name[7:], ", ".join(rest))
        if self.chance(0.06):
            return "L.%s(%s)" % (name, ", ".join(args)) if "." in name else "%s(%s)" % (name, ", ".join(args))
        return "%s(%s)" % (name, ", ".join(args))

    def library_value(self, result, d):
        return "(%s)" % self.call(self.r.choice(BY_RESULT[result]), d + 1)

    # -- functions --
    def closure(self, head="function"):
        n = self.r.randrange(4)
        self.scopes.append([])
        self.vararg.append(self.chance(0.3))
        self.depth += 1
        args = [self.fresh(self.r.choice(["v", "v", "v", "n", "s", "t"]), "a") for _ in range(n)]
        if self.vararg[-1]:
            args.append("...")
        body = "tick()\n" + self.block(self.r.randrange(1, 4))
        body += self.ending()
        self.depth -= 1
        self.vararg.pop()
        self.scopes.pop()
        return "%s(%s)\n%send" % (head, ", ".join(args), body)

    def ending(self):
        c = self.r.random()
        if c < 0.08:
            return "error(%s)\n" % self.any(2)
        if c < 0.12:
            return "error(%s, %s)\n" % (self.any(2), self.r.choice("0 1 2 3".split()))
        if c < 0.2:
            return "return coroutine.yield(%s)\n" % self.values(2)
        if c < 0.27:
            return "return %s(%s)\n" % (self.function(2), self.values(2))
        if c < 0.9:
            return "return %s\n" % self.values(1)
        return ""

    def comparator(self):
        a, b = "a", "b"
        return "function(a, b) tick() %s return %s end" % (self.r.choice(["", "", "", self.effect().strip()]), self.r.choice([
            "a < b", "a > b", "type(a) == type(b) and type(a) ~= \"table\" and a < b", "true", "false", "type(a) < type(b)", "rawequal(a, b)", "math.random() < 0.5", "a", "%s(a, b)" % self.function(3)]))

    def effect(self):
        """Something that changes the state under whatever is going on."""
        t = self.table(3, True)
        return self.r.choice([
            "table.clear(%s)\n" % t, "room(%s)[%s] = %s\n" % (t, self.safe_key(), self.any(3)), "room(%s)[%s] = nil\n" % (t, self.safe_key()),
            "for i = 1, %d do room(%s)[i] = i end\n" % (self.r.choice([3, 9, 40]), t), "for i = 1, %d do room(%s)[\"k\" .. i] = i end\n" % (self.r.choice([3, 9, 40]), t),
            "collectgarbage()\n", "table.insert(room(%s), %s)\n" % (t, self.any(3)), "table.remove(%s)\n" % t, "coroutine.yield(%s)\n" % self.values(2), "error(%s)\n" % self.any(3),
            "%s = setmetatable({}, MT[1])\n" % (t if t.startswith("T[") else "T[1]"), "setmetatable(%s, %s)\n" % (t, self.r.choice(["MT[1]", "MT[2]", "nil"])), "table.freeze(%s)\n" % t,
            "table.sort(%s, %s)\n" % (t, self.function(3)),
        ])

    # -- statements --
    def block(self, n):
        self.scopes.append([])
        out = "".join(self.stat() for _ in range(n))
        self.scopes.pop()
        return out

    def stat(self):
        r = self.r
        self.size -= 1
        c = r.random()
        deep = self.depth > 5 or self.size < 0
        if c < 0.12:
            ty = r.choice("nnnssttvvVcf")
            value = {"n": self.number, "s": self.string, "t": self.table, "v": self.any, "V": self.vector, "c": self.coroutine, "f": self.function}[ty](1)
            return "local %s = %s\n" % (self.fresh(ty), value)
        if c < 0.18:
            v = self.local("n")
            if v:
                return r.choice(["%s = %s\n" % (v, self.number(1)), "%s %s= %s\n" % (v, r.choice("+ - * / // % ^".split()), self.number(2))])
            v = self.local("s")
            return "%s = %s\n" % (v, self.string(1)) if v else "out(%s)\n" % self.string(1)
        if c < 0.27:
            t = self.table(2, True)
            return "room(%s)[%s] = %s\n" % (t, self.key(), self.any(1))
        if c < 0.45:
            spec = r.choice(SPECS)
            return "out(%d, %s)\n" % (self.n, self.call(spec, 1)) if self.chance(0.35) else "out(%d, pcall(%s))\n" % (self.n, "function(...) return %s end" % self.no_vararg(lambda: self.call(spec, 1)))
        if c < 0.50:
            return "out(%d, pcall(%s))\n" % (self.n, "function(...) return %s end" % self.no_vararg(lambda: self.operation(1)))
        if c < 0.57:
            return "out(%d, pcall(%s, %s))\n" % (self.n, self.function(2), self.values(1) or "nil")
        if c < 0.63:
            return self.coroutine_stat()
        if c < 0.68:
            return self.effect()
        if c < 0.72:
            return "setmetatable(%s, MT[%d])\n" % (self.table(3, True), r.randrange(1, 3))
        if c < 0.745:
            t = self.table(3, True)
            return "out(%d, pcall(table.sort, %s, %s)) out(%d, %s)\n" % (self.n, t, self.comparator(), self.n, t)
        if c < 0.77:
            return "out(%d, pcall(string.gsub, %s, %s, %s))\n" % (self.n, self.string(2), r.choice(PATTERNS), r.choice([self.function(2), self.table(2, True), r.choice(REPLACEMENTS)]))
        if deep:
            return "out(%d, %s)\n" % (self.n, self.any(2))
        self.depth += 1
        out = self.compound(c)
        self.depth -= 1
        return out

    def no_vararg(self, f):
        self.vararg.append(True)
        out = f()
        self.vararg.pop()
        return out

    def coroutine_stat(self):
        co = self.coroutine(2)
        return self.r.choice([
            "C[%d] = coroutine.create(%s)\n" % (self.r.randrange(1, 4), self.function(1)),
            "out(%d, coroutine.resume(%s, %s))\n" % (self.n, co, self.values(1) or "nil"),
            "out(%d, coroutine.resume(%s, %s))\n" % (self.n, co, self.values(1) or "nil"),
            "out(%d, coroutine.close(%s))\n" % (self.n, co),
            "out(%d, pcall(coroutine.wrap(%s), %s))\n" % (self.n, self.function(1), self.values(1) or "nil"),
            "for _ = 1, 4 do out(%d, coroutine.resume(%s, _)) end\n" % (self.n, co),
            "for x, y in coroutine.wrap(%s) do tick() out(%d, x, y) end\n" % (self.function(1), self.n),
            "out(%d, debug.traceback(%s))\n" % (self.n, co),
            "out(%d, pcall(coroutine.finally, %s))\n" % (self.n, self.function(1)),
        ])

    def loop_body(self):
        body = "tick()\n" + self.block(self.r.randrange(1, 3))
        if self.chance(0.12):
            body += "if %s then %s end\n" % (self.any(3), self.r.choice(["break", "continue"]))
        return body

    def compound(self, c):
        r = self.r
        if c < 0.82:
            s = "if %s then\n%s" % (self.any(1), self.block(r.randrange(1, 3)))
            if self.chance(0.5):
                s += "else\n%s" % self.block(1)
            return s + "end\n"
        if c < 0.86:
            self.scopes.append([])
            i = self.fresh("n", "i")
            lo, hi = r.choice([("1", "4"), ("4", "1"), ("0", "-3"), ("1", "10"), ("-2", "2"), ("1", "0"), (self.integer(), self.integer())])
            step = r.choice(["", "", "", ", -1", ", 2", ", 0.5", ", 0", ", 1e300", ", -0.1", ", " + self.integer()])
            s = "for %s = %s, %s%s do\n%send\n" % (i, lo, hi, step, self.loop_body())
            self.scopes.pop()
            return s
        if c < 0.94:
            self.scopes.append([])
            t = self.table(2, True)
            k, v = self.fresh("k", "k"), self.fresh("v", "x")
            head = r.choice(["%s", "pairs(%s)", "ipairs(%s)", "next, %s", "%s", "pairs(%s)"]) % t
            if self.chance(0.08):
                head = r.choice([self.function(1), "string.gmatch(%s, %s)" % (self.string(2), r.choice(PATTERNS)), "string.gmatch(%s, %s)" % (self.string(2), r.choice(PATTERNS)), "utf8.codes(%s)" % self.string(2)])
            extra = self.effect() if self.chance(0.3) else r.choice(["%s[%s] = nil\n" % (t, k), "%s[%s] = %s\n" % (t, k, v), "", ""])
            s = "for %s, %s in %s do\n%s%send\n" % (k, v, head, extra, self.loop_body())
            self.scopes.pop()
            return s
        if c < 0.96:
            v = self.fresh("n", "w")
            return "local %s = 0\nwhile %s < %d do\n%s += 1\n%send\n" % (v, v, r.randrange(1, 6), v, self.loop_body())
        if c < 0.97:
            v = self.fresh("n", "w")
            return "local %s = 0\nrepeat\n%s += 1\nlocal c%s = %s\n%suntil %s > 3 or c%s\n" % (v, v, v, self.any(2), self.loop_body().replace("continue", "break"), v, v)
        if c < 0.985:
            i = r.randrange(1, self.nf + 1)
            return "F[%d] = %s\n" % (i, self.closure())
        return "do\n%send\n" % self.block(r.randrange(1, 3))

    def metatable(self):
        fields = []
        for event in self.r.sample(EVENTS, self.r.randrange(1, 9)):
            value = self.function(1)
            if event in ("__index", "__newindex") and self.chance(0.4):
                value = self.table(3, True)
            if self.chance(0.4):
                value = self.closure()
            if self.chance(0.02):
                value = self.any(3)
            fields.append("%s = %s" % (event, value))
        if self.chance(0.12):
            fields.append('__mode = "%s"' % self.r.choice(["k", "v", "kv", "", "s"]))
        if self.chance(0.08):
            fields.append("__metatable = %s" % self.any(3))
        if self.chance(0.08):
            fields.append('__type = "%s"' % self.r.choice(["thing", ""]))
        return "{%s}" % ", ".join(fields)

    def program(self):
        r = self.r
        out = r.choice(["", "", "", "--!strict\n", "--!optimize 2\n", "--!optimize 0\n"])
        out += PRELUDE.replace("@SEED@", str(r.randrange(1000))).replace("@FUEL@", str(r.choice([60, 200, 600])))
        out += "local L = { math = math, bit32 = bit32, string = string, table = table, buffer = buffer, coroutine = coroutine, utf8 = utf8, vector = vector, os = os, debug = debug }\n"
        out += "local T, F, C, B, MT = {}, {}, {}, {}, {}\n"
        for i in range(1, self.nt + 1):
            out += "T[%d] = {}\n" % i
        for i in range(1, self.nf + 1):
            out += "F[%d] = function(...) tick() return ... end\n" % i
        out += "B[1], B[2], B[3] = buffer.create(0), buffer.create(16), buffer.fromstring(\"buffer contents, some\\0bytes\")\n"
        for i in range(1, self.nf + 1):
            if self.chance(0.8):
                out += "F[%d] = %s\n" % (i, self.closure())
        for i in range(1, 4):
            out += "C[%d] = coroutine.create(%s)\n" % (i, self.function(3))
        for i in range(1, self.nt + 1):
            out += "T[%d] = %s\n" % (i, self.constructor(1))
        out += "MT[1] = %s\nMT[2] = %s\n" % (self.metatable(), self.metatable())
        if self.chance(0.5):
            out += "setmetatable(T[1], MT[1])\n"
        while self.size > 0:
            if self.chance(0.2):
                out += self.stat()
            else:
                out += "out(\"block\", pcall(function(...)\n%s%send, %s))\n" % (self.no_vararg(lambda: self.block(r.randrange(1, 5))), "", self.any(2))
        out += "for i = 1, %d do out(\"T\", T[i]) end\n" % self.nt
        if self.chance(0.1):
            out += self.ending()
        return out


def program(rng, size=None):
    return Runtime(rng, size or rng.choice([8, 15, 25, 25, 40, 80])).program().encode("utf-8")
