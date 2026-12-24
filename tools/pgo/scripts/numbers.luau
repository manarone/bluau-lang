-- Arithmetic: loops over floating-point numbers and integers, matrices, the math and bit32 libraries.
local check = 0

local function solve(n)
	local a, b = {}, {}
	for i = 1, n do
		local row = table.create(n, 0)
		for j = 1, n do
			row[j] = 1 / (i + j - 1) + (if i == j then n else 0)
		end
		a[i], b[i] = row, i
	end
	for k = 1, n do
		local pivot = a[k]
		for i = k + 1, n do
			local row = a[i]
			local f = row[k] / pivot[k]
			for j = k, n do
				row[j] -= f * pivot[j]
			end
			b[i] -= f * b[k]
		end
	end
	local x = table.create(n, 0)
	for i = n, 1, -1 do
		local s = b[i]
		for j = i + 1, n do
			s -= a[i][j] * x[j]
		end
		x[i] = s / a[i][i]
	end
	return x
end
for _ = 1, 6 do
	for _, v in solve(40) do
		check += v
	end
end

local function simpson(f, a, b, n)
	local h = (b - a) / n
	local s = f(a) + f(b)
	for i = 1, n - 1 do
		s += f(a + i * h) * (if i % 2 == 0 then 2 else 4)
	end
	return s * h / 3
end
check += simpson(function(x)
	return math.sin(x) * math.exp(-x) + math.sqrt(x)
end, 0, 10, 20000)

local function gcd(a, b)
	while b ~= 0 do
		a, b = b, a % b
	end
	return a
end
local primes = 0
for n = 2, 6000 do
	local prime = true
	local d = 2
	while d * d <= n do
		if n % d == 0 then
			prime = false
			break
		end
		d += 1
	end
	if prime then
		primes += 1
	end
	check += gcd(n, 360)
end
check += primes

for i = 1, 20000 do
	local x = i / 100
	check += math.floor(x) + math.ceil(x) - math.abs(-x) + math.min(x, 50) + math.max(x, 50) + math.clamp(x, 10, 20)
	check += x // 3 + x % 3 - x ^ 2 + math.round(x) + math.sign(x - 100)
	if i % 16 == 0 then
		check += math.atan2(x, 3) + math.log(x) + math.cos(x) + math.fmod(x, 7) + math.pow(x, 0.5)
	end
end

local h = 2166136261
for i = 1, 40000 do
	h = bit32.bxor(h, i % 256)
	h = bit32.band(h * 403, 0xffffffff)
	h = bit32.bor(bit32.lshift(h, 7), bit32.rshift(h, 25))
	h = bit32.bxor(bit32.lrotate(h, 3), bit32.bnot(i), bit32.extract(h, 4, 8))
end
check += h % 1000 + bit32.countlz(h) + bit32.countrz(h) + bit32.byteswap(h) % 7

math.randomseed(42)
for _ = 1, 5000 do
	check += math.random() + math.random(10) + math.random(5, 9)
end
print("numbers", math.floor(check))
