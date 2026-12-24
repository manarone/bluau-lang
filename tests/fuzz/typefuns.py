"""Programs with user-defined type functions: bodies that build types with the library, change them, share them and print them.

Every variable of a body holds a type most of the time, so that a change of one can be seen through another. Each statement is in
a pcall of its own that prints the error. Nothing prints in the order of `pairs` over types, which upstream orders by address.
"""

KEYS = ["a", "b", "c", "x", "__index", "__call", "long name", ""]
TAGS = "nil boolean number string thread buffer table function any unknown never singleton union intersection negation class generic".split()
GETTERS = ("inner value indexer readindexer writeindexer metatable parameters returns generics components readparent writeparent name ispack "
           "properties").split()
ARGUMENTS = [
    "number", "string", "boolean", "nil", "any", "unknown", "never", '"a"', "true", "{ x: number }", "{ read x: number, y: string? }", "{ number }",
    "{ [string]: A }", "(number) -> string", "<T>(T, ...number) -> (T, ...string)", "<T, U...>(T, U...) -> U...", "A", "B", "G<number>", "number | string",
    "{ x: number } & { y: A }", "() -> ()", "R", "buffer", "thread",
]


class TypeFunctions:
    def __init__(self, rng, size):
        self.r = rng
        self.size = size
        self.names = []
        self.functions = []  # (name, number of parameters)
        self.wrong = rng.choice([0, 0.03, 0.1, 0.3])
        self.depth = 0

    def chance(self, p):
        return self.r.random() < p

    def odd(self):
        """Not what the library wants"""
        return self.r.choice(["nil", "1", '"s"', "true", "{}", "types", "print", "{ 1 }", self.name(), "newproxy", "math.huge"])

    def name(self):
        return self.r.choice(self.names)

    def key(self):
        r = self.r
        if self.chance(self.wrong):
            return r.choice([self.odd(), "types.string", "types.singleton(true)"])
        return "types.singleton(%s)" % quoted(r.choice(KEYS[:4] if self.chance(0.7) else KEYS))

    def type(self, d=0):
        r = self.r
        if self.chance(self.wrong):
            return self.odd()
        c = r.random()
        if c < 0.45 or d > 2:
            return self.name()
        if c < 0.62:
            return "types." + r.choice("number string boolean any unknown never buffer thread".split())
        if c < 0.7:
            return r.choice(["types.singleton(%s)" % quoted(r.choice(KEYS)), "types.singleton(true)", "types.singleton(nil)", 'types.generic("T")', 'types.generic("P", true)', "A", "B"])
        return self.made(d + 1)

    def types(self, d, most=3):
        return ", ".join(self.type(d) for _ in range(self.r.randint(0, most)))

    def generic_function(self, d=0):
        """Functions in functions that use each other's generics, in and out of scope"""
        r = self.r

        def part():
            if d < 3 and self.chance(0.4):
                return self.generic_function(d + 1)
            return r.choice(['types.generic("T")', 'types.generic("T")', 'types.generic("U")', "types.number", self.name()])

        def pack():
            tail = 'tail = types.generic("P", true)' if self.chance(0.3) else ""
            return "{ head = { %s }, %s }" % (", ".join(part() for _ in range(r.randint(0, 3))), tail)
        generics = [g for g in ('types.generic("T")', 'types.generic("U")', 'types.generic("P", true)') if self.chance(0.6)]
        return "types.newfunction(%s, %s, { %s })" % (pack(), pack(), ", ".join(generics))

    def made(self, d=0):
        r = self.r
        if self.chance(0.08):
            return self.generic_function(d)
        c = r.randrange(11)
        if c < 2:
            return "types.unionof(%s)" % self.types(d, 4)
        if c == 2:
            return "types.intersectionof(%s)" % self.types(d)
        if c == 3:
            return "types.optional(%s)" % self.type(d)
        if c == 4:
            return "types.negationof(%s)" % self.type(d)
        if c == 5:
            return "types.copy(%s)" % self.type(d)
        if c < 8:
            args = [self.fields(d), self.indexer(d) if self.chance(0.4) else "nil", self.type(d) if self.chance(0.2) else "nil"]
            return "types.newtable(%s)" % ", ".join(args[: r.randint(0, 3)])
        if c < 10:
            args = [self.pack(d), self.pack(d), self.list(d, "generics") if self.chance(0.5) else "nil"]
            return "types.newfunction(%s)" % ", ".join(args[: r.randint(0, 3)])
        if self.functions and self.chance(0.7):
            f, n = r.choice(self.functions)
            return "%s(%s)" % (f, ", ".join(self.type(d) for _ in range(n if self.chance(0.9) else r.randint(0, 3))))
        return "G(%s)" % self.type(d)

    def fields(self, d):
        r = self.r
        if self.chance(self.wrong):
            return self.odd()
        # Which one of two wrong fields the library finds first is up to the order of `pairs`, and so is which one of a name stays.
        wrong, self.wrong = self.wrong, 0 if self.chance(0.7) else self.wrong
        fields = {}
        for _ in range(1 if self.wrong else r.randint(0, 3)):
            value = self.type(d)
            if self.chance(0.3):
                value = r.choice(["{ read = %s }", "{ write = %s }", "{ read = %s, write = types.number }", "{} or %s"]) % value
            fields.setdefault("types.number" if self.wrong and self.chance(0.1) else self.key(), value)
        self.wrong = wrong
        return "{ %s }" % ", ".join("[%s] = %s" % x for x in fields.items())

    def indexer(self, d):
        form = self.r.choice(["{ index = %s, readresult = %s, writeresult = %s }", "{ index = %s, readresult = %s }", "{ index = %s }"])
        return form % tuple(self.type(d) for _ in range(form.count("%s")))

    def list(self, d, what="types"):
        r = self.r
        if what == "generics" and self.chance(0.9):
            items = [r.choice(['types.generic("T")', 'types.generic("U")']) for _ in range(r.randint(0, 2))]
            items += ['types.generic("P", true)'] * r.randint(0, 1)
        else:
            items = [self.type(d) for _ in range(r.randint(0, 4))]
            if items and self.chance(0.08):
                items[r.randrange(len(items))] = "nil"
        text = "{ %s }" % ", ".join(items)
        if self.chance(0.08):
            # reading it runs code that can change what is being read
            return "setmetatable(%s :: any, { __index = function(_, k) %s return if k == %d then %s else nil end })" % (
                text, self.change() if self.chance(0.5) else "", r.randint(1, 5), self.type(3))
        return text

    def pack(self, d):
        r = self.r
        if self.chance(self.wrong):
            return self.odd()
        if self.chance(0.1):
            return "setmetatable({} :: any, { __index = function(_, k) return if k == \"head\" then %s else %s end })" % (self.list(d), self.type(3))
        parts = []
        if self.chance(0.8):
            parts.append("head = " + self.list(d))
        if self.chance(0.3):
            parts.append("tail = " + r.choice([self.type(d), 'types.generic("P", true)']))
        return "{ %s }" % ", ".join(parts)

    def change(self):
        r = self.r
        v = self.name()
        c = r.randrange(9)
        if c < 3:
            method = r.choice(["setproperty", "setproperty", "setreadproperty", "setwriteproperty"])
            return "%s:%s(%s, %s);" % (v, method, self.key(), self.type(1) if self.chance(0.8) else "nil")
        if c < 5:
            method = r.choice(["setindexer", "setreadindexer", "setwriteindexer"])
            return "%s:%s(%s, %s);" % (v, method, self.type(1), self.type(1))
        if c == 5:
            return "%s:setmetatable(%s);" % (v, self.type(1))
        if c == 6:
            return "%s:setgenerics(%s);" % (v, self.list(1, "generics"))
        return "%s:%s(%s);" % (v, r.choice(["setparameters", "setreturns"]), ", ".join([self.list(1), self.type(1)][: r.randint(1, 2)]))

    def part(self):
        """A type that is inside of another one"""
        r = self.r
        v = self.name()
        return r.choice([
            "%s:components()[%d]" % (v, r.randint(1, 3)), "%s:inner()" % v, "%s:readproperty(%s)" % (v, self.key()), "%s:writeproperty(%s)" % (v, self.key()),
            "%s:parameters().head[%d]" % (v, r.randint(1, 2)), "%s:returns().head[1]" % v, "%s:%s().tail" % (v, r.choice(["parameters", "returns"])),
            "%s:generics()[%d]" % (v, r.randint(1, 2)), "%s:metatable()" % v, "%s:indexer().index" % v, "%s:readindexer().result" % v, "%s:writeindexer().result" % v,
        ])

    def question(self):
        r = self.r
        v = self.name()
        c = r.randrange(8)
        if c == 0:
            return "print(%s == %s, %s ~= %s)" % (v, self.type(2), v, self.name())
        if c == 1:
            return "print(%s:is(%s), %s.tag)" % (v, quoted(r.choice(TAGS)), v)
        if c == 2:
            return "print(%s:issubtypeof(%s))" % (v, self.type(1))
        if c == 3:
            return "print(tostring(%s))" % v
        if c == 4:
            return "local n = 0 for k, p in %s:properties() do n += 1 end print(n)" % v
        if c == 5:
            return "for i, c in %s:components() do print(i, c.tag, c == %s) end" % (v, self.name())
        if c == 6:
            return "local x = %s:%s() print(typeof(x), if typeof(x) == \"table\" then #x else x)" % (v, r.choice([g for g in GETTERS if g != "properties"]))
        return "print(%s.%s)" % (v, r.choice(["tag", "nothing", "type"]))

    def statement(self, indent):
        r = self.r
        c = r.random()
        pad = "    " * indent
        if self.depth < 2 and c < 0.06:
            self.depth += 1
            body = "\n".join(self.statement(indent + 1) for _ in range(r.randint(1, 3)))
            self.depth -= 1
            if self.chance(0.5):
                return "%sfor _ = 1, %d do\n%s\n%send" % (pad, r.randint(1, 4), body, pad)
            return "%stry(function() if %s:is(%s) then\n%s\n%send end)" % (pad, self.name(), quoted(r.choice(TAGS)), body, pad)
        if c < 0.4:
            what = "%s = %s" % (self.name(), self.made())
        elif c < 0.6:
            what = self.change().rstrip(";")
        elif c < 0.75:
            what = "%s = %s" % (self.name(), self.part())
        else:
            what = self.question()
        return "%stry(function() %s end)" % (pad, what)

    def function(self, i):
        r = self.r
        n = r.randint(1, 3)
        params = ["p%d" % k for k in range(1, n + 1)]
        locals_ = ["v%d" % k for k in range(1, r.randint(1, 4) + 1)]
        self.names = params + locals_
        name = "f%d" % i
        lines = ["%stype function %s(%s)" % (r.choice(["", "", "export "]), name, ", ".join(params)),
                 "    local function try(f: any) local ok, e = pcall(f) if not ok then print(e) end end"]
        lines += ["    local %s: any = %s" % (v, r.choice(params + ["types.newtable()", "types.newfunction()", "types.string"])) for v in locals_]
        lines += [self.statement(1) for _ in range(r.randint(1, self.size))]
        if self.chance(0.5):
            lines.append("    for i, v in { %s } do try(function() print(i, tostring(v)) end) end" % ", ".join(self.names))
        lines.append("    return %s" % (self.type(1) if self.chance(0.9) else r.choice(["nil", "error(\"stop\")", "1", "%s, %s" % (self.name(), self.name())])))
        lines.append("end")
        self.functions.append((name, n))
        return "\n".join(lines)

    def program(self):
        r = self.r
        out = [r.choice(["--!strict", "--!nonstrict", ""]), "--!nolint", "type A = { a: number, b: string? }", "type B = \"x\" | A | ((A) -> B2)", "type B2 = { read b: boolean }",
               "type G<T> = { v: T, a: A }", "type R = { next: R?, x: number }"]
        self.names = ["nil"]
        bodies = [self.function(i) for i in range(1, r.randint(1, 3) + 1)]
        uses = []
        for i in range(1, r.randint(1, 4) + 1):
            f, n = r.choice(self.functions)
            args = [r.choice(ARGUMENTS) for _ in range(n if self.chance(0.95) else r.randint(0, 3))]
            if self.chance(0.15) and args:
                g, m = r.choice(self.functions)
                args[0] = "%s<%s>" % (g, ", ".join(r.choice(ARGUMENTS) for _ in range(m)))
            uses.append("local u%d: %s<%s> = %s" % (i, f, ", ".join(args), r.choice(["false", "nil", "{ zzz = 1 }", '"q"', "u%d" % (i - 1) if i > 1 else "0"])))
        blocks = bodies + uses if self.chance(0.8) else uses + bodies
        return "\n".join(out + blocks) + "\n"


def quoted(s):
    return '"%s"' % s


def program(rng, size=None):
    return TypeFunctions(rng, size or rng.choice([4, 8, 14, 25])).program().encode("utf-8")
