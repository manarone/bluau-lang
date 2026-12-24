-- Buffers and vectors: a small image filter, a checksum and particles.
local width, height = 160, 100
local image = buffer.create(width * height * 4)
for y = 0, height - 1 do
	for x = 0, width - 1 do
		buffer.writeu32(image, (y * width + x) * 4, (x * 5 + y * 3) % 256 * 65793)
	end
end
local check = 0
for _ = 1, 2 do
	local out = buffer.create(buffer.len(image))
	for y = 1, height - 2 do
		for x = 1, width - 2 do
			local at = (y * width + x) * 4
			local s = 0
			for c = 0, 2 do
				s = buffer.readu8(image, at + c - 4) + buffer.readu8(image, at + c + 4)
				s += buffer.readu8(image, at + c - width * 4) + buffer.readu8(image, at + c + width * 4)
				buffer.writeu8(out, at + c, s // 4)
			end
		end
	end
	buffer.copy(image, 0, out)
end
local a, b = 1, 0
for i = 0, buffer.len(image) - 1 do
	a = (a + buffer.readu8(image, i)) % 65521
	b = (b + a) % 65521
end
check += b * 65536 + a

local floats = buffer.create(8 * 2000)
for i = 0, 1999 do
	buffer.writef64(floats, i * 8, i / 3)
end
for _ = 1, 8 do
	for i = 1, 1999 do
		buffer.writef64(floats, i * 8, (buffer.readf64(floats, i * 8) + buffer.readf64(floats, i * 8 - 8)) / 2)
	end
end
check += math.floor(buffer.readf64(floats, 8 * 1999))
check += #buffer.tostring(buffer.fromstring("some text")) + buffer.readi16(image, 40) + buffer.readf32(image, 80) * 0

local particles = {}
for i = 1, 200 do
	particles[i] = { position = vector.create(i, i % 7, 0), velocity = vector.create(1, 0, i % 3) }
end
local center = vector.create(50, 0, 10)
for _ = 1, 80 do
	for _, p in particles do
		local d = center - p.position
		local len = vector.magnitude(d)
		if len > 0.5 then
			p.velocity += vector.normalize(d) * 0.1
		end
		p.velocity -= p.velocity * 0.01
		p.position += p.velocity * 0.5
	end
end
local sum = vector.zero
for _, p in particles do
	sum += vector.cross(p.position, p.velocity) + vector.abs(vector.floor(p.position))
	check += math.floor(vector.dot(p.position, p.velocity) + p.position.x + p.position.y + p.position.z)
end
print("buffers", check, math.floor(sum.x))
