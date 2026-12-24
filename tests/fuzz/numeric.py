"""Operations on numbers and vectors with random and extreme values, whose results are shown to the last bit.

Each operation is a small function, with annotated parameters, without or with some, and with constants in place of some. It is called with
the same values before and after it ran often enough to become machine code: a result must not depend on that.
"""

import runtime

UNARY = """-N|math.abs(N)|math.ceil(N)|math.floor(N)|math.round(N)|math.sign(N)|math.sqrt(N)|math.exp(N)|math.log(N)|math.log10(N)|math.deg(N)|math.rad(N)|math.modf(N)|math.frexp(N)|math.isnan(N)|math.isinf(N)|math.isfinite(N)|math.sinh(N)|math.cosh(N)|math.tanh(N)
bit32.bnot(N)|bit32.byteswap(N)|bit32.countlz(N)|bit32.countrz(N)|tostring(N)|N .. ""|string.format("%d %x", N, N)|string.format("%.14g %.3f %e", N, N, N)|({1, 2, 3})[N]|not N|N == N|tonumber(tostring(N))|string.rep("x", N % 9)|string.char(N % 256)|N % 1 == 0"""
BINARY = """N + M|N - M|N * M|N / M|N // M|N % M|N ^ M|N < M|N <= M|N == M|N ~= M|N > M|math.atan2(N, M) == math.atan2(N, M)|math.fmod(N, M)|math.log(N, M)|math.max(N, M)|math.min(N, M)|math.pow(N, M)|math.ldexp(N, M % 70)|math.clamp(N, -M * M, M * M)|math.lerp(N, M, 0.3)|math.lerp(N, M, 1)|N * M + N|(N + M) * 0.5 - M|N - M * 3
bit32.band(N, M)|bit32.bor(N, M)|bit32.bxor(N, M)|bit32.btest(N, M)|bit32.lshift(N, M % 40)|bit32.rshift(N, M % 40)|bit32.arshift(N, M % 40)|bit32.lrotate(N, M)|bit32.rrotate(N, M)|bit32.extract(N, M % 32)|bit32.extract(N, 3, 7)|bit32.replace(N, M, 4, 9)|math.noise(N, M)|math.noise(N, M, 0.5)|math.map(N, 0, 10, M, 5)|vector.create(N, M)|vector.create(N, M, 1).y|N <= M and N or M"""
VECTOR = """V + W|V - W|V * W|V / W|V // W|V * N|N * V|V / N|N / V|V // N|N // V|-V|V == W|V.x + N|V.y * V.z|vector.floor(V)|vector.ceil(V)|vector.abs(V)|vector.sign(V)|vector.dot(V, W)|vector.cross(V, W)|vector.magnitude(V)|vector.normalize(V)|vector.min(V, W)|vector.max(V, W)|vector.max(V, W, V * 2)
vector.clamp(V, vector.min(W, V), vector.max(W, V))|vector.lerp(V, W, N)|vector.lerp(V, W, 0.25)|V * 2 + W|(V - W) * (V + W)|vector.dot(V, V)|tostring(V)|V.X|V * vector.one // W"""
BUFFER = """(function() buffer.writeKIND(buf, 8, N) return buffer.readKIND(buf, 8) end)()|(function() buffer.writeKIND(buf, i % 9, N) return buffer.readKIND(buf, i % 9) end)()|(function() buffer.writei32(buf, 0, N) return buffer.readu16(buf, 1), buffer.readi8(buf, 3) end)()
(function() buffer.writef64(buf, 0, N) return buffer.readu32(buf, 4) end)()|(function() buffer.writebits(buf, i % 60, 7, N) return buffer.readbits(buf, i % 60, 7) end)()"""


def split(text):
    return text.replace("\n", "|").split("|")


HELPERS = r"""local buf = buffer.create(24)
local function bits(x)
	if type(x) == "vector" then return bits(x.x) .. "," .. bits(x.y) .. "," .. bits(x.z) end
	if type(x) ~= "number" then return tostring(x) end
	return if x ~= x then "nan" elseif x == 0 then (if 1 / x < 0 then "-0" else "0") else fmt("%.17g", x)
end
local function all(ok, ...) local r = table.pack(...) for k = 1, r.n do r[k] = bits(r[k]) end return tostring(ok) .. " " .. concat(r, " ", 1, r.n) end
"""


