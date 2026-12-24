"""Tables from the same constructors again and again, which must have nothing in common.

The VM may take a table that was made ahead, copy the memory of one that grew like it, or give a new one the memory of one that died.
Here up to a few hundred tables from a few constructors are alive at once, in a ring. Each one is changed in its own way: fields come, go
and come back, arrays grow and shrink, some are frozen, cloned, cleared or get a metatable. Others die, in turns of different sizes, with
collections in between. A new table is looked at before anything happens to it, and all that are alive every now and then.
Some fields are found behind `__index`, by functions that run often enough to become machine code, with objects that change on the way.
"""

import runtime

NAMES = ["x", "y", "z", "a", "b", "name", "next", "count", "value", "n", "id", "left", "right", "key", "size", "kind", "alpha", "beta", "w", "h"]
VALUES = ["i", "i", "1", "0", "0.5", "true", "false", "nil", '"s"', '"s" .. i % 7', "vector.one", "{}", "{i}", "{x = i}", "shared", "i * 2", "-1 / (823543 + i % 9)", "f0", "print"]
CONSTANTS = ["0", "1", "2.5", "true", "false", '"s"', '"text"', "nil", "-1", "vector.create(1, 2, 3)"]

HELPERS = r"""local shared = {x = 1, y = 2}
local ring, made, lost, sum = {}, 0, 0, 0
local function f0() end
local function look(v)
	local t = type(v)
	if t == "number" or t == "string" or t == "boolean" or t == "vector" then return tostring(v) end
	if t ~= "table" then return t end
	local n, s = 0, 0
	for k, x in next, v do n += 1 if type(x) == "number" and x == x then s += x end end
	return `<{n} {rawlen(v)} {s}>`
end
local function whole(t)
	local names, c = {}, 0
	for k, v in next, t do c += 1 names[c] = `{look(k)}={look(v)}` end
	if sorted then table.sort(names) end -- the order depends on when keys that were removed are collected
	return `{#t} {if table.isfrozen(t) then "frozen" else ""} {if getmetatable(t) then "meta" else ""} {concat(names, " ")}`
end
local function keep(t, size)
	made += 1
	local k = made % size + 1
	if ring[k] ~= nil then lost += 1 end
	ring[k] = t
	return t
end
local function add(v) sum = (sum * 3 + if type(v) == "number" and v == v and v < 1e9 and v > -1e9 then v elseif v == nil then 0.5 elseif type(v) == "string" then #v else 1) % 1048576 end
"""


