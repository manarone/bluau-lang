"""Programs that run odd combinations of operators, metamethods, closures and loops on a few shared variables.

Most statements stand in a pcall of their own, so that an error doesn't end the program, and show the variables afterwards.
Unlike in runtime.py nothing here has a type that would be expected: the operands of an operator can be anything.
"""

import inferred
import runtime

NAMES = inferred.NAMES
KEYS = ['"x"', '"y"', '"n"', "1", "2", "0", "3", "-1", "1.5", "true", "nil"]
VALUES = ("(-1/823543) -0.0000046705182874143545 nil true false 0 1 2 3 -1 0.5 255 256 32768 65536 2147483647 2147483648 4294967296 9007199254740992 1e300 1e-300 (0/0) math.huge -math.huge -0 "
          "\"x\" \"y\" \"n\" \"\" \"10\" \"0x1F\" \" 5 \" \"1e2\" \"abc\" \"__index\" {} {1,2,3} {x=1,y=2} {1,nil,3} {n={}} buffer.create(8) vector.create(1,2,3) vector.create(0,-1,0.5) "
          "print tick newproxy(true) coroutine.create(tick) math.floor string.rep").split(" ")
# a value with spaces in it was cut by the split
VALUES = [v for v in VALUES if v.count('"') % 2 == 0]
NUMBERS = [v for v in VALUES if v[0] in "0123456789-(m" and v != "math.floor"]
BINARY = "+ - * / // % ^ .. == ~= < <= > >= and or".split()
COMPOUND = "+ - * / // % ^ ..".split()
EVENTS = "__index __newindex __call __add __sub __mul __div __idiv __mod __pow __unm __concat __eq __lt __le __len __tostring __iter __metatable __mode __name __namecall __type".split()
METHODS = "x y n upper rep sub len byte".split()