class Numbers:
    def __init__(self, rng):
        self.r = rng

    def number(self):
        r = self.r
        c = r.random()
        if c < 0.06:  # texts of 25 bytes, one more than a short string has
            return repr(r.choice([-1, -1, 1]) * r.uniform(1e-6, 1e-5))
        if c < 0.3:
            return str(r.randrange(-300, 300))
        if c < 0.5:
            return repr(r.uniform(-1000, 1000))
        if c < 0.6:
            return repr(r.randrange(-2 ** 33, 2 ** 33) + r.choice([0, 0, 0.5]))
        if c < 0.7:
            return repr(r.choice([-1, 1]) * 2.0 ** r.randrange(-150, 140))
        if c < 0.78:
            return repr(r.uniform(-1e39, 1e39))
        return r.choice("0 -0 (0/0) (1/0) (-1/0) 0.1 (1/3) 2147483647 2147483648 -2147483648 -2147483649 4294967295 4294967296 16777217 9007199254740992 9007199254740993 5e-324 1.7976931348623157e308 0.49999999999999994 0.5 1.5 2.5 -0.5 -2.5 1e15 1e-46 3.4028235677973366e38".split())

    def vector(self):
        return "vector.create(%s, %s, %s)" % (self.number(), self.number(), self.number())

    def program(self):
        r = self.r
        s = runtime.PRELUDE.replace("@SEED@", "1").replace("@FUEL@", "0") + HELPERS + "local fs, quiet = {}, {}\n"
        kinds = "u8 i8 u16 i16 u32 i32 f32 f64".split()
        ops = split(UNARY) + split(BINARY) * 2 + split(VECTOR) * 2 + split(BUFFER) * 3
        for k in range(r.choice([6, 12, 25])):
            e = r.choice(ops).replace("KIND", r.choice(kinds))
            if self.r.random() < 0.25:  # a constant, which the compiler or the code generator can compute with
                p = r.choice("NMVW")
                e = e.replace(p, "(%s)" % (self.number() if p in "NM" else self.vector())) if p in "NM" or r.random() < 0.5 else e
            c = r.random()
            types = [": number", ": number", ": vector", ": vector"] if c < 0.5 else ["", "", "", ""] if c < 0.8 else [r.choice([": number", ""]), "", r.choice([": vector", ""]), r.choice([": vector", ""])]
            use = r.choice(["return %s", "return %s", "return %s", "local x = %s return x", "local x, y = %s return x, y", "local x = N x = %s return x, N", "return (%s), M"]) % e
            s += "fs[%d] = function(i, N%s, M%s, V%s, W%s) %s end\n" % (k + 1, *types, use)
            if "sinh" in e or "cosh" in e:  # from the C library of the machine; only whether they stay the same counts
                s += "quiet[%d] = true\n" % (k + 1)
        s += "local values = {\n%s}\n" % "".join("{%s, %s, %s, %s},\n" % (self.number(), self.number(), self.vector(), self.vector()) for _ in range(r.choice([3, 6, 12])))
        n = r.choice([2, 5, 20, 120, 1200])
        s += "local first = {}\nfor i = 1, %d do\nfor k, f in fs do\nfor j, v in values do\nlocal x = if i == 1 or i == %d or i %% 97 == 0 then all(pcall(f, 1, v[1], v[2], v[3], v[4])) else (f and pcall(f, i, v[1], v[2], v[3], v[4]) and nil)\n" % (n, n)
        s += "if i == 1 then first[k * 100 + j] = x print(k, j, if quiet[k] then 0 else x) elseif x and x ~= first[k * 100 + j] then print(\"CHANGED\", i, k, j, first[k * 100 + j], x) end\nend end end\n"
        return s


def program(rng, size=None):
    return Numbers(rng).program().encode("utf-8")
