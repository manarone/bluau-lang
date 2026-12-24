"""Random Luau syntax, after upstream's fuzz/luau.proto and fuzz/protoprint.cpp.

Unlike upstream's, it keeps track of scopes, so that most names are bound and the type checker gets past them. The programs
are for the parser, the compiler and the type checker. Running them is allowed but mostly ends in an error; `runtime.py`
makes the programs that do something.
"""

NAMES = """_G _VERSION __add __call __concat __div __eq __idiv __index __iter __le __len __lt __mod __mode __mul __newindex
__pow __sub __type __unm __tostring __metatable abs assert band bit32 buffer byte ceil char clamp clear clone close concat
continue copy coroutine create data debug error export find floor format freeze function_ getmetatable gsub huge info insert
ipairs isfrozen len load match math max min move name newproxy next node nil_ number offset pack pairs pcall pi print rawequal
rawget rawlen rawset read remove require resume rep running select self setmetatable sort split status string sub table
thread tonumber tostring type typeof unpack utf8 value vector wrap write x xpcall y yield z""".split()

LIBRARIES = {
    "math": "abs acos asin atan atan2 ceil clamp cos cosh deg exp floor fmod frexp isfinite isinf isnan ldexp lerp log log10 "
            "map max min modf noise pow rad random randomseed round sign sin sinh sqrt tan tanh huge pi nan e phi tau",
    "bit32": "arshift band bnot bor btest bxor byteswap countlz countrz extract lrotate lshift replace rrotate rshift",
    "string": "byte char find format gmatch gsub len lower match pack packsize rep reverse split sub unpack upper",
    "table": "clear clone concat create find foreach foreachi freeze getn insert isfrozen maxn move pack remove sort unpack",
    "buffer": "copy create fill fromstring len readbits readf32 readf64 readi16 readi32 readi8 readstring readu16 readu32 "
              "readu8 tostring writebits writef32 writef64 writei16 writei32 writei8 writestring writeu16 writeu32 writeu8",
    "coroutine": "close create finally isyieldable resume running status wrap yield",
    "os": "clock date difftime time",
    "debug": "info traceback",
    "utf8": "char charpattern codepoint codes len offset",
    "vector": "abs angle ceil clamp create cross dot floor lerp magnitude max min normalize one sign zero",
}
LIBRARIES = {k: v.split() for k, v in LIBRARIES.items()}
GLOBALS = """assert error gcinfo getfenv getmetatable ipairs newproxy next pairs pcall print rawequal rawget rawlen rawset
require select setfenv setmetatable tonumber tostring type typeof unpack xpcall loadstring""".split()

PRIMITIVES = "any boolean buffer nil number string thread vector unknown never".split()
TYPE_FUNCTIONS = {
    "len": 1, "unm": 1, "add": 2, "sub": 2, "mul": 2, "div": 2, "idiv": 2, "pow": 2, "mod": 2, "concat": 2, "lt": 2, "le": 2,
    "eq": 2, "keyof": 1, "rawkeyof": 1, "index": 2, "rawget": 2, "setmetatable": 2, "getmetatable": 1, "and": 2, "or": 2,
    "not": 1, "singleton": 1, "union": 2, "intersect": 2, "refine": 2,
}
TYPES_LIBRARY = """types.any types.unknown types.never types.boolean types.number types.string types.thread types.buffer types.vector
types.singleton types.optional types.generic types.negationof types.unionof types.intersectionof types.newtable
types.newfunction types.copy""".split()
METAMETHODS = """__index __newindex __call __concat __unm __add __sub __mul __div __idiv __mod __pow __tostring __eq __lt __le __len
__iter __type __metatable __mode __gc __close""".split()

