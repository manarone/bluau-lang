"""Numbers where strings are expected: their texts have 1 to 25 bytes, and short strings are kept in another way than long ones.

Every function that takes a string gets numbers, their texts and strings around the limits of 8, 16 and 24 bytes, also joined to each
other, as separators, as keys of tables and in buffers. Some functions run until they are hot.
"""

import runtime

USES = """tostring(A)|#tostring(A)|tostring(A) .. B|A .. B|"" .. A|A .. B .. C|A .. "|" .. B .. "|" .. A|`{A}`|`<{A}|{B}>`|tostring(A) == A .. ""|tostring(A) < tostring(B)|({[tostring(A)] = 1})[A .. ""]|next({[tostring(A)] = B})
table.concat({A})|table.concat({A, B})|table.concat({A, B, C}, ",")|table.concat({A, "a", B}, C)|table.concat({1, 2, 3}, A)|table.concat({LONG, A, "end"})|table.concat({A, B, C, A, B}, "", 2, 4)|table.concat({A, A, A, A, A, A, A, A}, "; ")|table.concat(list)|table.concat(list, A)
string.len(A)|string.sub(A, I)|string.sub(A, I, J)|string.sub(A, -I)|string.sub(A, 20)|string.byte(A, I)|string.byte(A, -1)|string.byte(A, 1, -1)|string.rep(A, 3)|string.rep("ab", 3, A)|string.rep(A, 2, B)|string.reverse(A)|string.upper(A)|string.lower(A)
string.find(A, "%d", I)|string.find(A, B, 1, true)|string.find("x" .. A, A, 1, true)|string.match(A, "(%d)(.*)$")|string.match(A, "%d+$")|string.gsub(A, "%d", "x")|string.gsub("abc", "%w", A)|string.gsub("abc", "%w", {a = A, b = B})|string.gsub("abc", "%w", function() return A end)|string.gmatch(A, "%d")()
string.split(A, ".")[1]|#string.split(A, "")|table.concat(string.split("1" .. A .. "2", A), "/")|string.split(A)[1]|string.format("%s", A)|string.format("%s%s", A, B)|string.format("%30s|%-30s|%.5s", A, B, C)|string.format("%*", A)|string.format("%q", tostring(A))|string.format("%d %s", I, A)
string.pack("s1", A)|string.pack("z", A)|string.unpack("z", string.pack("z", A))|tonumber(tostring(A))|utf8.len(A)|utf8.codepoint(A, 1)|buffer.tostring(buffer.fromstring(A))|buffer.len(buffer.fromstring(A))|(function() buffer.writestring(buf, I, A) return buffer.readstring(buf, 0, 40) end)()
tostring(A):upper()|tostring(A):sub(I, J)|tostring(A):len()|tostring(A):rep(2)|(A .. ""):byte(-1)|tostring(A):find("%d$")|tostring(tostring(A))|string.char(string.byte(A, 1, -1))|pcall(error, A)|rawequal(tostring(A), A .. "")|type(tostring(A))|rawlen(tostring(A))|select("#", string.byte(A, 1, -1))|tostring(vector.create(A, B, C))"""


class Texts:
    def __init__(self, rng):
        self.r = rng

    def number(self):
        """Texts of every length are about as frequent."""
        r = self.r
        c = r.random()
        if c < 0.28:
            return r.choice([repr(-r.uniform(1e-6, 1e-5)), "(-1 / %d)" % r.randrange(100001, 999999), "-0.0000012142656789020123"])
        if c < 0.40:
            return repr(r.choice([-1, 1]) * r.uniform(1e-7, 1e-4))
        if c < 0.60:
            return str(r.randrange(-10 ** r.randrange(1, 16), 10 ** r.randrange(1, 16)))
        if c < 0.80:
            return repr(round(r.uniform(-1000, 1000), r.randrange(0, 14)))
        if c < 0.92:
            return repr(r.choice([-1, 1]) * r.uniform(1, 10) * 10.0 ** r.randrange(-307, 308))
        return r.choice(["0", "-0", "(0/0)", "(1/0)", "(-1/0)", "1e21", "-1e21", "5e-324", "-1.7976931348623157e308", "123456789012345680000"])

    def value(self):
        r = self.r
        if r.random() < 0.72:
            return self.number()
        return '"%s"' % ("abcdefghijklmnopqrstuvwxyz0123456789" * 3)[:r.choice([0, 1, 7, 8, 9, 15, 16, 17, 23, 24, 25, 26, 40, 90])]

    def program(self):
        r = self.r
        s = runtime.PRELUDE.replace("@SEED@", "1").replace("@FUEL@", "0") + "local buf = buffer.create(200)\nlocal LONG = string.rep(\"long \", 20)\nlocal list = {%s}\nlocal fs = {}\n" % ", ".join(self.value() for _ in range(r.choice([1, 3, 9])))
        uses = [u for line in USES.split("\n") for u in self.split(line)]
        for k in range(r.choice([4, 10, 25])):
            u = r.choice(uses)
            form = r.choice(["return %s", "return %s", "return (%s)", "local x = %s return x", "local x, y = %s return x, y", "local t = {%s} return #t, t[1]", "return %s == B, B"]) % u
            s += "fs[%d] = function(A, B, C, I, J) %s end\n" % (k + 1, form)
        s += "local values = {\n%s}\n" % "".join("{%s, %s, %s, %d, %d},\n" % (self.value(), self.value(), self.value(), r.choice([1, 2, 5, 9, 24, 25]), r.choice([-1, -1, -2, 3, 17, 24, 25])) for _ in range(r.choice([3, 8, 15])))
        n = r.choice([1, 2, 4, 40, 700])
        s += "local function shown(...) local t = table.pack(...) for i = 1, t.n do t[i] = if type(t[i]) == \"string\" then fmt(\"%q\", t[i]) else show(t[i], {n = 0}, 2) end return concat(t, \" \") end\n"
        s += "local first = {}\nfor i = 1, %d do for k, f in fs do for j, v in values do\nif i == 1 or i == %d then\nlocal x = shown(pcall(f, v[1], v[2], v[3], v[4], v[5]))\n" % (n, n)
        return s + "if i == 1 then first[k * 100 + j] = x print(k, j, x) elseif first[k * 100 + j] ~= x then print(\"CHANGED\", k, j, x) end\nelse pcall(f, v[1], v[2], v[3], v[4], v[5]) end\nend end end\n"

    @staticmethod
    def split(line):
        """At the bars that aren't in a string or in braces."""
        found, now, inside = [], "", None
        for c in line:
            if inside:
                inside = None if c == inside else inside
            elif c in "\"`":
                inside = c
            elif c == "|":
                found.append(now)
                now = ""
                continue
            now += c
        return found + [now]


def program(rng, size=None):
    return Texts(rng).program().encode("utf-8")