class Copies:
    def __init__(self, rng):
        self.r = rng

    def chance(self, p):
        return self.r.random() < p

    def constructor(self):
        r = self.r
        c = r.random()
        n = r.choice([1, 1, 2, 2, 3, 3, 4, 4, 5, 8, 9])
        names = r.sample(NAMES, n)
        if c < 0.30:
            return "{%s}" % ", ".join("%s = %s" % (k, r.choice(VALUES)) for k in names)
        if c < 0.45:
            return "{%s}" % ", ".join("%s = %s" % (k, r.choice(CONSTANTS)) for k in names)
        if c < 0.55:
            return "{}"
        if c < 0.70:
            return "{%s}" % ", ".join(r.choice(VALUES) for _ in range(r.choice([1, 2, 3, 4, 7, 8, 14, 15, 16, 17])))
        if c < 0.78:
            return "{%s, %s}" % (", ".join("%s = %s" % (k, r.choice(VALUES)) for k in names[:4]), ", ".join(r.choice(VALUES) for _ in range(r.choice([1, 2, 5]))))
        if c < 0.86:
            return "{[%s] = %s}" % (r.choice(["i", "i % 3", '"k" .. i % 5', "shared", "true", "1", "2"]), r.choice(VALUES))
        return r.choice(["table.create(%d)", "table.create(%d, 0)", "table.create(%d, i)"]) % r.choice([0, 1, 3, 8, 15, 16])

    def change(self, t):
        r = self.r
        k = r.choice(self.names)
        v = r.choice(VALUES)
        c = r.random()
        if c < 0.40:
            return "%s.%s = %s\n" % (t, k, v)
        if c < 0.52:
            return "%s.%s = nil\n" % (t, k) + ("%s.%s = %s\n" % (t, r.choice([k, k, r.choice(self.names)]), v) if self.chance(0.6) else "")
        if c < 0.68:
            return r.choice(["%s[#%s + 1] = i\n" % (t, t), "for q = 1, i %% %d do %s[q] = q end\n" % (r.choice([3, 5, 9, 18, 40]), t), "%s[#%s] = nil\n" % (t, t), "%s[1] = i\n" % t, "%s[i %% 20] = i\n" % t, '%s["k" .. i %% %d] = i\n' % (t, r.choice([3, 12, 40]))])
        if c < 0.74:
            return "table.clear(%s)\n" % t
        if c < 0.80:
            return "%s = keep(table.clone(%s), size)\n" % (t, t)
        if c < 0.85:
            return "setmetatable(%s, C%d)\n" % (t, r.randrange(3))
        if c < 0.88:
            return "if i %% %d == 0 then table.freeze(%s) end\n" % (r.choice([3, 10]), t)
        if c < 0.93:
            return "add(%s.%s)\n" % (t, k)
        return "local u = ring[i %% %d + 1] if u then u.%s = %s add(u.%s) end\n" % (r.choice([3, 8, 20]), k, v, r.choice(self.names))

    def maker(self, k):
        r = self.r
        s = "local function make%d(i, size)\n" % k
        for q in range(r.choice([1, 1, 2, 3])):
            t = "t%d" % q
            s += "local %s = %s\n" % (t, self.constructor())
            if self.chance(0.6):
                s += "if whole(%s) ~= first[%d] then if first[%d] == nil or varies[%d] then first[%d] = whole(%s) varies[%d] = true add(first[%d]) end end\n" % (t, self.sites, self.sites, self.sites, self.sites, t, self.sites, self.sites)
                self.sites += 1
            if self.chance(0.9):
                s += "keep(%s, size)\n" % t
            for _ in range(r.choice([0, 1, 1, 2, 4])):
                c = self.change(t)
                s += "do %s end\n" % c.strip() if "local" in c else "if i %% %d == %d then\n%send\n" % (r.choice([2, 3, 7, 30]), r.choice([0, 1]), c) if self.chance(0.4) else c
        return s + "return t0\nend\n"

    def finder(self, k):
        """Fields of objects whose classes have them, own ones that come and go, and classes that change."""
        r = self.r
        s = "local function find%d(o, i)\n" % k
        for _ in range(r.choice([1, 2, 4])):
            n = r.choice(self.names)
            s += r.choice(["add(o.%s)\n" % n, "add(o.%s)\n" % n, "o.%s = %s\n" % (n, r.choice(VALUES)), "if i %% %d == 0 then o.%s = nil end\n" % (r.choice([2, 5]), n), "local m = o:say(i) add(m)\n", "for q = 1, 3 do add(o.%s) end\n" % n, "o.%s = (tonumber(o.%s) or 0) + 1\n" % (n, n), "add(o.%s == o.%s)\n" % (n, r.choice(self.names))])
        return s + "end\n"

    def passing(self):
        """Functions that are loaded, used a few times and forgotten, with names that nobody else has. What comes after them gets their memory."""
        r = self.r
        own = ["u%d", "v%d", "long_name_%d"]
        kinds = []
        for _ in range(r.choice([2, 3, 4])):
            names = r.sample(own, r.choice([0, 1, 1, 2])) + r.sample(self.names, min(len(self.names), r.choice([1, 2, 3])))
            r.shuffle(names)
            values = [r.choice(CONSTANTS if self.chance(0.6) else ["i", "i * 2", "{}"]).replace('"', "'") for _ in names]
            if self.chance(0.5):
                kinds.append('"local i = ... return {%s}"' % ", ".join("%s = %s" % x for x in zip(names, values)))
            else:
                kinds.append('"local i = ... local t = {} %s return t"' % " ".join("t.%s = %s" % x for x in zip(names, values)))
        reads = " ".join("add(o.%s)" % n for n in r.sample(self.names, min(len(self.names), 3)))
        finds = " ".join("s ..= look(o.%s) .. \" \"" % n for n in r.sample(self.names, min(len(self.names), 3)))
        s = "local function read(o) %s end\nlocal function find(o) local s = \"\" %s return s end\n" % (reads, finds)
        s += "do local kinds, live = {%s}, {}\nfor q = 1, %d do\nlocal n = q %% %d\n" % (", ".join(kinds), r.choice([12, 30, 60]), r.choice([3, 7, 50]))
        s += "local f = loadstring((gsub(kinds[q % #kinds + 1], \"%%d\", tostring(n))))\n"
        s += "for w = 1, %s do local o = f(w) read(o) live[(q + w) %% %d + 1] = o if w < 3 then print(q, whole(o), find(o)) end end\n" % (r.choice(["3", "q % 5 + 1", "9", "20"]), r.choice([1, 5, 20]))
        s += "f = nil if q %% %d == 0 then %scollectgarbage() end\nend\nfor q, o in live do read(o) print(q, whole(o), find(o)) end end\n" % (r.choice([1, 2, 5]), r.choice(["", "", "table.clear(live) "]))
        return s

    def program(self):
        r = self.r
        self.sites = 0
        self.names = r.sample(NAMES, r.choice([3, 5, 9]))
        s = runtime.PRELUDE.replace("@SEED@", "1").replace("@FUEL@", "0") + ("local sorted = %s\n" % r.choice(["true", "false"])) + HELPERS + "local first, varies = {}, {}\n"
        for k in range(3):
            s += "local C%d = {%s}\nC%d.__index = %s\nfunction C%d.say(self, i) return i end\n" % (k, ", ".join("%s = %s" % (n, r.choice(CONSTANTS)) for n in r.sample(self.names, r.randrange(3))), k, r.choice(["C%d" % k, "C%d" % max(k - 1, 0), "C0"]), k)
        for k in (1, 2):
            if self.chance(0.6):
                s += "setmetatable(C%d, C%d)\n" % (k, k - 1)
        large = self.chance(0.07)  # under stress these take a hundred times as long
        makers = r.choice([1, 2, 5, 12, 24] if large else [1, 1, 2, 3, 6])  # the VM remembers a few constructors at a time
        for k in range(makers):
            s += self.maker(k)
        finders = r.choice([1, 2, 3])
        for k in range(finders):
            s += self.finder(k)
        if self.chance(0.4):
            s += self.passing()
        for part in range(r.choice([1, 2, 3])):
            rounds = r.choice([20, 30, 60]) if not large else r.choice([100, 400, 1000]) if makers < 9 else r.choice([20, 100, 300])
            s += "for i = 1, %d do\nlocal size = %s\n" % (rounds, r.choice(["8", "20", "64", "200", "300", "i % 50 + 1", "if i % 100 < 50 then 200 else 10"] if large else ["8", "12", "30", "i % 20 + 1", "if i % 20 < 10 then 30 else 5"]))
            for _ in range(r.choice([1, 2, 3])):
                k = r.randrange(makers)
                call = r.choice(["make%d(i, size)", "make%d(i, size)", "pcall(make%d, i, size)", "coroutine.wrap(make%d)(i, size)"]) % k
                s += "pcall(function() %s end)\n" % call if call.startswith(("make", "cor")) else call + "\n"
            if makers > 4 and self.chance(0.5):
                s += "for q, make in {%s} do pcall(make, i, size) end\n" % ", ".join("make%d" % k for k in range(makers))
            if self.chance(0.7):
                s += "local o = ring[i %% %d + 1]\nif o then %s end\n" % (r.choice([5, 8, 40]), " ".join("pcall(find%d, o, i)" % k for k in range(finders)))
            if self.chance(0.4):
                s += "if i %% %d == 0 then for q = 1, #ring, %d do ring[q] = false end end\n" % (r.choice([10, 40, 150]), r.choice([1, 2, 3, 7]))
            if self.chance(0.3):
                s += "if i %% %d == 0 then local f = loadstring(\"local i = ... return %s\") if f then for q = 1, 12 do keep(f(q), size).x = q end end end\n" % (r.choice([25, 60]), self.constructor().replace('"', "'").replace("shared", "nil").replace("f0", "nil"))
            if self.chance(0.5):
                s += "if i %% %d == 0 then collectgarbage() end\n" % r.choice([7, 33, 100] if large else [7, 13, 25])
            if self.chance(0.4):
                s += "if i == %d then C%d.%s = i C%d.%s = nil end\n" % (rounds // 2, r.randrange(3), r.choice(self.names), r.randrange(3), r.choice(self.names))
            s += "if i %% %d == 0 then for q = 1, #ring do local t = ring[q] if t then add(whole(t)) end end end\nend\n" % (r.choice([10, 50, 100]) if large else rounds // 2)
            s += "for q = 1, math.min(#ring, 12) do local t = ring[q] print(q, t and whole(t)) end\nprint(sum, made, lost, look(shared))\n"
        return s


def program(rng, size=None):
    return Copies(rng).program().encode("utf-8")
