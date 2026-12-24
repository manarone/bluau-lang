"""Programs for type inference: few names, few annotations, and much that changes a type from another scope.

Every program assigns some of its variables to `never` at the end of a block, so that the error shows what was inferred.
"""

NAMES = "a b c d e f".split()
FIELDS = "x y n next id".split()
STRINGS = ['"x"', '"y"', '"n"', '"next"', '"s"', '""']
TAGS = "number string boolean nil table function thread".split()
EVENTS = "__index __newindex __call __add __eq __lt __len __iter __concat __unm __tostring".split()


class Inferred:
    def __init__(self, rng, size):
        self.r, self.size = rng, size
        self.scope = []
        self.types = []  # names of aliases with the number of their parameters
        self.generics = []
        self.varargs = [True]
        self.loops = 0
        self.n = 0

    def chance(self, p):
        return self.r.random() < p

    def pick(self, *choices):
        c = self.r.choice(choices)
        return c() if callable(c) else c

    def name(self):
        return self.r.choice(self.scope[-7:]) if self.scope and not self.chance(0.02) else self.r.choice(NAMES)

    def bind(self):
        name = self.r.choice(NAMES)
        self.scope.append(name)
        return name

    # -- types --
    def type(self, d=0):
        r = self.r
        c = r.random()
        if d > 3 or c < 0.25:
            return r.choice(["number", "string", "boolean", "nil", "any", "unknown", "never", "{}", '"x"', "true", "thread", "buffer"][:r.choice([3, 5, 12])])
        if self.generics and c < 0.35:
            return r.choice(self.generics)
        if c < 0.50 and self.scope:
            return "typeof(%s)" % self.expr(3)
        if c < 0.58 and self.types:
            name, n = r.choice(self.types)
            return name + ("<%s>" % ", ".join(self.type(d + 1) for _ in range(n)) if n else "")
        def t():
            return self.type(d + 1)

        if c < 0.72:
            return self.pick(
                lambda: "index<%s, %s>" % (t(), r.choice(STRINGS + ["true", "number", "keyof<%s>" % t(), t()])), lambda: "keyof<%s>" % t(), lambda: "rawkeyof<%s>" % t(), lambda: "rawget<%s, %s>" % (t(), r.choice(STRINGS)),
                lambda: "%s<%s, %s>" % (r.choice("add sub mul div idiv pow mod concat lt le eq and or union intersect".split()), t(), t()), lambda: "%s<%s>" % (r.choice(["len", "unm", "not", "getmetatable"]), t()),
                lambda: "setmetatable<%s, %s>" % (t(), t()), lambda: "singleton<%s>" % t(), lambda: "refine<%s, %s>" % (t(), t()))
        return self.pick(
            lambda: "{%s}" % t(), lambda: "{ [%s]: %s }" % (t(), t()), lambda: "{ %s: %s, %s: %s? }" % (r.choice(FIELDS), t(), r.choice(FIELDS), t()), lambda: "{ read %s: %s, write %s: %s }" % (r.choice(FIELDS), t(), r.choice(FIELDS), t()),
            lambda: "(%s) -> %s" % (t(), t()), lambda: "((%s, ...%s) -> (%s, %s))" % (t(), t(), t(), t()), lambda: "(%s)?" % t(), lambda: "(%s | %s)" % (t(), t()), lambda: "(%s & %s)" % (t(), t()),
            lambda: "(<X>(X) -> %s)" % r.choice(["X", "{X}", "X?"]), lambda: "(<X...>(X...) -> (%s, X...))" % t())

    # -- expressions --
    def atom(self):
        return self.pick(self.name, self.name, self.name, self.name, "1", "2.5", lambda: self.r.choice(STRINGS), "true", "nil", "{}", "false")

    def place(self, d=0):
        c = self.r.random()
        if c < 0.55 or d > 1:
            return self.name()
        if c < 0.85:
            return "%s.%s" % (self.place(d + 1), self.r.choice(FIELDS))
        return "%s[%s]" % (self.place(d + 1), self.atom())

    def expr(self, d=0):
        r = self.r
        if d > 3 or self.chance([0.2, 0.5, 0.7, 0.8][d]):
            return self.atom()

        def e():
            return self.expr(d + 1)

        c = r.random()
        if c < 0.20:
            return self.place()
        if c < 0.34:
            return "(%s %s %s)" % (e(), r.choice("+ - * / // % ^ .. == ~= < <= > >= and or and or and or".split()), e())
        if c < 0.38:
            return "(%s %s)" % (r.choice(["not", "-", "#"]), e())
        if c < 0.52:
            return "%s(%s)" % (self.place(), ", ".join(e() for _ in range(r.randrange(3))) if self.chance(0.9) or not self.varargs[-1] else "...")
        if c < 0.58:
            return "%s:%s(%s)" % (self.place(), r.choice(FIELDS), e() if self.chance(0.5) else "")
        if c < 0.70:
            return self.table(d)
        if c < 0.80 and d < 4:
            return self.function(d)
        if c < 0.84:
            return "(if %s then %s else %s)" % (self.condition(d + 1), e(), e())
        if c < 0.88:
            return "(%s :: %s)" % (e(), self.type(2))
        return self.pick(
            lambda: "setmetatable(%s, %s)" % (e(), self.meta(d) if self.chance(0.7) else e()), lambda: "getmetatable(%s)" % e(), lambda: "table.insert(%s, %s)" % (self.place(), e()), lambda: "table.clone(%s)" % e(), lambda: "table.freeze(%s)" % e(),
            lambda: "(next(%s))" % e(), lambda: "rawget(%s, %s)" % (e(), e()), lambda: "select(%s, %s)" % (r.choice(["1", "2", '"#"']), e()), lambda: "table.unpack(%s)" % e(), lambda: "table.pack(%s, %s)" % (e(), e()),
            lambda: "tostring(%s)" % e(), lambda: "assert(%s)" % e(), lambda: "(pcall(%s, %s))" % (e(), e()), lambda: "coroutine.wrap(%s)" % e(), lambda: "string.format(%s, %s)" % (r.choice(['"%d"', '"%s %q"', '"%*"']), e()),
            lambda: "`%s {%s}`" % (r.choice(FIELDS), e()), lambda: "%s<<%s>>(%s)" % (self.name(), self.type(2), e()), lambda: "table.move(%s, 1, 2, 1, %s)" % (e(), e()), lambda: "math.max(%s, %s)" % (e(), e()), lambda: "%s.%s" % (r.choice(["math", "string", "table", "bit32"]), r.choice(["max", "len", "insert", "band", "x"])))

    def meta(self, d):
        return "{ %s }" % ", ".join("%s = %s" % (x, self.function(d) if self.chance(0.7) else self.expr(d + 1)) for x in self.r.sample(EVENTS, self.r.choice([1, 1, 2, 3])))

    def table(self, d):
        r = self.r
        items = []
        for _ in range(r.randrange(4)):
            c = r.random()
            if c < 0.6:
                items.append("%s = %s" % (r.choice(FIELDS), self.expr(d + 1)))
            elif c < 0.8:
                items.append(self.expr(d + 1))
            else:
                items.append("[%s] = %s" % (self.expr(d + 2), self.expr(d + 1)))
        return "{ %s }" % ", ".join(items)

    def signature(self):
        """Parameters and the generics in front of them; the caller restores the scope."""
        r = self.r
        generics = r.sample(["T", "U"], r.choice([1, 2])) if self.chance(0.12) else []
        self.generics = self.generics + generics
        types = [self.type(1) if self.chance(0.25 if not generics else 0.7) else None for _ in range(r.choice([0, 1, 1, 2, 2, 3]))]
        shown = ["%s%s" % (self.bind(), ": " + t if t else "") for t in types]
        var = self.chance(0.12)
        self.varargs.append(var)
        if var:
            shown.append("..." + (": " + self.type(2) if self.chance(0.3) else ""))
        ret = ": " + self.pick(lambda: self.type(1), lambda: self.type(1), lambda: "(%s, %s)" % (self.type(2), self.type(2)), "()") if self.chance(0.12) else ""
        return "%s(%s)%s" % ("<%s>" % ", ".join(generics) if generics else "", ", ".join(shown), ret)

    def body(self, n=None, last=True):
        """What stands in a function, with its end."""
        r = self.r
        s = self.block(r.randrange(3) if n is None else n)
        if last and self.chance(0.75):
            s += "return %s\n" % ", ".join(self.expr(1) for _ in range(r.choice([0, 1, 1, 1, 2])))
        return s

    def function(self, d=0, head="function"):
        n, generics, loops = len(self.scope), self.generics, self.loops
        self.loops = 0
        s = "%s%s\n%send" % (head, self.signature(), self.body(self.r.choice([0, 0, 1]) if d else None))
        del self.scope[n:]
        self.varargs.pop()
        self.generics, self.loops = generics, loops
        return s

    def condition(self, d=0):
        r = self.r
        p = self.place()
        c = r.random()
        if c < 0.35:
            return p
        if c < 0.50 and d < 3:
            return "(%s %s %s)" % (self.condition(d + 1), r.choice(["and", "or"]), self.condition(d + 1))
        if c < 0.60 and d < 3:
            return "not %s" % self.condition(d + 1)
        if c < 0.80:
            return '%s(%s) %s "%s"' % (r.choice(["type", "typeof"]), p, r.choice(["==", "~="]), r.choice(TAGS))
        return "%s %s %s" % (p, r.choice(["==", "~=", "<"]), self.expr(3))

    # -- statements --
    def block(self, n):
        saved, types = len(self.scope), len(self.types)
        s = "".join(self.stat() for _ in range(n))
        if self.chance(0.5):
            s += self.reveal(self.scope[saved:])
        del self.scope[saved:]
        del self.types[types:]
        return s

    def reveal(self, names):
        """Errors that show the types of some variables."""
        self.n += 1
        names = names[-3:] or self.scope[-1:]
        return "".join("local _%d%d: never = %s\n" % (self.n, i, x) for i, x in enumerate(names))

    def stat(self):
        r = self.r
        self.size -= 1
        c = r.random()
        if len(self.varargs) > 5 or self.size < -20:
            c /= 3
        e = self.expr
        if c < 0.18:
            count = r.choice([1, 1, 1, 1, 2])
            values = ", ".join(e() for _ in range(r.choice([1, 1, 1, count, 2]) if self.chance(0.9) else 0))
            return "local %s%s\n" % (", ".join(self.bind() + (": " + self.type(1) if self.chance(0.12) else "") for _ in range(count)), " = " + values if values else "")
        if c < 0.36:
            return "%s = %s\n" % (self.place(), e())
        if c < 0.39:
            return "%s, %s = %s, %s\n" % (self.place(), self.place(), e(1), e(1))
        if c < 0.42:
            return "%s %s= %s\n" % (self.place(), r.choice("+ - * / // % ^ ..".split()), e(2))
        if c < 0.52:
            return "%s(%s)\n" % (self.place(), ", ".join(e(1) for _ in range(r.randrange(3))))
        if c < 0.64:
            kind = r.random()
            if kind < 0.6:
                name = self.bind()
                return self.function(0, "local function " + name) + "\n"
            if kind < 0.8:
                return self.function(0, "function %s.%s" % (self.name(), r.choice(FIELDS))) + "\n"
            self.scope.append("self")
            s = self.function(0, "function %s:%s" % (self.name() if self.chance(0.9) else "self", r.choice(FIELDS))) + "\n"
            self.scope = [x for x in self.scope if x != "self"]
            return s
        if c < 0.76:
            s = "if %s then\n%s" % (self.condition(), self.block(r.randrange(3)))
            if self.chance(0.3):
                s += self.pick(lambda: "return %s\n" % e(1), "return\n", 'error("")\n', lambda: "break\n" if self.loops else "return\n")
            if self.chance(0.4):
                s += "else\n%s" % self.block(r.randrange(3)) if self.chance(0.7) else "elseif %s then\n%s" % (self.condition(), self.block(1))
            return s + "end\n"
        if c < 0.88:
            self.loops += 1
            n = len(self.scope)
            kind = r.random()
            if kind < 0.6:
                source = r.choice(["%s", "pairs(%s)", "ipairs(%s)", "next, %s"]) % self.place()
                s = "for %s in %s do\n" % (", ".join(self.bind() for _ in range(r.choice([1, 2, 2]))), source)
                s += self.block(r.randrange(3)) + "end\n"
            elif kind < 0.75:
                s = "for %s = 1, %s do\n%send\n" % (self.bind(), e(2), self.block(r.randrange(3)))
            elif kind < 0.9:
                s = "while %s do\n%send\n" % (self.condition(), self.block(r.randrange(3)))
            else:
                s = "repeat\n%suntil %s\n" % (self.block(r.randrange(3)), self.condition())
            del self.scope[n:]
            self.loops -= 1
            return s
        if c < 0.96:
            self.n += 1
            name = "T%d" % self.n
            generics = r.choice([[], [], ["T"], ["T", "U"]])
            old, self.generics = self.generics, generics
            if self.chance(0.4):
                self.types.append((name, len(generics)))  # may mention itself
                s = "type %s%s = %s\n" % (name, "<%s>" % ", ".join(generics) if generics else "", self.type())
            else:
                s = "type %s%s = %s\n" % (name, "<%s>" % ", ".join(generics) if generics else "", self.type())
                self.types.append((name, len(generics)))
            self.generics = old
            return s
        if c < 0.98:
            return "assert(%s)\n" % self.condition()
        return "do\n%send\n" % self.block(r.randrange(1, 3))

    def program(self):
        s = self.r.choice(["--!strict\n", "--!strict\n", "--!nonstrict\n", ""])
        for _ in range(self.r.randrange(1, 4)):  # something to work with
            s += "local %s = %s\n" % (self.bind(), self.pick("{}", "{}", lambda: self.table(1), lambda: self.function(1), "nil", '"x"', "1", lambda: "setmetatable({}, %s)" % self.meta(1)))
        while self.size > 0:
            s += self.stat()
        s += self.reveal(self.scope)
        if self.chance(0.4):
            s += "return %s\n" % self.expr(1)
        return s


def program(rng, size=None):
    return Inferred(rng, size or rng.choice([3, 5, 8, 14, 25])).program().encode("utf-8")
