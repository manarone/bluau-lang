"""Programs for the type checker: most expressions have the type that their place wants, so that inference has something to do.

A type is a tuple: ("number",), ("lit", "a"), ("table", ((name, type), ...), indexer or None), ("fn", args, rets),
("union", types), ("inter", types), ("named", name, args), ("generic", name).
"""

N, S, B, NIL, ANY, UNKNOWN, NEVER = ("number",), ("string",), ("boolean",), ("nil",), ("any",), ("unknown",), ("never",)
FIELDS = "x y z name kind value next left right items count tag data id size children ok err".split()
KINDS = "circle square leaf node ok err a b c".split()


def show(t):
    k = t[0]
    if k == "lit":
        return '"%s"' % t[1] if isinstance(t[1], str) else ("true" if t[1] else "false")
    if k == "table":
        items = ["%s: %s" % (n, show(x)) for n, x in t[1]]
        if t[2]:
            if t[2][0] == N and not items:
                return "{%s}" % show(t[2][1])
            items.append("[%s]: %s" % (show(t[2][0]), show(t[2][1])))
        return "{ %s }" % ", ".join(items)
    if k == "fn":
        rets = [show(x) for x in t[2]]
        return "((%s) -> %s)" % (", ".join(show(x) for x in t[1]), rets[0] if len(rets) == 1 else "(%s)" % ", ".join(rets))
    if k == "union":
        if len(t[1]) == 2 and t[1][1] == NIL:
            return "(%s)?" % show(t[1][0])
        return "(%s)" % " | ".join(show(x) for x in t[1])
    if k == "inter":
        return "(%s)" % " & ".join(show(x) for x in t[1])
    if k == "named":
        return t[1] + ("<%s>" % ", ".join(show(x) for x in t[2]) if t[2] else "")
    if k == "generic":
        return t[1]
    return k


def substitute(t, names):
    k = t[0]
    if k == "generic":
        return names.get(t[1], t)
    if k == "table":
        return ("table", tuple((n, substitute(x, names)) for n, x in t[1]), t[2] and (substitute(t[2][0], names), substitute(t[2][1], names)))
    if k == "fn":
        return ("fn", tuple(substitute(x, names) for x in t[1]), tuple(substitute(x, names) for x in t[2]))
    if k in ("union", "inter"):
        return (k, tuple(substitute(x, names) for x in t[1]))
    if k == "named":
        return (k, t[1], tuple(substitute(x, names) for x in t[2]))
    return t


