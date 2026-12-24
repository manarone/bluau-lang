-- The kernel of n-body, on its own: see bound.c
local bodies = {
	{x=0,y=0,z=0,vx=0,vy=0,vz=0,mass=39.478},{x=4.84,y=-1.16,z=-0.10,vx=0.6,vy=2.8,vz=-0.02,mass=0.0377},{x=8.34,y=4.12,z=-0.4,vx=-1.01,vy=1.8,vz=0.008,mass=0.0113},
	{x=12.89,y=-15.11,z=-0.22,vx=1.08,vy=0.87,vz=-0.01,mass=0.0017},{x=15.38,y=-25.9,z=0.179,vx=0.98,vy=0.59,vz=-0.034,mass=0.002}}
local function advance(bodies, nbody, dt)
	for i = 1, nbody do
		local bi = bodies[i]
		local bix, biy, biz, bimass = bi.x, bi.y, bi.z, bi.mass
		local bivx, bivy, bivz = bi.vx, bi.vy, bi.vz
		for j = i + 1, nbody do
			local bj = bodies[j]
			local dx, dy, dz = bix - bj.x, biy - bj.y, biz - bj.z
			local distance = math.sqrt(dx*dx + dy*dy + dz*dz)
			local mag = dt / (distance * distance * distance)
			local bim, bjm = bimass*mag, bj.mass*mag
			bivx = bivx - (dx * bjm)
			bivy = bivy - (dy * bjm)
			bivz = bivz - (dz * bjm)
			bj.vx = bj.vx + (dx * bim)
			bj.vy = bj.vy + (dy * bim)
			bj.vz = bj.vz + (dz * bim)
		end
		bi.vx = bivx
		bi.vy = bivy
		bi.vz = bivz
	end
	for i = 1, nbody do
		local bi = bodies[i]
		bi.x = bi.x + (dt * bi.vx)
		bi.y = bi.y + (dt * bi.vy)
		bi.z = bi.z + (dt * bi.vz)
	end
end
for r = 1, 1000000 do advance(bodies, 5, 0.01) end
print(string.format("%.9f", bodies[2].x))
