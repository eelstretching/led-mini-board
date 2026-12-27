# Hand-planned copper, exec'd by build_pcb.py after placement.py:
# VIN from the jack to the PTCs, each PTC to its header, ground vias next to every SMD ground pad.

# ---- VIN: jack centre pin -> C1 -> (top) D1 TVS, (bottom layer trunk) -> rail under the PTCs
jx, jy = pad('J1', 1)
c1x, c1y = pad('C1', 1)
seg('/VIN', F, 2.0, (jx, jy), (c1x, jy + 1.2), (c1x, c1y))
d1x, d1y = pad('D1', 1)
TRUNK_X, TRUNK_Y0, TRUNK_W = c1x, c1y + 3.0, 2.5
seg('/VIN', F, 1.5, (c1x, c1y), (c1x, TRUNK_Y0 - 0.7), (d1x, TRUNK_Y0 - 0.7), (d1x, d1y))
seg('/VIN', F, 2.0, (c1x, c1y), (c1x, TRUNK_Y0 + 0.4))
for dx in (-0.6, 0.6):
    for dy in (-0.45, 0.45):
        via('/VIN', c1x + dx, TRUNK_Y0 + dy)
seg('/VIN', B, TRUNK_W, (TRUNK_X, TRUNK_Y0 - 0.45), (TRUNK_X, RAIL_Y))

# the rail, on the bottom layer right under the PTC bodies
xs = [pad('F%d' % (k + 1), 1)[0] for k in range(4)]
RAIL_X0, RAIL_X1 = xs[0] + 1.52, xs[-1] + 1.52
seg('/VIN', B, RAIL_W, (RAIL_X0, RAIL_Y), (RAIL_X1, RAIL_Y))
VIA_DX = 1.52                       # via column just right of each PTC's input pad
for k in range(4):
    f = 'F%d' % (k + 1)
    px, py = pad(f, 1)
    for dy in (-1.4, 0.0, 1.4):
        via('/VIN', px + VIA_DX, py + dy)
        seg('/VIN', F, 0.8, (px, py + dy), (px + VIA_DX, py + dy))
    # PTC output straight down onto the header's pin 1
    ox, oy = pad(f, 2)
    hx, hy = pad('J%d' % (k + 3), 1)
    seg(pinnet[('J%d' % (k + 3), '1')], F, 1.8, (ox, oy + 1.5), (hx, hy - 1.0))

# D2 (VIN -> VLOG) sits in the F2/F3 gap: its VIN pad drops straight onto the rail
dx_, dy_ = pad('D2', 2)
via('/VIN', dx_, RAIL_Y - 0.6)
seg('/VIN', F, 0.6, (dx_, dy_), (dx_, RAIL_Y - 0.6))
# C2 (VIN 10u) in the F3/F4 gap: VIN to F3's via column, ground up past the rail's edge
cx_, cy_ = pad('C2', 1)
f3x, f3y = pad('F3', 1)
seg('/VIN', F, 0.6, (cx_, cy_), (f3x + VIA_DX, f3y + 1.4))
gx_, gy_ = pad('C2', 2)
via('GND', gx_, RAIL_Y - RAIL_W / 2 - 0.75)
seg('GND', F, 0.6, (gx_, gy_), (gx_, RAIL_Y - RAIL_W / 2 - 0.75))

# R1 (VIN sense, 100k) taps the trunk with a thin bottom-layer track
r1x, r1y = pad('R1', 1)
seg('/VIN', F, 0.3, (r1x, r1y), (r1x, r1y + 1.0))
via('/VIN', r1x, r1y + 1.0)
seg('/VIN', B, 0.3, (r1x, r1y + 1.0), (TRUNK_X - TRUNK_W / 2 + 0.3, r1y + 1.0))

# keep-outs the via placer and the router must respect (bottom-layer VIN copper)
VIN_B = [(TRUNK_X - TRUNK_W / 2, TRUNK_Y0 - 0.5, TRUNK_X + TRUNK_W / 2, RAIL_Y),
         (RAIL_X0, RAIL_Y - RAIL_W / 2, RAIL_X1, RAIL_Y + RAIL_W / 2)]

# ---- RP2350 exposed pad: five vias, and pin 47 (VREG ground) tied straight to it
ex, ey = pad('U1', 61)
for vx, vy in ((0, 0), (-0.9, -0.9), (0.9, -0.9), (-0.9, 0.9), (0.9, 0.9)):
    via('GND', ex + vx, ey + vy, 0.5, 0.3)
p47 = pad('U1', 47)
seg('GND', F, 0.2, p47, (p47[0] + 0.7, p47[1]), (ex - 1.2, ey - 1.2))

# USB-C: the two VBUS pin pairs (A4/B9, A9/B4) tied on the bottom layer just behind the pads
va, vb = pad('J2', 'A9'), pad('J2', 'A4')
for x, y in (va, vb):
    via('/VBUS', x, y + 1.05)
seg('/VBUS', B, 0.4, (va[0], va[1] + 1.05), (vb[0], vb[1] + 1.05))

# buck output: C7 and C6 3.3 V pads side by side, tied directly
seg('+3V3', F, 0.5, pad('C7', 1), pad('C6', 1))

