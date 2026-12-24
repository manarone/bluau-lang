"""Large numbers of coroutines that are created, end, fail, wait and are collected, while others run.

Their stacks are used again for the next ones, so each one looks at what it finds in fresh locals and arguments, grows its stack
or not, leaves closures over its locals behind and is dropped at any point. Closures of coroutines that are gone are read and
written later. Functions of the library are the body of some.
"""

import runtime

NATIVE = ["print and select", "pcall", "coroutine.yield", "string.rep", "table.pack", "table.unpack", "error", "type", "coroutine.wrap", "coroutine.create", "tostring", "math.max", "coroutine.running", "xpcall", "next", "setmetatable", "string.gsub", "table.sort", "assert", "coroutine.isyieldable", "O"]
VALUES = ["n", "n", "n + 0.5", '"s" .. n', "nil", "true", "false", "T", "O", "vector.create(n, 1, 2)", "2^40", "slot", "{n}", "last"]

HELPERS = r"""local T, many = {4, 5, 6}, table.create(100, 7)
local O = setmetatable({ n = 1 }, { __call = function(self, a, b) return b, a end })
local pool, shared, kept, last, total, lines, n = {}, {}, {}, nil, 0, 0, 0
local function say(...)
	lines += 1
	if lines > 300 then return ... end
	local seen, r = { n = 0 }, {}
	for j = 1, math.min(select("#", ...), 24) do r[j] = show(cap((select(j, ...))), seen, 2) end
	print(n, select("#", ...), concat(r, " "))
	return ...
end
local function add(...) local s = 0 for j = 1, select("#", ...) do local x = select(j, ...) s += if type(x) == "number" and x == x then x % 65536 elseif x == nil then 0.5 else 1 end return s end
local function down(k, ...) if k <= 0 then return ... end return (down(k - 1, k, ...)) end
"""


