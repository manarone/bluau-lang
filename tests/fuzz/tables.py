"""Tables from every source that grow, shrink and are copied afterwards, with every key read back in several ways.

A lookup can take a shortcut that depends on where the table came from (a constructor, a library function, a copy, a template
in the bytecode) and on how the key was made (a constant, a string put together at run time, a number, a value). What is
stored has to be found in all of these ways, and `next` has to list each key once. No key is a table or a function, whose place
in the hash part depends on its address.
"""

import runtime

HELPERS = r"""local names = {}
for i = 1, 70 do names[i] = "k" .. i end
local function dump(label, t)
	local n, r = 0, {}
	for k, v in next, t do
		n += 1
		if rawget(t, k) ~= v and v == v then r[#r + 1] = "LOST " .. tostring(k) end
		if n < 200 then r[#r + 1] = show(k, { n = 0 }, 2) .. "=" .. show(v, { n = 0 }, 2) end
	end
	local found = 0
	for i = 1, 70 do if t[names[i]] ~= nil then found += i end end
	print(label, n, #t, found, concat(r, " "))
end
local function keep(...) return ... end
"""

SOURCES = ["{}", "{1, 2, 3}", "{x = 1}", "{x = 1, y = 2, k1 = 3}", "{k1 = 1, k2 = 2, k3 = 3, k4 = 4, k5 = 5}", "{1, 2, x = 3, [10] = 4}", "{[1] = 1, [2] = 2, [4] = 4}", "{nil, nil, 3}", "{f = print, k9 = {}}", "table.create(3)", "table.create(5, 0)", "table.create(0)", "table.pack()",
           "table.pack(1, nil, 3)", "table.pack(\"a\", \"b\")", "table.clone(A)", "table.clone({x = 1, k3 = 2})", "table.clone(table.freeze({k2 = 1}))", "table.move({1, 2, 3}, 1, 3, 1, {})", "table.move(A, 1, 4, 2, {k7 = 1})", "string.split(\"a,b,c\", \",\")", "setmetatable({}, {__index = A})",
           "setmetatable({k1 = 1}, {__index = function(t, k) return nil end, __newindex = rawset})", "keep({k1 = 1}, 2)", "{keep(1, 2, 3)}", "{x = 1, keep(1, 2)}", "(function() local t = {} t.k1 = 1 return t end)()", "{[vector.zero] = 2, [true] = 3, [1.5] = 4}", "coroutine.wrap(function() return {k1 = 1} end)()",
           "table.clone(table.create(4, 1))", "select(2, pcall(table.clone, {k5 = 5, 1}))", "os.date(\"!*t\", 0)", "{unpack({1, 2, 3})}", "{[\"k\" .. 1] = 1, k2 = 2}", "table.clone(string.split(\"q\", \",\"))", "{true, false, k1 = nil, k2 = false}"]
KEYS = ["1", "2", "3", "4", "5", "8", "9", "0", "-1", "1.5", "2^31", "2^53", "1e300", "true", "false", "vector.one", "\"\"", "\"a b\"", "\"1\"", "math.huge"]