NUMBERS = """0 1 2 3 4 5 7 8 10 16 31 32 33 42 63 64 100 127 128 129 255 256 257 1000 1024 4095 32767 32768 65535 65536 1e6 8388607
8388608 16777215 16777216 2147483647 2147483648 4294967295 4294967296 9007199254740991 9007199254740992 9007199254740993
9223372036854775807 9223372036854775808 18446744073709551615 18446744073709551616 0.1 0.5 1.5 .5 5. 3.14159 1e10 1e15 1e16
1e17 1e100 1e300 1.7976931348623157e308 1e308 1e309 1e-5 1e-300 2.2250738585072014e-308 4.9406564584124654e-324 1e-324
0x0 0xff 0x7fffffff 0x80000000 0xffffffff 0x100000000 0x7fffffffffffffff 0xffffffffffffffff 0x10000000000000000 0b0 0b1010
0b11111111111111111111111111111111 1_000_000 0x_ff 0b1_0 123456789012345678901234567890 0.30000000000000004""".split()

BINARY = ["+", "-", "*", "/", "//", "%", "^", "..", "~=", "==", "<", "<=", ">", ">=", "and", "or"]
COMPOUND = ["+=", "-=", "*=", "/=", "//=", "%=", "^=", "..="]


class Scope:
    def __init__(self, vararg):
        self.locals = []
        self.vararg = vararg
        self.loops = 0