class Crowds:
    def __init__(self, rng):
        self.r = rng
        self.k = 0
        self.slots = rng.choice([1, 3, 8, 40])

    def chance(self, p):
        return self.r.random() < p

    def fresh(self, prefix="v"):
        self.k += 1
        return prefix + str(self.k)

    def values(self, have, most=4, many=0.06):
        r = self.r
        found = [r.choice(have) if have and self.chance(0.5) else r.choice(VALUES) for _ in range(r.randrange(most + 1))]
        c = r.random()
        if c < many:
            found.append("table.unpack(many, 1, %d)" % r.choice([5, 17, 18, 19, 20, 21, 60, 100]))
        elif c < many + 0.08 and "..." in have:
            found.append("...")
        return found

    def list(self, have, **more):
        return ", ".join(self.values(have, **more))

    def behind(self, args):
        return ", " + args if args else ""

    def step(self, have):
        """Something in the middle of a coroutine."""
        r = self.r
        c = r.random()
        names = [x for x in have if x != "..."]
        x = r.choice(names) if names else "total"
        if c < 0.34:
            fresh = [self.fresh() for _ in range(r.choice([1, 1, 2, 3, 6]))]
            have += fresh
            return "local %s = coroutine.yield(%s)\n" % (", ".join(fresh), self.list(have))
        if c < 0.44:
            # what is in registers that nothing was written to
            fresh = [self.fresh() for _ in range(r.choice([1, 3, 12, 30, 120]))]
            have += fresh[:3]
            return "local %s\ntotal += add(%s)\n" % (", ".join(fresh), ", ".join(fresh[:20]))
        if c < 0.58 and names:
            y, z = self.fresh("u"), self.fresh("u")
            have.append(y)
            return "local %s, %s = %s, 0\nshared[slot] = function(z) %s += 1 if z then %s = z end return %s, %s end\nkept[slot] = function() return %s, %s end\n" % (y, z, x, z, y, y, z, y, z)
        if c < 0.64:
            return "down(%d)\n" % r.choice([2, 5, 20, 60, 180])
        if c < 0.70:
            return "if n %% %d == 0 then %s end\n" % (r.choice([2, 3, 7, 11]), r.choice(["error(\"stop\")", "error({n})", "error()", "collectgarbage()", "return n, slot", "return", "say(debug.traceback(\"\", 1))", "coroutine.yield(coroutine.running())", "last = coroutine.running()", "table.clear(pool)", "say(pcall(coroutine.close, pool[slot]))", "string.rep(\"x\", 20000)"]))
        if c < 0.76:
            return "for j = 1, %d do total += add(coroutine.yield(j, %s)) end\n" % (r.choice([2, 5]), self.list(names) or "nil")
        if c < 0.82:
            return r.choice(["total += add(pcall(function(...) coroutine.yield(...) error(n) end%s))\n", "say(coroutine.wrap(function(...) local a, b, c = ... coroutine.yield(b) return c, a end)(1%s))\n", "total += add(select(2, coroutine.resume(coroutine.create(function(...) return ... end)%s)))\n"]) % self.behind(self.list(have))
        if c < 0.86:
            return "total += add(%s)\n" % self.list(have)
        if c < 0.90 and names:
            return "%s = %s\n" % (x, (self.values(have, 1) + ["n"])[0])
        if c < 0.94:
            return "%s = nil\n" % r.choice(["pool[slot]", "shared[slot]", "kept[slot]", "last"])
        return "say(%s)\n" % self.list(have)

    def body(self):
        """A function that becomes a coroutine."""
        r = self.r
        if self.chance(0.12):
            return r.choice(NATIVE)
        params = [self.fresh("p") for _ in range(r.choice([0, 0, 1, 2, 3, 8]))]
        varargs = self.chance(0.3)
        have = params + ["..."] * varargs
        s = "function(%s)\n" % ", ".join(have)
        s += "".join(self.step(have) for _ in range(r.choice([0, 0, 1, 1, 2, 3, 5])))
        c = r.random()
        if c < 0.7:
            s += "return %s\n" % self.list(have)
        elif c < 0.8:
            s += "error(%s)\n" % r.choice(["\"end\"", "n", "nil", "T"])
        elif c < 0.85:
            s += "return coroutine.yield(%s)\n" % self.list(have)
        elif c < 0.9:
            s += "return pcall(coroutine.yield%s)\n" % self.behind(self.list(have))
        return s + "end"

    def bind(self, expression):
        r = self.r
        return r.choice([lambda: expression + "\n", lambda: "total += add(%s)\n" % expression, lambda: "local %s = %s\n" % (", ".join(self.fresh("w") for _ in range(r.choice([1, 2, 3, 5]))), expression), lambda: "say(%s)\n" % expression, lambda: "last = %s\n" % expression, lambda: "T = {%s}\n" % expression])()

    def act(self):
        """What the main loop does with the crowd."""
        r = self.r
        c = r.random()
        b = "b%d" % r.randrange(1, self.bodies + 1)
        a = self.list(["n", "slot"])
        if c < 0.22:
            return "pool[slot] = coroutine.create(%s)\n" % b + (self.bind("coroutine.resume(pool[slot]%s)" % self.behind(a)) if self.chance(0.8) else "")
        if c < 0.34:
            return self.bind(r.choice(["coroutine.wrap(%s)(%s)", "coroutine.wrap(%s)(%s)", "pcall(function(...) return coroutine.wrap(%s)(...) end, %s)"]) % (b, a or "n"))
        if c < 0.40:
            return self.bind("coroutine.resume(coroutine.create(%s)%s)" % (b, self.behind(a)))
        if c < 0.58:
            return "if pool[slot] then\n%send\n" % self.bind("coroutine.resume(pool[slot]%s)" % self.behind(a))
        if c < 0.64:
            return "if pool[slot] and costatus(pool[slot]) ~= \"normal\" and costatus(pool[slot]) ~= \"running\" then\n%send\n" % self.bind("coroutine.close(pool[slot])")
        if c < 0.70:
            return "pool[slot] = nil\n"
        if c < 0.80:
            return "if shared[slot] then total += add(shared[slot](%s)) end\nif kept[slot] then total += add(kept[slot]()) end\n" % r.choice(["", "n", "T", "\"s\""])
        if c < 0.86:
            return "if n %% %d == 0 then collectgarbage(%s) end\n" % (r.choice([1, 2, 5, 17]), r.choice(["", "", '"step", 10', '"step"']))
        if c < 0.92:
            return "if n %% %d == 0 then %s end\n" % (r.choice([5, 17]), r.choice(["table.clear(pool)", "table.clear(shared)", "table.clear(kept)", "last = nil", "say(last)", "for j = 1, 30 do pool[j] = coroutine.create(b1) end", "down(100)"]))
        if c < 0.96:
            return "for x, y in coroutine.wrap(%s) do total += add(x, y) if total %% 3 == 0 then break end tick() end\n" % b
        return "say(pool[slot] and debug.traceback(pool[slot]), pool[slot] and costatus(pool[slot]))\n"

    def program(self):
        r = self.r
        self.bodies = r.choice([1, 2, 3, 5])
        rounds = r.choice([10, 60, 200, 600])
        s = runtime.PRELUDE.replace("@SEED@", "1").replace("@FUEL@", "5000") + HELPERS
        s += "local slot = 1\nlocal %s\n" % ", ".join("b%d" % k for k in range(1, self.bodies + 1))
        for k in range(1, self.bodies + 1):
            s += "b%d = %s\n" % (k, self.body())
        loop = "for round = 1, %d do\nn = round\nslot = round * %d %% %d + 1\n" % (rounds, r.choice([1, 1, 3, 7]), self.slots)
        loop += "".join(self.act() for _ in range(r.choice([1, 2, 3, 4, 6]))) + "end\n"
        c = r.random()
        if c < 0.5:
            s += "say(pcall(function()\n%send))\n" % loop
        elif c < 0.8:  # another coroutine is in charge, and yields now and then
            s += "local main = coroutine.wrap(function()\n%send)\nfor j = 1, 50 do say(pcall(main, j)) end\n" % loop.replace("n = round\n", "n = round\nif round % 9 == 0 then coroutine.yield(round) end\n")
        else:
            s += "for again = 1, 3 do\nlocal ok, e = pcall(function()\n%send)\nif not ok then say(e) end\nend\n" % loop
        return s + "for j = 1, %d do say(pool[j], shared[j] and shared[j](), kept[j] and kept[j]()) end\ncollectgarbage()\nsay(\"end\", total, T, last)\n" % min(self.slots, 8)


def program(rng, size=None):
    return Crowds(rng).program().encode("utf-8")