class Typed:
    def __init__(self, rng, size):
        self.r = rng
        self.size = size
        self.scope = []  # (name, type)
        self.aliases = {}  # name: (generics, type)
        self.generics = []
        self.functions = []  # (name, generics, args, rets)
        self.n = 0
        self.wrong = rng.choice([0, 0.02, 0.08, 0.2])
        self.annotated = rng.choice([0.2, 0.5, 0.9])
        self.depth = 0

    def chance(self, p):
        return self.r.random() < p

    def fresh(self, prefix="v"):
        self.n += 1
        return prefix + str(self.n)

    # -- types --
    def type(self, d=0):
        r = self.r
        c = r.random()
        if self.generics and c < 0.15:
            return ("generic", r.choice(self.generics))
        if c < 0.45 or d > 3:
            return r.choice([N, N, S, S, B, N, S, ANY, NIL, UNKNOWN] if self.chance(0.4) else [N, S, B])
        if c < 0.58 and self.aliases:
            name = r.choice(list(self.aliases))
            return ("named", name, tuple(self.type(d + 1) for _ in self.aliases[name][0]))
        if c < 0.72:
            names = r.sample(FIELDS, r.randrange(1, 4))
            return ("table", tuple((n, self.type(d + 1)) for n in names), (r.choice([S, N]), self.type(d + 1)) if self.chance(0.1) else None)
        if c < 0.80:
            return ("table", (), (r.choice([N, N, S]), self.type(d + 1)))
        if c < 0.88:
            return ("fn", tuple(self.type(d + 1) for _ in range(r.randrange(3))), tuple(self.type(d + 1) for _ in range(r.choice([0, 1, 1, 1, 2]))))
        if c < 0.93:
            return ("union", (self.type(d + 1), NIL))
        if c < 0.97:
            return ("union", tuple(("lit", k) for k in r.sample(KINDS, r.randrange(1, 4)))) if self.chance(0.5) else ("union", tuple(self.type(d + 1) for _ in range(r.randrange(2, 4))))
        if c < 0.98:
            return ("inter", tuple(self.type(d + 1) for _ in range(2)))
        return ("lit", r.choice(KINDS + [True, False]))

    def expand(self, t, limit=8):
        while t[0] == "named" and limit > 0:
            if t[1] not in self.aliases:
                return ANY
            generics, body = self.aliases[t[1]]
            t = substitute(body, dict(zip(generics, t[2])))
            limit -= 1
        return t

    # -- expressions --
    def places(self, want=None):
        """Variables and their fields that have (or may have) a type."""
        out = []
        for name, t in self.scope[-20:]:
            if want is None or t == want:
                out.append((name, t))
            e = self.expand(t)
            if e[0] == "table":
                for f, x in e[1]:
                    if want is None or x == want:
                        out.append(("%s.%s" % (name, f), x))
                if e[2] and e[2][0] == N and (want is None or e[2][1] == want):
                    out.append(("%s[%d]" % (name, self.r.randrange(1, 3)), e[2][1]))
        return out

    def expr(self, t, d=0):
        """An expression of type t, or now and then of another one."""
        r = self.r
        if self.chance(self.wrong):
            t = self.type(2)
        if self.chance(0.45 if d < 4 else 0.8):
            found = self.places(t)
            if found:
                return r.choice(found)[0]
        if d < 4 and self.chance(0.12):
            found = [f for f in self.functions if len(f[3]) > 0 and (f[3][0] == t or f[3][0][0] == "generic")]
            if found:
                return self.call(r.choice(found), d)
        if self.chance(0.04) and d < 4:
            return "(%s :: %s)" % (self.expr(t, d + 1), show(t))
        if self.chance(0.04) and d < 4:
            return "(if %s then %s else %s)" % (self.condition(d), self.expr(t, d + 1), self.expr(t, d + 1))
        if self.chance(0.03) and d < 4:
            return "(%s or %s)" % (self.expr(t, d + 1), self.expr(t, d + 1))
        k = t[0]
        if k == "number":
            c = r.random()
            if c < 0.5 or d > 4:
                return str(r.randrange(100))
            if c < 0.75:
                return "(%s %s %s)" % (self.expr(N, d + 1), r.choice("+ - * / // % ^".split()), self.expr(N, d + 1))
            return r.choice(["#%s" % self.expr(S, d + 1), "math.max(%s, %s)" % (self.expr(N, d + 1), self.expr(N, d + 1)), "math.floor(%s)" % self.expr(N, d + 1), "(tonumber(%s) or 0)" % self.expr(S, d + 1),
                             "-%s" % self.expr(N, d + 1), "select(\"#\", %s)" % self.expr(ANY, d + 1), "bit32.band(%s, 255)" % self.expr(N, d + 1), "string.byte(%s)" % self.expr(S, d + 1)])
        if k == "string":
            c = r.random()
            if c < 0.5 or d > 4:
                return '"%s"' % r.choice(KINDS + ["x y", ""])
            return r.choice(["(%s .. %s)" % (self.expr(S, d + 1), self.expr(r.choice([S, N]), d + 1)), "tostring(%s)" % self.expr(ANY, d + 1), "string.format(\"%%s %%d\", %s, %s)" % (self.expr(S, d + 1), self.expr(N, d + 1)),
                             "(%s):upper()" % self.expr(S, d + 1), "`{%s} {%s}`" % (self.expr(ANY, d + 1), self.expr(N, d + 1)), "type(%s)" % self.expr(ANY, d + 1), "string.rep(%s, 2)" % self.expr(S, d + 1),
                             "(string.gsub(%s, \"a\", \"b\"))" % self.expr(S, d + 1), "table.concat({%s})" % self.expr(S, d + 1)])
        if k == "boolean":
            return r.choice(["true", "false", self.condition(d + 1) if d < 5 else "true"])
        if k == "nil":
            return "nil"
        if k == "lit":
            return show(t)
        if k in ("any", "unknown"):
            return self.expr(self.type(2), d + 1) if d < 5 else "nil"
        if k == "never":
            return "error(\"never\")"
        if k == "table":
            items = ["%s = %s" % (n, self.expr(x, d + 1)) for n, x in t[1] if not self.chance(self.wrong)]
            if t[2] and d < 5:
                for i in range(r.randrange(3)):
                    if t[2][0] == N:
                        items.append(self.expr(t[2][1], d + 1))
                    elif t[2][0] == S:
                        items.append("[\"k%d\"] = %s" % (i, self.expr(t[2][1], d + 1)))
            if self.chance(self.wrong):
                items.append("%s = %s" % (r.choice(FIELDS), self.expr(self.type(2), d + 1)))
            return "{ %s }" % ", ".join(items)
        if k == "fn":
            return self.lambda_(t, d)
        if k == "union":
            return self.expr(r.choice(t[1]), d + 1) if t[1] else "nil"
        if k == "inter":
            parts = [self.expand(x) for x in t[1]]
            if all(p[0] == "table" for p in parts):
                merged = {}
                for p in parts:
                    merged.update(dict(p[1]))
                return self.expr(("table", tuple(merged.items()), None), d + 1)
            return self.expr(t[1][0], d + 1) if self.chance(0.5) else "(nil :: any)"
        if k == "named":
            if d > 5:
                return "(nil :: any)"
            return self.expr(self.expand(t), d + 1)
        found = self.places(t)
        return r.choice(found)[0] if found else "(nil :: any)"

    def call(self, f, d):
        name, generics, args, _ = f
        names = {g: self.type(3) for g in generics}
        shown = [self.expr(substitute(a, names), d + 1) for a in args]
        if self.chance(self.wrong):
            shown = shown[:-1] if self.chance(0.5) else shown + [self.expr(ANY, 3)]
        return "%s(%s)" % (name, ", ".join(shown))

    def lambda_(self, t, d):
        n = len(self.scope)
        args = []
        for a in t[1]:
            v = self.fresh("p")
            self.scope.append((v, a))
            args.append(v + (": " + show(a) if self.chance(self.annotated / 2) else ""))
        ret = ": " + self.rets(t[2]) if self.chance(self.annotated / 3) else ""
        self.depth += 1
        body = self.block(self.r.randrange(2), t[2]) if d < 3 else ""
        body += "return %s\n" % ", ".join(self.expr(x, d + 1) for x in t[2]) if t[2] else ""
        self.depth -= 1
        del self.scope[n:]
        return "function(%s)%s\n%send" % (", ".join(args), ret, body)

    def rets(self, ts):
        return show(ts[0]) if len(ts) == 1 else "(%s)" % ", ".join(show(x) for x in ts)

    def condition(self, d=0):
        """A condition on something in scope, for refinements."""
        r = self.r
        found = self.places()
        if not found or d > 4:
            return r.choice(["true", "os.time() > 0"])
        p, t = r.choice(found)
        c = r.random()
        if c < 0.12:
            return "(%s %s %s)" % (self.condition(d + 1), r.choice(["and", "or"]), self.condition(d + 1))
        if c < 0.18:
            return "not %s" % self.condition(d + 1)
        e = self.expand(t)
        if e[0] == "number" and c < 0.6:
            return "%s %s %s" % (p, r.choice(["<", ">", "==", "~=", "<=", ">="]), self.expr(N, 4))
        if e[0] == "union" and c < 0.75:
            x = self.expand(r.choice(e[1]))
            if x[0] == "lit":
                return "%s %s %s" % (p, r.choice(["==", "~="]), show(x))
            if x[0] == "table" and x[1]:
                field, ft = r.choice(x[1])
                if ft[0] == "lit":
                    return "%s.%s %s %s" % (p, field, r.choice(["==", "~="]), show(ft))
        if c < 0.55:
            return "%s(%s) %s \"%s\"" % (r.choice(["type", "typeof"]), p, r.choice(["==", "==", "~="]), r.choice(["number", "string", "table", "nil", "function", "boolean", "thread", e[0] if e[0] in ("number", "string", "boolean") else "table"]))
        return r.choice(["%s", "%s ~= nil", "%s == nil", "not %s", "%s == true"]) % p

    # -- statements --
    def block(self, n, rets=None):
        saved, functions = len(self.scope), len(self.functions)
        out = "".join(self.stat(rets) for _ in range(n))
        del self.scope[saved:]
        del self.functions[functions:]
        return out

    def early(self, rets):
        if rets is None:
            return self.r.choice(["error(\"stop\")\n", "return\n" if self.depth == 0 else "error(1)\n"])
        return "return %s\n" % ", ".join(self.expr(x, 2) for x in rets)

    def stat(self, rets=None):
        r = self.r
        self.size -= 1
        c = r.random()
        if self.depth > 4 and c > 0.5:
            c /= 2
        if c < 0.28:
            t = self.type(1)
            v = self.fresh()
            s = "local %s%s = %s\n" % (v, ": " + show(t) if self.chance(self.annotated) else "", self.expr(t, 1))
            self.scope.append((v, t))
            return s
        if c < 0.40:
            found = self.places()
            if not found:
                return ""
            p, t = r.choice(found)
            if self.chance(0.1):
                return "%s.%s = %s\n" % (p.split(".")[0].split("[")[0], r.choice(FIELDS), self.expr(self.type(2), 2))
            return "%s = %s\n" % (p, self.expr(t, 1))
        if c < 0.46:
            if self.functions:
                f = r.choice(self.functions)
                if f[3] and self.chance(0.7):
                    v = self.fresh()
                    s = "local %s = %s\n" % (v, self.call(f, 1))
                    if f[3][0][0] != "generic":
                        self.scope.append((v, f[3][0]))
                    return s
                return self.call(f, 1) + "\n"
            return "print(%s)\n" % self.expr(ANY, 2)
        if c < 0.50:
            return "print(%s)\n" % ", ".join(self.expr(ANY, 2) for _ in range(r.randrange(1, 3)))
        if c < 0.62:
            return self.function()
        self.depth += 1
        s = self.compound(c, rets)
        self.depth -= 1
        return s

    def compound(self, c, rets):
        r = self.r
        if c < 0.72:
            cond = self.condition()
            s = "if %s then\n%s" % (cond, self.block(r.randrange(1, 3), rets))
            if self.chance(0.25):
                s += self.early(rets)
            if self.chance(0.4):
                s += "else%s\n%s" % ("" if self.chance(0.6) else "if %s then" % self.condition(), self.block(r.randrange(1, 3), rets))
            return s + "end\n"
        if c < 0.76:
            return "%s(%s)\n" % ("assert", self.condition())
        if c < 0.86:
            arrays = [(p, t) for p, t in self.places() if self.expand(t)[0] == "table"]
            if not arrays:
                return "for i = 1, %s do\n%send\n" % (self.expr(N, 3), self.block(1, rets))
            p, t = r.choice(arrays)
            e = self.expand(t)
            k, v = self.fresh("k"), self.fresh("x")
            n = len(self.scope)
            kt, vt = e[2] if e[2] else (S, e[1][0][1] if e[1] else ANY)
            self.scope += [(k, kt), (v, vt)]
            s = "for %s, %s in %s do\n%send\n" % (k, v, r.choice(["%s", "pairs(%s)", "ipairs(%s)", "next, %s"]) % p, self.block(r.randrange(1, 3), rets))
            del self.scope[n:]
            return s
        if c < 0.90:
            return "while %s do\n%s%send\n" % (self.condition(), self.block(r.randrange(1, 3), rets), "break\n" if self.chance(0.4) else "")
        if c < 0.96:
            v, field, t = self.fresh("t"), r.choice(FIELDS), self.type(2)
            s = "local %s = {}\n%s.%s = %s\n" % (v, v, field, self.expr(t, 2))
            if self.chance(0.5):
                other = r.choice(FIELDS)
                s += "function %s.%s(self, a)\nreturn %s\nend\n" % (v, other, r.choice(["self.%s" % field, "a", "self", "a and self", self.expr(t, 3)]))
                s += "local %s = %s:%s(%s)\n" % (self.fresh(), v, other, self.expr(self.type(2), 3))
            self.scope.append((v, ("table", ((field, t),), None)))
            return s
        return self.library()

    def library(self):
        r = self.r
        t = self.type(2)
        array = self.expr(("table", (), (N, t)), 2)
        v = self.fresh()
        s = r.choice([
            "local %s = table.pack(%s)\n" % (v, self.expr(t, 2)), "local %s = table.remove(%s)\n" % (v, array), "local %s = table.clone(%s)\n" % (v, array), "local %s = table.freeze(%s)\n" % (v, array),
            "local %s = select(2, %s, %s)\n" % (v, self.expr(ANY, 3), self.expr(t, 2)), "local ok, %s = pcall(%s, %s)\n" % (v, self.lambda_(("fn", (t,), (t,)), 2), self.expr(t, 2)),
            "local %s = coroutine.wrap(%s)\n" % (v, self.lambda_(("fn", (), (t,)), 2)), "local %s = table.unpack(%s)\n" % (v, array), "local %s = next(%s)\n" % (v, array), "local %s = rawget(%s, 1)\n" % (v, array),
            "local %s = string.split(%s, \",\")\n" % (v, self.expr(S, 2)), "local %s = {string.find(%s, \"(a)(b)\")}\n" % (v, self.expr(S, 2)), "local %s = string.gmatch(%s, \"(a)()\")\n" % (v, self.expr(S, 2)),
            "local a%s, b%s = string.match(%s, \"(%%d+)()\")\nlocal %s = b%s\n" % (v, v, self.expr(S, 2), v, v), "local %s = getmetatable(%s)\n" % (v, array), "table.insert(%s, %s)\nlocal %s = 1\n" % (array, self.expr(t, 2), v),
            "local %s = table.find(%s, %s)\n" % (v, array, self.expr(t, 2)), "local %s = table.sort(%s, function(a, b) return a < b end)\n" % (v, array), "local %s = string.format(\"%%d %%s %%q\", %s)\n" % (v, self.expr(ANY, 2)),
            "local %s = setmetatable({}, { __index = %s, __call = function(self, x) return x end })\n" % (v, array), "local %s = debug.info(1, \"sl\")\n" % v, "local %s = vector.create(1, 2, 3) * %s\n" % (v, self.expr(N, 2)),
        ])
        self.scope.append((v, ANY))
        return s

    def function(self):
        r = self.r
        name = self.fresh("f")
        generics = r.sample(["T", "U", "K"], r.choice([0, 0, 0, 1, 1, 2]))
        old, self.generics = self.generics, self.generics + generics
        args = tuple(self.type(1) for _ in range(r.randrange(4)))
        rets = tuple(self.type(1) for _ in range(r.choice([0, 1, 1, 1, 2])))
        recursive = self.chance(0.3)
        if recursive:
            self.functions.append((name, generics, args, rets))
        n = len(self.scope)
        shown = []
        for a in args:
            v = self.fresh("a")
            self.scope.append((v, a))
            shown.append(v + (": " + show(a) if self.chance(self.annotated) or generics else ""))
        self.depth += 1
        body = self.block(r.randrange(4), rets)
        self.depth -= 1
        end = "return %s\n" % ", ".join(self.expr(x, 1) for x in rets) if rets and not self.chance(self.wrong) else ""
        del self.scope[n:]
        head = "local function %s%s(%s)%s\n" % (name, "<%s>" % ", ".join(generics) if generics else "", ", ".join(shown), ": " + (self.rets(rets)) if self.chance(self.annotated) else "")
        self.generics = old
        if not recursive:
            self.functions.append((name, generics, args, rets))
        return head + body + end + "end\n"

    def alias(self):
        r = self.r
        name = self.fresh("A")
        c = r.random()
        generics = r.sample(["T", "U"], r.choice([0, 0, 0, 1, 2]))
        self.generics = list(generics)
        me = ("named", name, tuple(("generic", g) for g in generics))
        if c < 0.25:  # a recursive one
            body = ("table", (("value", ("generic", generics[0]) if generics else self.type(2)), (r.choice(["next", "left"]), ("union", (me, NIL))), (r.choice(["children", "items"]), ("table", (), (N, me)))), None)
        elif c < 0.5:  # a tagged union
            body = ("union", tuple(("table", (("kind", ("lit", k)),) + tuple((n, self.type(2)) for n in r.sample(FIELDS[:5], r.randrange(3)) if n != "kind"), None) for k in r.sample(KINDS, r.randrange(2, 4))))
        else:
            body = self.type(0)
        self.generics = []
        self.aliases[name] = (generics, body)
        return "%stype %s%s = %s\n" % (r.choice(["", "", "export "]), name, "<%s>" % ", ".join(generics) if generics else "", show(body))

    def type_functions(self):
        """User-defined and builtin type functions on the types there are."""
        r = self.r
        name = self.fresh("F")
        n = r.choice([1, 2, 5, 20, 60])
        body = r.choice([
            "return t", "return types.optional(t)", "return types.unionof(t, types.string, types.singleton(\"%s\"))" % r.choice(KINDS), "return types.negationof(types.string)", "return types.newtable({[types.singleton(\"x\")] = t})",
            "local r = types.newtable()\nfor i = 1, %d do r:setproperty(types.singleton(\"k\" .. i), t) end\nreturn r" % n, "local r = t\nfor i = 1, %d do r = types.newtable({[types.singleton(\"a\")] = r}) end\nreturn r" % n,
            "if t:is(\"table\") then\nlocal r = types.newtable()\nfor k, v in t:properties() do r:setproperty(k, types.optional(v.read or types.any)) end\nreturn r\nend\nreturn t",
            "if t:is(\"union\") then return t:components()[1] end\nreturn t", "error(\"no \" .. t.tag)", "print(t.tag)\nreturn types.unknown", "while true do end\nreturn t", "local function f(x, n) if n == 0 then return x end return f(types.optional(x), n - 1) end\nreturn f(t, %d)" % n,
            "local s = t\nfor i = 1, %d do s = types.unionof(s, types.singleton(\"s\" .. i)) end\nreturn s" % n, "return types.newfunction({ head = {t} }, { head = {t, types.number} })", "return types.intersectionof(t, types.newtable({[types.singleton(\"y\")] = types.number}))",
            "return nil", "return 1", "t.tag = \"x\"\nreturn t", "return t.nope", "return types.singleton(#t.tag)", "local a = types.generic(\"T\")\nreturn types.newfunction({ head = {a} }, { head = {a} }, {a})", "return types.copy(t)",
            "if t:is(\"function\") then return t:returns().head[1] end\nreturn t", "return %s" % "types.optional(" * n + "t" + ")" * n, "function g() return g() end\nreturn g()", "return types.newtable(nil, { index = types.string, readresult = t, writeresult = t }, nil)",
        ])
        s = "type function %s(t)\n%s\nend\n" % (name, body)
        for _ in range(r.randrange(1, 4)):
            t = show(self.type(1))
            use = r.choice(["%s<%s>" % (name, t), "%s<%s>" % (name, t), "%s<%s<%s>>" % (name, name, t), "keyof<%s>" % t, "rawkeyof<%s>" % t, "index<%s, \"%s\">" % (t, r.choice(FIELDS)), "index<%s, keyof<%s>>" % (t, t),
                            "add<%s, number>" % t, "concat<%s, string>" % t, "len<%s>" % t, "unm<%s>" % t, "eq<%s, %s>" % (t, t), "lt<%s, %s>" % (t, t), "rawget<%s, \"%s\">" % (t, r.choice(FIELDS)),
                            "setmetatable<%s, { __index: %s }>" % (t if t.startswith("{") else "{}", t), "getmetatable<%s>" % t, "%s<keyof<%s>>" % (name, t)])
            v = self.fresh()
            s += r.choice(["local %s: %s = %s\n" % (v, use, self.expr(self.type(2), 2)), "type %s = %s\nlocal %s: %s = nil :: any\nlocal %sx: number = %s\n" % (v.upper(), use, v, v.upper(), v, v),
                           "local function %s(a: %s): %s return a end\nprint(%s(%s))\n" % (v, use, t, v, self.expr(self.type(2), 2))])
        return s

    def object(self):
        """A class made of a metatable, annotated or not."""
        r = self.r
        c, o = self.fresh("Class"), self.fresh("o")
        fields = [(n, self.type(2)) for n in r.sample(FIELDS, r.randrange(1, 4))]
        s = "local %s = {}\n%s.__index = %s\n" % (c, c, c)
        named = self.chance(0.5)
        if named:
            s += "type %sT = typeof(setmetatable({} :: { %s }, %s))\n" % (c, ", ".join("%s: %s" % (n, show(t)) for n, t in fields), c)
        s += "function %s.new(%s)%s\nlocal self = setmetatable({}, %s)\n%sreturn self\nend\n" % (c, ", ".join("%s: %s" % (n, show(t)) for n, t in fields), ": %sT" % c if named and self.chance(0.5) else "", c,
                                                                                                 "".join("self.%s = %s\n" % (n, n) for n, _ in fields))
        method, (field, ft) = r.choice(["get", "set", "map"]), r.choice(fields)
        s += "function %s%s(%sa%s)\n%sreturn self.%s\nend\n" % (c, ":" + method if self.chance(0.7) else "." + method, "", ": " + show(ft) if self.chance(0.5) else "", "self.%s = a\n" % field if self.chance(0.5) else "", field)
        if self.chance(0.5):
            event = r.choice("__add __eq __lt __call __len __concat __unm __tostring __iter __newindex".split())
            s += "function %s.%s(a%s, b)\nreturn %s\nend\n" % (c, event, ": %sT" % c if named else "", r.choice(["a", "b", "1", "a.%s" % field, "true"]))
            s += "local %sr = %s\n" % (o, "nil")
        s += "local %s = %s.new(%s)\n" % (o, c, ", ".join(self.expr(t, 3) for _, t in fields))
        s += r.choice(["local %sm = %s:%s(%s)\n" % (o, o, method, self.expr(ft, 3)), "local %sm = %s + %s\n" % (o, o, o), "local %sm = %s.%s\n" % (o, o, r.choice(FIELDS)), "for a, b in %s do print(a, b) end\n" % o, "print(%s == %s, #%s, -%s)\n" % (o, o, o, o)])
        self.scope.append((o, ("table", tuple(fields), None)))
        return s

    def program(self):
        r = self.r
        out = r.choice(["", "--!strict\n", "--!strict\n", "--!nonstrict\n"])
        for _ in range(r.randrange(4)):
            out += self.alias()
        while self.size > 0:
            c = r.random()
            if c < 0.12:
                out += self.type_functions()
                self.size -= 2
            elif c < 0.24:
                out += self.object()
                self.size -= 3
            elif c < 0.30:
                out += self.alias()
                self.size -= 1
            else:
                out += self.stat()
        if self.chance(0.4):
            out += "return %s\n" % self.expr(self.type(1), 1)
        return out


def program(rng, size=None):
    return Typed(rng, size or rng.choice([3, 6, 10, 15, 30])).program().encode("utf-8")