class Grammar:
    """One program. `typed` puts in annotations, `budget` is about how many nodes it gets."""

    def __init__(self, rng, typed=False, budget=120, classes=False):
        self.r = rng
        self.typed = typed
        self.classes = classes
        self.budget = budget
        self.functions = [Scope(True)]
        self.types = []  # (name, number of generics, number of packs)
        self.generics = []
        self.packs = []
        self.count = 0
        self.in_type_function = False

    # -- helpers --
    def chance(self, p):
        return self.r.random() < p

    def spend(self, n=1):
        self.budget -= n
        return self.budget > 0

    def fresh(self, prefix="v"):
        self.count += 1
        # some shadowing
        return prefix + str(self.r.randrange(max(1, self.count)) if self.chance(0.15) else self.count)

    def name(self):
        return self.r.choice(NAMES) if self.chance(0.4) else "n%d" % self.r.randrange(12)

    def declare(self, name):
        self.functions[-1].locals.append(name)

    def visible(self):
        return [n for f in self.functions for n in f.locals]

    def block(self, f):
        """Runs f in a scope of its own."""
        n = len(self.functions[-1].locals)
        t = len(self.types)
        out = f()
        del self.functions[-1].locals[n:]
        del self.types[t:]
        return out

    # -- expressions --
    def number(self):
        r = self.r
        c = r.random()
        if c < 0.55:
            return r.choice(NUMBERS)
        if c < 0.85:
            return str(r.randrange(0, 300))
        if c < 0.95:
            return repr(r.uniform(0, 1000))
        return repr(r.random() * 10 ** r.randrange(-320, 309))

    def string(self):
        r = self.r
        c = r.random()
        if c < 0.5:
            return '"%s"' % r.choice(NAMES)
        if c < 0.6:
            return '""'
        if c < 0.7:
            return "'%s'" % "".join(r.choice(["a", "%", "\\n", "\\0", "\\x41", "\\u{1F600}", "\\z  ", "\\'", "\\255", " ", "é"]) for _ in range(r.randrange(8)))
        if c < 0.8:
            eq = "=" * r.randrange(3)
            return "[%s[%s]%s]" % (eq, r.choice(["", "\n", "a\nb", "]", "a]", "--"]) + r.choice(["x", " "]), eq)
        if c < 0.9:
            return self.interpolated()
        return '"%s"' % ("ab%d" % r.randrange(100) * r.randrange(1, 12))

    def interpolated(self):
        parts = []
        for _ in range(self.r.randrange(4)):
            if self.chance(0.5):
                parts.append(self.r.choice(["a", " ", "\\{", "\\n", "%d", "%", "x y"]))
            else:
                e = self.expr()
                # {{ is an error
                parts.append("{ %s }" % e)
        return "`%s`" % "".join(parts)

    def expr(self, depth=0):
        r = self.r
        if not self.spend() or depth > 6:
            return r.choice(["nil", "true", "1", '"a"', self.variable()])
        c = r.random()
        d = depth + 1
        if c < 0.16:
            return self.number()
        if c < 0.26:
            return self.string()
        if c < 0.32:
            return r.choice(["nil", "true", "false"])
        if c < 0.50:
            return self.variable()
        if c < 0.53:
            return "..." if self.functions[-1].vararg else self.variable()
        if c < 0.64:
            return self.call(d)
        if c < 0.70:
            return self.prefix(d) + "." + self.name()
        if c < 0.74:
            return "%s[%s]" % (self.prefix(d), self.expr(d))
        if c < 0.79:
            return self.function("function", d)
        if c < 0.85:
            return self.table(d)
        if c < 0.88:
            return r.choice(["not ", "- ", "-", "#", "# ", "not not "]) + self.operand(d)
        if c < 0.96:
            return "%s %s %s" % (self.operand(d), r.choice(BINARY), self.operand(d))
        if c < 0.98:
            s = "if %s then %s" % (self.expr(d), self.expr(d))
            while self.chance(0.2):
                s += " elseif %s then %s" % (self.expr(d), self.expr(d))
            return "(%s else %s)" % (s, self.expr(d))
        if self.typed:
            return "(%s :: %s)" % (self.operand(d), self.type(2))
        return "(%s)" % self.expr(d)

    def operand(self, depth):
        e = self.expr(depth)
        simple = e.replace("_", "").replace(".", "").isalnum()
        return e if simple or self.chance(0.4) and "function" not in e and "if " not in e else "(%s)" % e

    def variable(self):
        names = self.visible()
        if names and self.chance(0.88):
            return self.r.choice(names[-12:] if self.chance(0.6) else names)
        if self.in_type_function and self.chance(0.8):
            return self.r.choice(TYPES_LIBRARY)
        if self.chance(0.5):
            return self.library()
        return self.r.choice(GLOBALS) if self.chance(0.8) else self.name()

    def library(self):
        lib = self.r.choice(list(LIBRARIES))
        return "%s.%s" % (lib, self.r.choice(LIBRARIES[lib]))

    def prefix(self, depth):
        c = self.r.random()
        if c < 0.75 or depth > 5:
            return self.variable()
        if c < 0.85:
            return self.call(depth + 1)
        if c < 0.93:
            return self.prefix(depth + 1) + "." + self.name()
        return "(%s)" % self.expr(depth + 1)

    def args(self, depth, most=4):
        n = min(self.r.randrange(most + 1), self.r.randrange(most + 1))
        return [self.expr(depth) for _ in range(n)]

    def call(self, depth):
        r = self.r
        c = r.random()
        if c < 0.15:
            f = "%s:%s" % (self.prefix(depth), self.name())
        elif c < 0.45:
            f = self.library() if self.chance(0.6) else r.choice(GLOBALS)
        else:
            f = self.prefix(depth)
        if self.typed and self.chance(0.03):
            f += "<<%s>>" % ", ".join(self.type(2) for _ in range(r.randrange(1, 3)))
        c = r.random()
        if c < 0.05:
            return f + " " + self.table(depth)
        if c < 0.08:
            return f + ' "%s"' % r.choice(NAMES)
        return "%s(%s)" % (f, ", ".join(self.args(depth)))

    def table(self, depth):
        items = []
        for _ in range(min(self.r.randrange(6), self.r.randrange(8))):
            c = self.r.random()
            if c < 0.35:
                items.append("%s = %s" % (self.name(), self.expr(depth)))
            elif c < 0.5:
                items.append("[%s] = %s" % (self.expr(depth), self.expr(depth)))
            elif c < 0.6:
                items.append("%s = %s" % (self.r.choice(METAMETHODS), self.function("function", depth)))
            else:
                items.append(self.expr(depth))
        return "{%s}" % (", ".join(items) + (self.r.choice([",", ";", ""]) if items else ""))

    def generic_list(self):
        """Declares generics, answers their text and how many to take off again."""
        if not self.typed or not self.chance(0.25):
            return "", 0, 0
        g = [self.r.choice("TUVKW") + (str(self.r.randrange(4)) if self.chance(0.3) else "") for _ in range(self.r.randrange(1, 4))]
        p = [self.r.choice("PQR") for _ in range(self.r.randrange(2))]
        self.generics += g
        self.packs += p
        return "<%s>" % ", ".join(g + [x + "..." for x in p]), len(g), len(p)

    def drop_generics(self, g, p):
        if g:
            del self.generics[-g:]
        if p:
            del self.packs[-p:]

    def function(self, head, depth, method=False):
        text, g, p = self.generic_list()
        args = [self.fresh("a") for _ in range(min(self.r.randrange(4), self.r.randrange(5)))]
        vararg = self.chance(0.2)
        shown = [a + (": " + self.type(1) if self.typed and self.chance(0.6) else "") for a in args]
        if vararg:
            shown.append("..." + (": " + self.type(2) if self.typed and self.chance(0.4) else ""))
        ret = ""
        if self.typed and self.chance(0.4):
            ret = ": " + self.return_type(1)
        scope = Scope(vararg)
        if method:
            scope.locals.append("self")
        scope.locals += args
        self.functions.append(scope)
        types = len(self.types)
        body = self.stats(self.r.randrange(1, 4), depth + 1)
        if self.chance(0.6):
            body += "return %s\n" % ", ".join(self.args(depth, 3))
        self.functions.pop()
        del self.types[types:]
        self.drop_generics(g, p)
        return "%s%s(%s)%s\n%send" % (head, text, ", ".join(shown), ret, body)

    # -- types --
    def type_name(self):
        """A type that has a name, with arguments if it takes some."""
        r = self.r
        if self.generics and self.chance(0.35):
            return r.choice(self.generics)
        if self.types and self.chance(0.75):
            name, g, p = r.choice(self.types)
            if g + p == 0 or self.chance(0.05):
                return name
            args = [self.type(3) for _ in range(g + (r.choice([-1, 1]) if self.chance(0.05) else 0))]
            for _ in range(p):
                args.append(self.pack(3))
            return "%s<%s>" % (name, ", ".join(args))
        if self.chance(0.4):
            f = r.choice(list(TYPE_FUNCTIONS))
            if f in ("and", "or", "not"):
                f = "add"
            return "%s<%s>" % (f, ", ".join(self.type(3) for _ in range(TYPE_FUNCTIONS[f])))
        return r.choice(PRIMITIVES)

    def pack(self, depth):
        c = self.r.random()
        if self.packs and c < 0.4:
            return self.r.choice(self.packs) + "..."
        if c < 0.7:
            return "..." + self.type(depth)
        return "(%s)" % ", ".join(self.type(depth) for _ in range(self.r.randrange(3)))

    def return_type(self, depth):
        c = self.r.random()
        if c < 0.7:
            return self.type(depth)
        if self.packs and c < 0.78:
            return self.r.choice(self.packs) + "..."
        if c < 0.85:
            return "..." + self.type(depth)
        return "(%s)" % ", ".join([self.type(depth) for _ in range(self.r.randrange(3))] + (["..." + self.type(depth)] if self.chance(0.2) else []))

    def type(self, depth=0):
        r = self.r
        if not self.spend() or depth > 4:
            return r.choice(PRIMITIVES)
        c = r.random()
        d = depth + 1
        if c < 0.32:
            return r.choice(PRIMITIVES)
        if c < 0.52:
            return self.type_name()
        if c < 0.60:
            return r.choice(['"%s"' % r.choice(NAMES), "true", "false", "'n%d'" % r.randrange(5)])
        if c < 0.74:
            items = []
            for _ in range(r.randrange(4)):
                access = r.choice(["read ", "write "]) if self.chance(0.12) else ""
                key = self.name() if self.chance(0.9) else '["%s"]' % r.choice(NAMES)
                items.append("%s%s: %s" % (access, key, self.type(d)))
            if self.chance(0.2):
                items.append("[%s]: %s" % (self.type(d), self.type(d)))
            elif not items and self.chance(0.6):
                return "{%s}" % self.type(d)
            return "{ %s }" % ", ".join(items)
        if c < 0.84:
            text, g, p = self.generic_list()
            args = [("%s: " % self.name() if self.chance(0.2) else "") + self.type(d) for _ in range(r.randrange(4))]
            if self.chance(0.15):
                args.append("..." + self.type(d))
            out = "%s(%s) -> %s" % (text, ", ".join(args), self.return_type(d))
            self.drop_generics(g, p)
            return "(%s)" % out
        if c < 0.88:
            return "typeof(%s)" % self.expr(4)
        if c < 0.92:
            return "(%s)?" % self.type(d)
        op = r.choice([" | ", " & "])
        return "(%s)" % op.join("(%s)" % self.type(d) for _ in range(r.randrange(2, 4)))

    def alias(self):
        r = self.r
        name = self.fresh("T")
        g = [r.choice("ABCDE") for _ in range(r.randrange(3))] if self.chance(0.4) else []
        g = list(dict.fromkeys(g))
        p = ["P"] if self.chance(0.1) else []
        shown = list(g)
        if g and self.chance(0.25):
            shown[-1] += " = " + self.type(3)
            if p:
                p = []
        # declared before its body, which makes recursive ones
        self.types.append((name, len(g), len(p)))
        self.generics += g
        self.packs += p
        body = self.type(0)
        self.drop_generics(len(g), len(p))
        params = shown + [x + "..." for x in p]
        return "%stype %s%s = %s\n" % (r.choice(["", "", "export "]), name, "<%s>" % ", ".join(params) if params else "", body)

    def type_function(self):
        name = self.fresh("F")
        old, self.in_type_function = self.in_type_function, True
        saved, self.functions = self.functions, [Scope(False)]
        typed, self.typed = self.typed, False
        args = [self.fresh("t") for _ in range(self.r.randrange(3))]
        self.functions[-1].locals += args
        body = "".join(self.type_function_stat(args) for _ in range(self.r.randrange(4)))
        body += "return %s\n" % self.type_value(args)
        self.functions, self.typed, self.in_type_function = saved, typed, old
        self.types.append((name, len(args), 0))
        return "type function %s(%s)\n%send\n" % (name, ", ".join(args), body)

    def type_value(self, args, depth=0):
        r = self.r
        c = r.random()
        if args and c < 0.35:
            return r.choice(args)
        if c < 0.55 or depth > 3:
            return r.choice(TYPES_LIBRARY[:9])
        d = depth + 1
        if c < 0.62:
            return "types.singleton(%s)" % r.choice(['"a"', "true", "nil", '"%s"' % self.name(), "1"])
        if c < 0.68:
            return "types.optional(%s)" % self.type_value(args, d)
        if c < 0.73:
            return "types.negationof(%s)" % self.type_value(args, d)
        if c < 0.83:
            return "types.%s(%s)" % (r.choice(["unionof", "intersectionof"]), ", ".join(self.type_value(args, d) for _ in range(r.randrange(1, 4))))
        if c < 0.9:
            fields = ", ".join("[types.singleton(\"%s\")] = %s" % (self.name(), self.type_value(args, d)) for _ in range(r.randrange(3)))
            return "types.newtable({%s})" % fields
        if c < 0.96:
            return "types.newfunction({ head = {%s} }, { head = {%s} })" % (self.type_value(args, d), self.type_value(args, d))
        return "types.copy(%s)" % self.type_value(args, d)

    def type_function_stat(self, args):
        r = self.r
        c = r.random()
        if not args or c < 0.2:
            v = self.fresh("t")
            s = "local %s = %s\n" % (v, self.type_value(args))
            args.append(v)
            return s
        a = r.choice(args)
        tag = r.choice("nil unknown never any boolean number string singleton negation union intersection table function class thread buffer generic".split())
        if c < 0.45:
            return "if %s:is(\"%s\") then return %s end\n" % (a, tag, self.type_value(args))
        if c < 0.6:
            return "if %s.tag == \"table\" then for k, v in %s:properties() do %s end end\n" % (a, a, r.choice([
                "print(k)", "return v.read or k", "return k", "error(k.tag)"]))
        if c < 0.7:
            return "if %s:is(\"union\") then for _, c in %s:components() do if c:is(\"%s\") then return c end end end\n" % (a, a, tag)
        if c < 0.8:
            return "if %s:is(\"table\") then %s:setproperty(types.singleton(\"%s\"), %s) end\n" % (a, a, self.name(), self.type_value(args))
        if c < 0.85:
            return "if %s:is(\"function\") then return %s:parameters().head[1] end\n" % (a, a)
        if c < 0.9:
            return "print(%s.tag, %s == %s)\n" % (a, a, self.type_value(args))
        return self.stat(3)

    # -- statements --
    def stats(self, n, depth):
        out = ""
        for _ in range(n):
            if self.budget <= 0:
                break
            out += self.stat(depth)
        return out

    def body(self, depth, loop=False):
        def f():
            if loop:
                self.functions[-1].loops += 1
            out = self.stats(self.r.randrange(4), depth + 1)
            if loop:
                if self.chance(0.12):
                    out += self.r.choice(["break\n", "continue\n"])
                self.functions[-1].loops -= 1
            if self.chance(0.06):
                out += "return %s\n" % ", ".join(self.args(depth, 2)) if not out.endswith(("break\n", "continue\n")) else ""
            return out
        return self.block(f)

    def condition(self, depth):
        """Mostly the conditions that refine types."""
        r = self.r
        names = self.visible()
        if not names or self.chance(0.35):
            return self.expr(depth + 2)
        v = r.choice(names)
        c = r.random()
        if c < 0.3:
            return "%s(%s) %s \"%s\"" % (r.choice(["type", "typeof"]), v, r.choice(["==", "~="]), r.choice(
                "nil number string table function thread buffer vector boolean userdata".split()))
        if c < 0.5:
            return r.choice(["%s", "not %s", "%s ~= nil", "%s == nil", "%s == true"]) % v
        if c < 0.65:
            return "%s.%s == %s" % (v, self.name(), r.choice(['"%s"' % r.choice(NAMES), "nil", "true", "1"]))
        if c < 0.8:
            return "%s %s %s" % (self.condition(depth + 1), r.choice(["and", "or"]), self.condition(depth + 1)) if depth < 5 else v
        return "%s %s %s" % (v, r.choice(["==", "~=", "<", ">="]), r.choice(names))

    def binding(self, prefix="v"):
        v = self.fresh(prefix)
        return v, v + (": " + self.type(1) if self.typed and self.chance(0.35) else "")

    def stat(self, depth=0):
        r = self.r
        if not self.spend() or depth > 6:
            return "local %s = %s\n" % (self.fresh(), self.variable())
        c = r.random()
        d = depth + 1
        if c < 0.26:
            names = [self.binding() for _ in range(1 if self.chance(0.75) else r.randrange(2, 5))]
            values = [self.expr(d) for _ in range(max(0, len(names) + r.choice([0, 0, 0, 0, -1, 1])))]
            for v, _ in names:
                self.declare(v)
            word = "const" if values and self.chance(0.08) else "local"
            if depth == 0 and len(names) == 1 and values and self.chance(0.03):
                word = "export " + word
            return "%s %s%s\n" % (word, ", ".join(t for _, t in names), " = " + ", ".join(values) if values else "")
        if c < 0.35:
            v = self.fresh("f")
            attribute = r.choice(["", "", "", "", "@native ", "@checked ", "@deprecated ", "@[deprecated {use = \"x\"}] "])
            self.declare(v)
            return attribute + self.function("local function " + v, d) + "\n"
        if c < 0.40:
            names = self.visible()
            base = r.choice(names) if names else self.name()
            path = "".join("." + self.name() for _ in range(r.randrange(3)))
            method = self.chance(0.4)
            return self.function("function %s%s%s" % (base, path, ":" + self.name() if method else ""), d, method) + "\n"
        if c < 0.50:
            return self.call(d) + "\n" if self.chance(0.95) else ";\n"
        if c < 0.58:
            targets = [self.target(d) for _ in range(1 if self.chance(0.8) else r.randrange(2, 4))]
            return "%s = %s\n" % (", ".join(targets), ", ".join(self.expr(d) for _ in range(max(1, len(targets) + r.choice([0, 0, -1, 1])))))
        if c < 0.62:
            return "%s %s %s\n" % (self.target(d), r.choice(COMPOUND), self.expr(d))
        if c < 0.72:
            head = "if %s then\n" % self.condition(d)
            if self.chance(0.02):
                v = self.fresh()
                head = "if local %s = %s then\n" % (v, self.expr(d))
            s = head + self.body(d)
            while self.chance(0.2):
                s += "elseif %s then\n" % self.condition(d) + self.body(d)
            if self.chance(0.4):
                s += "else\n" + self.body(d)
            return s + "end\n"
        if c < 0.75:
            return "while %s do\n%send\n" % (self.condition(d), self.body(d, True))
        if c < 0.78:
            return "repeat\n%suntil %s\n" % (self.body(d, True), self.condition(d))
        if c < 0.82:
            v, text = self.binding("i")
            step = ", " + self.expr(4) if self.chance(0.3) else ""
            limits = "%s, %s" % (self.expr(4), self.expr(4))

            def f():
                self.declare(v)
                return self.body(d, True)
            return "for %s = %s%s do\n%send\n" % (text, limits, step, self.block(f))
        if c < 0.87:
            names = [self.binding("k") for _ in range(r.randrange(1, 4))]
            source = ("%s(%s)" % (r.choice(["pairs", "ipairs", "next,", ""]), self.expr(d))) if self.chance(0.7) else self.call(d)

            def f():
                for v, _ in names:
                    self.declare(v)
                return self.body(d, True)
            return "for %s in %s do\n%send\n" % (", ".join(t for _, t in names), source, self.block(f))
        if c < 0.90:
            return "do\n%send\n" % self.body(d)
        if self.classes and c < 0.93 and depth == 0:
            return self.class_()
        if not self.typed:
            return self.metatable(d)
        if c < 0.97:
            return self.alias()
        if c < 0.985 and depth == 0:
            return self.type_function()
        return self.metatable(d)

    def class_(self):
        name = self.fresh("C")
        members = ""
        for _ in range(self.r.randrange(4)):
            if self.chance(0.5):
                members += "public %s%s\n" % (self.name(), ": " + self.type(2) if self.typed and self.chance(0.7) else "")
            else:
                members += self.function("%sfunction %s" % (self.r.choice(["public ", ""]), self.name()), 3, True) + "\n"
        self.declare(name)
        return "class %s\n%send\n" % (name, members)

    def metatable(self, depth):
        """The usual shape of a class made of a metatable."""
        v = self.fresh("M")
        self.declare(v)
        s = "local %s = {}\n" % v
        if self.chance(0.8):
            s += "%s.__index = %s\n" % (v, v)
        for _ in range(self.r.randrange(1, 4)):
            method = self.chance(0.6)
            s += self.function("function %s%s%s" % (v, ":" if method else ".", self.name() if self.chance(0.7) else self.r.choice(METAMETHODS)), depth, method) + "\n"
        o = self.fresh("o")
        self.declare(o)
        return s + "local %s = setmetatable(%s, %s)\n" % (o, self.table(depth), v)

    def target(self, depth):
        names = self.visible()
        c = self.r.random()
        if names and c < 0.45:
            return self.r.choice(names)
        base = self.r.choice(names) if names else self.name()
        if c < 0.75:
            return "%s.%s" % (base, self.name())
        if c < 0.92:
            return "%s[%s]" % (base, self.expr(depth + 1))
        return self.name()

    def program(self):
        mode = self.r.choice(["", "", "", "--!strict\n", "--!nonstrict\n", "--!nocheck\n", "--!optimize 2\n", "--!native\n", "--!nolint\n"])
        out = ""
        while self.budget > 0:
            out += self.stat(0)
        if self.chance(0.4):
            out += "return %s\n" % ", ".join(self.args(3, 2))
        return mode + out


def program(rng, typed=None, size=None):
    if typed is None:
        typed = rng.random() < 0.7
    if size is None:
        size = rng.choice([15, 40, 40, 80, 80, 150, 300])
    return Grammar(rng, typed, size).program().encode("utf-8")
