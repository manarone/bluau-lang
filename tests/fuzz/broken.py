"""Short programs of lists in lists, broken somewhere in the middle.

Every list of the syntax stands in others: arguments, table constructors, interpolated strings, parameters, bindings, types,
type packs, unions, table types and attributes. No name occurs twice, so a part that ends up in the wrong list shows. The
parser has to recover from one to three missing, wrong or doubled tokens as upstream does.
"""

from mutate import tokens

WRONG = [b",", b")", b"(", b"}", b"{", b"]", b"[", b"end", b"=", b"`", b"{{", b"}}", b":", b"::", b"->", b"...", b"<", b">", b"|", b"&", b"?", b";", b"\\", b"@", b"@[", b"$", b"'", b"\"", b"\n", b"local", b"function", b"if",
         b"then", b"do", b"return", b"in", b"until", b"nil", b"1", b"0x", b"x", b"`a{", b"}`", b"`\\u{110000}`", b"'\\q'", b"--[[", b"[[", b"!", b"<<", b">>", b"type", b"export", b"\xc3\xa9", b"\xff", b"else", b"not", b"-", b".", b"..", b"+="]


class Lists:
    def __init__(self, rng):
        self.r = rng
        self.n = 0

    def name(self):
        self.n += 1
        return "%s%d" % (self.r.choice("abcxyz"), self.n)

    def many(self, what, d, low=0, sep=", "):
        return sep.join(what(d + 1) for _ in range(self.r.randrange(low, 4)))

    def expr(self, d=0):
        r = self.r
        if d > 4 or r.random() < 0.2:
            return r.choice([self.name(), self.name(), "1", "'s'", "nil", "..."])
        return r.choice([
            lambda: "%s(%s)" % (self.name(), self.many(self.expr, d)), lambda: "%s:%s(%s)" % (self.name(), self.name(), self.many(self.expr, d)), lambda: "%s(%s)(%s)" % (self.name(), self.many(self.expr, d), self.many(self.expr, d)),
            lambda: "{%s}" % self.many(self.item, d), lambda: "{%s}" % self.many(self.item, d, 1, r.choice([", ", "; "])), lambda: "%s{%s}" % (self.name(), self.many(self.item, d)),
            lambda: self.string(d), lambda: self.string(d), lambda: "%s%s" % (self.name(), self.string(d)), lambda: "%s[%s]" % (self.name(), self.expr(d + 1)), lambda: "(%s)" % self.expr(d + 1),
            lambda: "function%s return %s end" % (self.signature(d), self.many(self.expr, d)), lambda: "(%s :: %s)" % (self.expr(d + 1), self.type(d + 1)), lambda: "if %s then %s else %s" % (self.expr(d + 1), self.expr(d + 1), self.expr(d + 1)),
            lambda: "%s<<%s>>(%s)" % (self.name(), self.many(self.type, d, 1), self.many(self.expr, d)), lambda: "%s %s %s" % (self.expr(d + 1), r.choice(["+", "..", "and", "==", "^", "or"]), self.expr(d + 1)), lambda: "not %s" % self.expr(d + 1),
        ])()

    def item(self, d):
        r = self.r
        return r.choice([lambda: self.expr(d), lambda: "%s = %s" % (self.name(), self.expr(d)), lambda: "[%s] = %s" % (self.expr(d), self.expr(d))])()

    def string(self, d):
        r = self.r
        return "`" + "".join(r.choice(["", "s", "\\{", "\\n"]) + "{%s}" % self.expr(d + 1) for _ in range(r.randrange(4))) + r.choice(["", "t"]) + "`"

    def signature(self, d):
        r = self.r
        params = [self.name() + (": " + self.type(d + 1) if r.random() < 0.5 else "") for _ in range(r.randrange(4))]
        if r.random() < 0.3:
            params.append("..." + (": " + self.type(d + 1) if r.random() < 0.5 else ""))
        generics = "<%s>" % self.generics() if r.random() < 0.3 else ""
        return "%s(%s)%s" % (generics, ", ".join(params), ": " + self.returns(d) if r.random() < 0.4 else "")

    def generics(self, defaults=False):
        r = self.r
        types = [self.name() + (" = " + self.type(3) if defaults and r.random() < 0.3 else "") for _ in range(r.randrange(1, 3))]
        return ", ".join(types + [self.name() + "..." for _ in range(r.randrange(2))])

    def returns(self, d):
        r = self.r
        return r.choice([lambda: self.type(d + 1), lambda: "(%s)" % self.many(self.type, d), lambda: "(%s, ...%s)" % (self.type(d + 1), self.type(d + 1)), lambda: "...%s" % self.type(d + 1), lambda: "%s..." % self.name()])()

    def type(self, d=0):
        r = self.r
        if d > 4 or r.random() < 0.25:
            return r.choice([self.name(), self.name(), "nil", "'s'", "true"])
        return r.choice([
            lambda: "%s<%s>" % (self.name(), self.many(self.type, d, 1)), lambda: "%s<%s, (%s), %s...>" % (self.name(), self.type(d + 1), self.many(self.type, d), self.name()), lambda: "%s.%s" % (self.name(), self.name()),
            lambda: "{%s}" % self.many(self.prop, d), lambda: "{%s}" % self.type(d + 1), lambda: "{ [%s]: %s, %s }" % (self.type(d + 1), self.type(d + 1), self.prop(d + 1)),
            lambda: "(%s) -> %s" % (self.many(self.argument, d), self.returns(d)), lambda: "<%s>(%s) -> %s" % (self.generics(), self.many(self.argument, d), self.returns(d)),
            lambda: self.many(self.type, d, 2, " | "), lambda: self.many(self.type, d, 2, " & "), lambda: "%s?" % self.type(d + 1), lambda: "(%s)" % self.type(d + 1), lambda: "typeof(%s)" % self.expr(d + 1), lambda: "| %s | %s" % (self.type(d + 1), self.type(d + 1)),
        ])()

    def argument(self, d):
        return self.type(d) if self.r.random() < 0.6 else "%s: %s" % (self.name(), self.type(d))

    def prop(self, d):
        r = self.r
        return "%s%s: %s" % (r.choice(["", "", "read ", "write "]), r.choice([self.name(), self.name(), '["%s"]' % self.name()]), self.type(d))

    def attributes(self):
        r = self.r
        one = lambda: r.choice(["native", "checked", "deprecated", "deprecated{%s}" % self.many(self.item, 3), "deprecated(%s)" % self.many(self.expr, 3), "%s '%s'" % (self.name(), self.name()), self.name()])
        return r.choice([lambda: "@native ", lambda: "@[%s] " % ", ".join(one() for _ in range(r.randrange(4))), lambda: "@%s @[%s]\n" % (self.name(), one())])()

    def stat(self, d=0):
        r = self.r
        body = lambda: self.stat(d + 1) if d < 3 else ""
        bindings = lambda: ", ".join(self.name() + (": " + self.type(2) if r.random() < 0.4 else "") for _ in range(r.randrange(1, 4)))
        return r.choice([
            lambda: "local %s = %s\n" % (bindings(), self.many(self.expr, 0, 1)), lambda: "local %s = %s\n" % (bindings(), self.many(self.expr, 0, 1)), lambda: "%s, %s.%s = %s\n" % (self.name(), self.name(), self.name(), self.many(self.expr, 0, 1)),
            lambda: "%s(%s)\n" % (self.name(), self.many(self.expr, 0, 1)), lambda: "%s(%s)\n" % (self.name(), self.many(self.expr, 0, 1)), lambda: "return %s\n" % self.many(self.expr, 0) if d else "do return %s end\n" % self.many(self.expr, 0),
            lambda: "%s%s%s\n%send\n" % (self.attributes() if r.random() < 0.5 else "", r.choice(["local function ", "function "]) + self.name(), self.signature(0), body()), lambda: "%stype %s%s = %s\n" % (r.choice(["", "export "]), self.name(), "<%s>" % self.generics(True) if r.random() < 0.4 else "", self.type()),
            lambda: "for %s in %s do\n%send\n" % (bindings(), self.many(self.expr, 0, 1), body()), lambda: "for %s = %s, %s do\n%send\n" % (self.name(), self.expr(2), self.expr(2), body()), lambda: "if %s then\n%selse\n%send\n" % (self.expr(1), body(), body()),
            lambda: "while %s do\n%send\n" % (self.expr(1), body()), lambda: "repeat\n%suntil %s\n" % (body(), self.expr(1)), lambda: "type function %s%s\n%send\n" % (self.name(), self.signature(3), body()), lambda: "%s += %s\n" % (self.name(), self.expr()),
        ])()


def program(rng, size=None):
    lists = Lists(rng)
    ts = tokens("".join(lists.stat() for _ in range(rng.choice([1, 1, 2, 3]))).encode("utf-8"))
    for _ in range(rng.choice([1, 1, 1, 2, 3])):
        i = rng.randrange(len(ts))
        c = rng.random()
        if c < 0.35:
            del ts[i:i + rng.choice([1, 1, 2])]
        elif c < 0.65:
            ts[i] = b" " + rng.choice(WRONG) + b" "
        elif c < 0.85:
            ts.insert(i, b" " + rng.choice(WRONG) + b" ")
        elif c < 0.92:
            ts.insert(i, ts[i])
        else:
            ts = ts[:i + 1]
        ts = ts or [b"("]
    return b"".join(ts)
