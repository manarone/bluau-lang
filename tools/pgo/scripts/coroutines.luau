-- Coroutines, errors and protected calls.
local function range(n)
	return coroutine.wrap(function()
		for i = 1, n do
			coroutine.yield(i, i * 2)
		end
	end)
end

local function permutations(items)
	local function permute(n)
		if n == 0 then
			coroutine.yield(items)
		else
			for i = 1, n do
				items[n], items[i] = items[i], items[n]
				permute(n - 1)
				items[n], items[i] = items[i], items[n]
			end
		end
	end
	return coroutine.wrap(function()
		permute(#items)
	end)
end

local check = 0
for i = 1, 40 do
	for a, b in range(100) do
		check += b - a + i
	end
end
for p in permutations({ 1, 2, 3, 4, 5, 6 }) do
	check += p[1] * 10 + p[6]
end

-- a scheduler
local ready, done = {}, 0
for i = 1, 100 do
	table.insert(ready, coroutine.create(function(start)
		local acc = start
		for _ = 1, i % 20 + 5 do
			acc += coroutine.yield(acc)
		end
		done += 1
		return acc
	end))
end
while #ready > 0 do
	local rest = {}
	for i, co in ready do
		local ok, value = coroutine.resume(co, i)
		assert(ok)
		check += value
		if coroutine.status(co) ~= "dead" then
			rest[#rest + 1] = co
		end
	end
	ready = rest
end

local function risky(n)
	if n % 4 == 0 then
		error("plain " .. n)
	elseif n % 4 == 1 then
		error({ code = n })
	elseif n % 4 == 2 then
		local t: any = nil
		return t.field
	end
	return n
end
for i = 1, 3000 do
	local ok, err = pcall(risky, i)
	if ok then
		check += err
	elseif type(err) == "table" then
		check += err.code
	else
		check += #err
	end
	if i % 10 == 0 then
		local _, message = xpcall(risky, function(e)
			return typeof(e) .. #debug.traceback()
		end, i)
		check += #tostring(message)
	end
end
print("coroutines", check, done)