class Tables:
    def __init__(self, rng):
        self.r = rng
        self.tables = ["A"]

    def field(self):
        r = self.r
        return r.choice(["x", "y", "n", "k%d" % r.randrange(1, 71), "k%d" % r.randrange(1, 12), "k%d" % r.randrange(1, 12)])

    def place(self, t):
        """One key, written in one of the ways."""
        r = self.r
        c = r.random()
        if c < 0.45:
            return "%s.%s" % (t, self.field())
        if c < 0.55:
            return "%s[\"%s\"]" % (t, self.field())
        if c < 0.70:
            return "%s[\"k\" .. %d]" % (t, r.randrange(1, 71))
        if c < 0.80:
            return "%s[names[%d]]" % (t, r.randrange(1, 71))
        return "%s[%s]" % (t, r.choice(KEYS))

    def value(self):
        r = self.r
        return r.choice(["1", "2", "\"v\"", "nil", "nil", "false", "{}", "A", "#%s" % r.choice(self.tables), self.place(r.choice(self.tables)), "3.5"])

    def stat(self, d=0):
        r = self.r
        t = r.choice(self.tables[-4:])
        n = r.choice([1, 3, 4, 5, 8, 9, 17, 33, 64, 70])
        a = r.randrange(1, 40)
        c = r.random()
        if c < 0.30:
            return "%s = %s\n" % (self.place(t), self.value())
        if c < 0.38:
            return "%s = (%s or 0) and 7\n" % (self.place(t), self.place(t))
        return r.choice([
            lambda: "for i = 1, %d do %s[names[i]] = i end\n" % (n, t), lambda: "for i = %d, %d do %s[\"k\" .. i] = i end\n" % (a, min(70, a + n), t), lambda: "for i = %d, 1, -1 do %s[i] = i end\n" % (n, t), lambda: "for i = 1, %d do %s[#%s + 1] = i end\n" % (n, t, t),
            lambda: "for i = 1, %d do %s[names[i]] = nil end\n" % (n, t), lambda: "for i = 1, %d do %s[i] = nil end\n" % (n, t), lambda: "for k in next, %s do %s[k] = nil end\n" % (t, t), lambda: "table.clear(%s)\n" % t, lambda: "table.insert(%s, 1)\n" % t, lambda: "table.remove(%s)\n" % t,
            lambda: "for k, v in pairs(%s) do if type(v) == \"number\" then %s[k] = v + 1 end end\n" % (t, t), lambda: "%s = table.clone(%s)\n" % (t, r.choice(self.tables)) if t != "A" else "A.x = 1\n", lambda: "collectgarbage()\n", lambda: "table.move(%s, 1, 4, 3)\n" % t, lambda: "rawset(%s, \"k\" .. %d, 9)\n" % (t, a),
            lambda: "dump(\"%s\", %s)\n" % (t, t), lambda: "print(%s, %s, %s)\n" % tuple("type(%s)" % self.place(t) for _ in range(3)), lambda: "%s.x, %s.k3, %s.k44 = %s, %s, %s\n" % (t, t, t, self.value(), self.value(), self.value()),
            lambda: "for i = 1, %d do\n%send\n" % (r.choice([2, 5, 30]), "".join(self.stat(d + 1) for _ in range(2))) if d < 2 else "%s.k1 = 1\n" % t, lambda: "%s.%s = %s.%s\n" % (t, self.field(), r.choice(self.tables), self.field()), lambda: "table.freeze(table.clone(%s)).k1 = nil\n" % t if self.r.random() < 0.02 else "%s.y = 2\n" % t,
        ])()

    def program(self):
        r = self.r
        s = runtime.PRELUDE.replace("@SEED@", "1").replace("@FUEL@", "1000") + HELPERS + "local A = {k1 = 11, k2 = 22, 5, 6, 7}\n"
        for i in range(r.choice([1, 2, 3])):
            name = "T%d" % i
            self.tables.append(name)
            s += "local %s = %s\n" % (name, r.choice(SOURCES))
        body = "".join(self.stat() for _ in range(r.choice([3, 6, 12, 20])))
        # in a function that is called several times the shortcuts are warm, and the tables are other ones each time
        if r.random() < 0.6:
            s += "local function work(i)\n%s%send\nfor i = 1, %d do out(\"work\", pcall(work, i)) end\n" % ("".join("%s = %s\n" % (t, r.choice(SOURCES)) for t in self.tables[1:] if r.random() < 0.7), body, r.choice([2, 5, 40]))
        else:
            s += "out(\"body\", pcall(function()\n%send))\n" % body
        read = "print(%s)\n" % ", ".join("type(%s)" % ("%s.k%d" % (r.choice(self.tables), k)) for k in r.sample(range(1, 71), 12))
        return s + "".join("dump(\"%s\", %s)\n" % (t, t) for t in self.tables) + read


def program(rng, size=None):
    return Tables(rng).program().encode("utf-8")