class Chaos:
    def __init__(self, rng, size):
        self.r, self.size = rng, size
        self.scope = list(NAMES)
        self.varargs = [True]
        self.loops = [0]
        self.depth = 0

    def chance(self, p):
        return self.r.random() < p

    def name(self):
        return self.r.choice(self.scope[-9:])

    def bind(self):
        name = self.r.choice(NAMES + ["g", "h"])
        self.scope.append(name)
        return name

    def key(self):
        return self.r.choice(KEYS) if self.chance(0.7) else self.name()

    def place(self, d=0):
        c = self.r.random()
        if c < 0.5 or d > 1:
            return self.name()
        if c < 0.75:
            return "%s.%s" % (self.place(d + 1), self.r.choice(["x", "y", "n"]))
        return "%s[%s]" % (self.place(d + 1), self.key())

    def atom(self):
        return self.name() if self.chance(0.55) else self.r.choice(VALUES)

    def expr(self, d=0):
        r = self.r
        if d > 3 or self.chance([0.15, 0.4, 0.6, 0.75][d]):
            return self.atom()

        def e():
            return self.expr(d + 1)

        c = r.random()
        if c < 0.10:
            return self.place()
        if c < 0.40:
            op = r.choice(BINARY)
            if op in "+-*///%^<=>=" and self.chance(0.6):  # with operands that it can have
                return "(%s %s %s)" % (self.number(d), op, self.number(d))
            return "(%s %s %s)" % (e(), op, e())
        if c < 0.50:
            return "(%s %s)" % (r.choice(["not", "-", "#"]), e())
        if c < 0.62:
            return self.call(d)
        if c < 0.70:
            return "{%s}" % ", ".join(r.choice(["%s", "x = %s", "[%s] = %%s" % self.key().replace("nil", "4"), "y = %s"]) % e() for _ in range(r.randrange(4))) if self.chance(0.9) else "{...}" if self.varargs[-1] else "{}"
        if c < 0.80 and self.depth < 3:
            return self.function(self.chance(0.6))
        if c < 0.85:
            return "(if %s then %s else %s)" % (e(), e(), e())
        if c < 0.88:
            return "`%s{%s}{%s}`" % (r.choice(["", "a", "%"]), e(), e())
        if c < 0.94:
            return "setmetatable(%s, %s)" % (r.choice(["{}", "{x = 1}", "{1, 2}", self.name()]), self.meta() if self.chance(0.8) else self.atom())
        return r.choice(["(select(2, %s))", "math.max(%s, 1)", "math.floor(%s)", "tostring(%s)", "type(%s)", "typeof(%s)", "tonumber(%s)", "rawlen(%s)", "rawget(%s, 1)", "next(%s)", "getmetatable(%s)", "bit32.band(%s, 7)",
                         "math.abs(%s)", "string.byte(%s)", "table.unpack(%s)", "vector.magnitude(%s)", "table.clone(%s)", "bit32.lshift(1, %s)", "table.freeze(%s)", "assert(%s)", "table.concat(%s, \",\")", "string.format(\"%%d\", %s)",
                         "buffer.readu8(%s, 0)", "coroutine.wrap(%s)()", "rawequal(%s, a)", "string.sub(%s, 2)", "table.find(%s, 2)", "math.sign(%s)", "string.char(%s)", "bit32.extract(%s, 0, 4)", "table.pack(%s)"]) % e()

    def number(self, d):
        return self.r.choice(NUMBERS) if self.chance(0.4) else self.name() if self.chance(0.7) else self.expr(d + 1)

    def call(self, d):
        r = self.r
        args = [self.expr(d + 1) for _ in range(r.randrange(4))]
        if self.varargs[-1] and self.chance(0.1):
            args.append("...")
        if self.chance(0.25):
            return "%s:%s(%s)" % (self.place(), r.choice(METHODS), ", ".join(args))
        return "%s(%s)" % (self.place(), ", ".join(args))

    def meta(self):
        r = self.r
        items = []
        for event in r.sample(EVENTS, r.choice([1, 1, 2, 3, 5])):
            if event == "__mode":
                value = r.choice(['"k"', '"v"', '"kv"'])
            elif event in ("__name", "__type", "__metatable"):
                value = r.choice(['"Thing"', "false", "1"])
            else:
                value = self.function(True) if self.depth < 3 and self.chance(0.75) else self.atom()
            items.append("%s = %s" % (event, value))
        return "{%s}" % ", ".join(items)

    def function(self, short, head="function"):
        r = self.r
        n = len(self.scope)
        self.depth += 1
        params = [self.bind() for _ in range(r.choice([0, 1, 1, 2, 2, 3]))]
        var = self.chance(0.2)
        self.varargs.append(var)
        self.loops.append(0)
        body = "tick() " + ("" if short else self.block(r.choice([0, 1, 1, 2])))
        if self.chance(0.85):
            body += "return %s " % ", ".join(self.expr(1) for _ in range(r.choice([0, 1, 1, 1, 2, 3])))
        self.loops.pop()
        self.varargs.pop()
        self.depth -= 1
        del self.scope[n:]
        return "%s(%s) %send" % (head, ", ".join(params + ["..."] * var), body)

    def block(self, n):
        saved = len(self.scope)
        s = "".join(self.stat() + " " for _ in range(n))
        del self.scope[saved:]
        return s

    def stat(self):
        r = self.r
        self.size -= 1
        c = r.random()
        if self.depth > 3 or self.size < -30:
            c /= 2
        elif self.chance(0.25 * self.depth):  # little is reached behind an error, so keep it short
            c *= 0.58
        if c < 0.14:
            values = [self.expr() for _ in range(r.choice([1, 1, 1, 2, 3]))]
            names = [self.bind() for _ in range(r.choice([1, 1, 1, 2, 3]))]
            return "local %s = %s;" % (", ".join(names), ", ".join(values))
        if c < 0.28:
            return "%s = %s;" % (self.place(), self.expr())
        if c < 0.33:
            n = r.choice([2, 2, 3])
            return "%s = %s;" % (", ".join(self.place() for _ in range(n)), ", ".join(self.expr(1) for _ in range(r.choice([1, n, n, n + 1]))))
        if c < 0.42:
            return "%s %s= %s;" % (self.place(), r.choice(COMPOUND), self.expr(1))
        if c < 0.50:
            return "%s;" % self.call(0)
        if c < 0.58:
            return "out(%d, %s);" % (r.randrange(100), ", ".join(self.expr(1) for _ in range(r.randrange(1, 4))))
        if c < 0.70:
            s = "if %s then %s" % (self.expr(1), self.block(r.randrange(1, 3)))
            if self.loops[-1] and self.chance(0.4):
                s += r.choice(["break ", "continue "])
            elif self.chance(0.1):
                s += "return %s " % self.expr(1)
            if self.chance(0.4):
                s += "else %s" % self.block(1)
            return s + "end;"
        if c < 0.88:
            self.loops[-1] += 1
            n = len(self.scope)
            kind = r.random()
            if kind < 0.35:
                v = self.expr(2), self.expr(2), self.expr(2)
                s = "for %s = %s, %s%s do tick() %send;" % (self.bind(), v[0], v[1], ", " + v[2] if self.chance(0.5) else "", self.block(r.randrange(1, 3)))
            elif kind < 0.75:
                source = r.choice(["%s", "pairs(%s)", "ipairs(%s)", "next, %s", "%s, 1, 2"]) % self.expr(1)
                s = "for %s in %s do tick() %send;" % (", ".join(self.bind() for _ in range(r.choice([1, 2, 2, 3]))), source, self.block(r.randrange(1, 3)))
            elif kind < 0.9:
                s = "while %s do tick() %send;" % (self.expr(1), self.block(r.randrange(1, 3)))
            else:
                s = "repeat tick() %suntil %s;" % (self.block(r.randrange(1, 3)), self.expr(1))
            del self.scope[n:]
            self.loops[-1] -= 1
            return s
        if c < 0.94:
            return self.function(False, "local function " + self.bind()) + ";"
        return "do %send;" % self.block(r.randrange(1, 3))

    def program(self):
        r = self.r
        s = runtime.PRELUDE.replace("@SEED@", str(r.randrange(1 << 30))).replace("@FUEL@", str(r.choice([300, 1000, 3000])))
        s += "local %s = %s\n" % (", ".join(NAMES), ", ".join(self.expr(1).replace("...", "nil") for _ in NAMES))
        i = 0
        while self.size > 0:
            i += 1
            n = len(self.scope)
            kind = r.random()
            if kind < 0.8:
                self.depth += 1
                self.loops.append(0)
                self.varargs.append(True)
                body = self.block(r.choice([1, 1, 2, 3])) + ("return %s " % self.expr(1) if self.chance(0.5) else "")
                s += "out(%d, %s(function(...) %send, %s))\n" % (i, r.choice(["pcall", "pcall", "pcall", "ypcall" if self.chance(0.02) else "pcall", "coroutine.resume(coroutine.create"]), body, "a, b")
                if "coroutine.resume(coroutine.create" in s.rsplit("out(%d, " % i, 1)[1][:40]:
                    s = s[:s.rindex("end, a, b))\n")] + "end), a, b))\n"
                self.varargs.pop()
                self.loops.pop()
                self.depth -= 1
            else:
                name = r.choice(NAMES)
                s += "%s = %s\n" % (name, r.choice(VALUES + ["setmetatable({}, %s)" % self.meta()]))
            del self.scope[n:]
            s += "out(\"%d\", %s)\n" % (i, ", ".join(r.sample(NAMES, 2)))
        s += "out(\"end\", %s)\n" % ", ".join(NAMES)
        return s


def program(rng, size=None):
    return Chaos(rng, size or rng.choice([4, 8, 15, 30])).program().encode("utf-8")
