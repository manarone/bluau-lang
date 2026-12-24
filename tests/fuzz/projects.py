"""Small folders of modules with configuration files, for `require` and the configuration readers.

A folder is one text: a line `-- FILE path` starts each file, and `main.luau` is the one to run or to check.
"""

import typed
from grammar import NAMES

LINTS = "* UnknownGlobal DeprecatedGlobal GlobalUsedAsLocal LocalShadow SameLineStatement MultiLineStatement LocalUnused FunctionUnused ImportUnused BuiltinGlobalWrite UnreachableCode UnknownType " \
        "ForRange UnbalancedAssignment ImplicitReturn DuplicateLocal FormatString TableLiteral UninitializedLocal DuplicateFunction DeprecatedApi TableOperations DuplicateCondition Nope".split()
FOLDERS = ["", "", "", "lib/", "lib/", "a/", "a/b/"]


class Project:
    def __init__(self, rng):
        self.r = rng
        self.modules = ["main"]
        for i in range(rng.randrange(1, 5)):
            name = rng.choice(FOLDERS) + rng.choice(["m%d" % i, "m%d" % i, "init"])
            if name not in self.modules:
                self.modules.append(name)
        self.aliases = ["lib", "a", "Self", "x", "self", "std"]

    def chance(self, p):
        return self.r.random() < p

    def path(self, source):
        """What a module may write to get at another one, right or wrong."""
        r = self.r
        target = r.choice(self.modules)
        c = r.random()
        if c < 0.5:
            depth = source.count("/")
            if source.endswith("init"):
                depth = max(0, depth - 1)
            text = "./" + "../" * depth + target if depth == 0 else "../" * depth + target
            if source.endswith("init") and self.chance(0.4):
                text = "@self/" + target.split("/")[-1]
            return text[:-5] if text.endswith("/init") and self.chance(0.6) else text
        if c < 0.75:
            return "@%s/%s" % (r.choice(self.aliases), target.split("/")[-1])
        return r.choice(["./" + target, "../" + target, target, "./nope", "@nope/x", "@", "./", "", "./" + target + ".luau", "/" + target, ".//" + target, "./a/../" + target, "@self", "@self/", "./m0/", "..", "@lib", "@LIB/m0", "\\\\" + target])

    def requires(self, source):
        r = self.r
        out = ""
        for i in range(r.choice([0, 1, 1, 2, 3])):
            path = self.path(source)
            call = r.choice(["require(\"%s\")", "require(\"%s\")", "require \"%s\"", "(require(\"%s\"))", "require(\"%s\") :: any"]) % path
            out += r.choice(["local r%d = %s\n" % (i, call), "local r%d = %s\n" % (i, call), "local ok%d, r%d = pcall(require, \"%s\")\nprint(ok%d, type(r%d), ok%d or r%d)\n" % (i, i, path, i, i, i, i),
                             "local r%d = require(\"\" .. \"%s\")\n" % (i, path)])
            out += r.choice(["print(type(r%d))\n" % i, "print(r%d.value)\n" % i, "r%d.count = 1\n" % i, "local x%d: r%d.T = r%d.value\nprint(x%d)\n" % (i, i, i, i), "print(pcall(r%d))\n" % i, "print(r%d.f(1))\n" % i, "for k in r%d do print(k) end\n" % i, ""])
        return out

    def module(self, name):
        r = self.r
        if self.chance(0.1):
            return typed.program(r, 5).decode()
        body = r.choice(["", "", "--!strict\n", "--!nocheck\n"]) + self.requires(name)
        body += "print(\"%s\")\n" % name
        if self.chance(0.4):
            body += r.choice(["export type T = number\n", "export type T = { value: string }\n", "type T = number\n", "export type T<A> = { A }\n", "export type T = typeof(r0)\n"])
        if self.chance(0.12):
            body += r.choice(["coroutine.yield()\n", "error(\"in %s\")\n" % name, "error()\n", "local x = nil + 1\n", "local x: string = 1\nprint(x)\n", "print(debug.traceback())\n", "print(...)\n", "local = \n"])
        if self.chance(0.1):
            return body + r.choice(["export local value = 1\nexport function f(x) return x end\n", "export const value = \"a\"\n"])
        return body + r.choice(["return { value = 1, f = function(x) return x end }\n", "return { value = \"a\" }\n", "return function() return \"%s\" end\n" % name, "return 1\n", "return nil\n", "return\n", "", "return 1, 2\n", "return setmetatable({}, { __index = r0 })\n",
                                "return r0\n", "return false\n", "return { value = 1 }\n", "return { value = 1 }\n"])

    def value(self, depth=0):
        r = self.r
        return r.choice(["true", "false", "\"nonstrict\"", "\"strict\"", "\"nocheck\"", "\"x\"", "null", "1", "[]", "{}", "{\"a\": 1}", "\"\\u00e9\"", "'x'", "nil", "-1.5e3", "[1, 2]", "\"a\nb\"", "//"])

    def luaurc(self):
        r = self.r
        entries = []
        for key in r.sample(["languageMode", "lint", "lintErrors", "typeErrors", "globals", "aliases", "nope", "LanguageMode"], r.randrange(1, 6)):
            if self.chance(0.06):
                entries.append('"%s": %s' % (key, self.value()))
            elif key == "languageMode":
                entries.append('"languageMode": "%s"' % r.choice(["strict", "nonstrict", "nocheck", "Strict", ""]))
            elif key == "lint":
                entries.append('"lint": {%s}' % ", ".join('"%s": %s' % (r.choice(LINTS), r.choice(["true", "false", "true", "false", "1", "\"fatal\""])) for _ in range(r.randrange(4))))
            elif key in ("lintErrors", "typeErrors"):
                entries.append('"%s": %s' % (key, r.choice(["true", "false"])))
            elif key == "globals":
                entries.append('"globals": [%s]' % ", ".join('"%s"' % r.choice(NAMES) for _ in range(r.randrange(4))))
            elif key == "aliases":
                entries.append('"aliases": {%s}' % ", ".join('"%s": "%s"' % (r.choice(self.aliases + ["", "a b", "@x", "..", "a/b", "\\u0061"]), r.choice(["./lib", "lib", "./a", "a/b", "../lib", ".", "./", "", "/tmp/nope", "@a", "@lib/x", "@self", "./nope"])) for _ in range(r.randrange(5))))
            else:
                entries.append('"%s": %s' % (key, self.value()))
        if self.chance(0.2):
            entries.insert(r.randrange(len(entries) + 1), "// a comment\n")
        text = "{\n  %s%s\n}\n" % (r.choice([",\n  ", ", "]).join(entries), r.choice(["", "", ","]))
        if self.chance(0.12):
            at = r.randrange(len(text))
            text = text[:at] + r.choice(["", "}", "\"", ",", ":", "\\", "/*", "\0", "[", " x "]) + text[at + 1:]
        return text

    def config_luau(self):
        r = self.r
        fields = []
        for key in r.sample(["languagemode", "lint", "linterrors", "typeerrors", "globals", "aliases", "nope", 1], r.randrange(1, 6)):
            if self.chance(0.08):
                fields.append("%s = %s" % (key if key != 1 else "[1]", r.choice(["nil", "true", "1", "\"x\"", "{}", "print", "{1, 2}", "coroutine.create(print)", "buffer.create(1)", "0/0"])))
            elif key == "languagemode":
                fields.append('languagemode = "%s"' % r.choice(["strict", "nonstrict", "nocheck", "x"]))
            elif key == "lint":
                fields.append("lint = { %s }" % ", ".join("[\"%s\"] = %s" % (r.choice(LINTS), r.choice(["true", "false", "1"])) for _ in range(r.randrange(4))))
            elif key in ("linterrors", "typeerrors"):
                fields.append("%s = %s" % (key, r.choice(["true", "false"])))
            elif key == "globals":
                fields.append("globals = { %s }" % ", ".join(r.choice(["\"%s\"" % r.choice(NAMES), "\"%s\"" % r.choice(NAMES), "[2] = \"b\"", "a = \"b\"", "1"]) for _ in range(r.randrange(4))))
            elif key == "aliases":
                fields.append("aliases = { %s }" % ", ".join("[\"%s\"] = \"%s\"" % (r.choice(self.aliases + ["", "a b"]), r.choice(["./lib", "./a", "../lib", ".", "", "@a", "@lib/x"])) for _ in range(r.randrange(4))))
            elif key == 1:
                fields.append("1")
            else:
                fields.append("nope = 1")
        table = "{ luau = { %s } }" % ", ".join(fields)
        c = r.random()
        if c < 0.6:
            return "return %s\n" % table
        return r.choice(["local function f() return %s end\nreturn f()\n", "error(\"no\")\nreturn %s\n", "return %s, 1\n", "coroutine.yield()\nreturn %s\n", "local x = \nreturn %s\n", "return setmetatable(%s, {})\n",
                         "print(\"config\")\nreturn %s\n", "local c = coroutine.wrap(function() coroutine.yield(%s) end)\nreturn c()\n", "return require(\"./m0\") or %s\n", "return (function(...) return ... end)(%s)\n", "local t = %s\nfor i = 1, 1000 do t[i] = i end\nreturn t\n"]) % table

    def program(self):
        r = self.r
        files = [(m + r.choice([".luau", ".luau", ".luau", ".lua"]) if m != "main" else "main.luau", self.module(m)) for m in self.modules]
        for folder in sorted({""} | {m.rsplit("/", 1)[0] + "/" for m in self.modules if "/" in m}):
            if self.chance(0.65):
                kind = r.random()
                if kind < 0.6 or kind > 0.95:
                    files.append((folder + ".luaurc", self.luaurc()))
                if kind >= 0.6:
                    files.append((folder + ".config.luau", self.config_luau()))
        return "".join("-- FILE %s\n%s" % f for f in files)


def program(rng):
    return Project(rng).program().encode("utf-8")


def split(source):
    """The files of a folder, as (path, bytes). A mutation may have made any text of it."""
    out = []
    for part in (b"\n" + source).split(b"\n-- FILE ")[1:]:
        path, _, body = part.partition(b"\n")
        parts = [p for p in path.decode("utf-8", "replace").strip().split("/") if p not in ("", ".", "..") and "\0" not in p and len(p) < 100]
        if parts:
            out.append(("/".join(parts[:4]), body + b"\n"))
    return out
