# kpy tools/pcb/gndvias.py IN.kicad_pcb OUT.kicad_pcb
# Run after autorouting: drop a ground via (with a short stub) next to every SMD ground pad, into
# whatever room the routed signals left, so each pad reaches the bottom-layer ground pour directly.
import sys, math, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
MM, FM = pcbnew.ToMM, pcbnew.FromMM
F = pcbnew.F_Cu
GND = b.FindNet('GND')
CLR, VR, STUB = 0.2, 0.3, 0.3          # clearance to other nets, via radius, stub width
edge = b.GetBoardEdgesBoundingBox()
EX0, EY0, EX1, EY1 = MM(edge.GetLeft()), MM(edge.GetTop()), MM(edge.GetRight()), MM(edge.GetBottom())

pads = []      # (x0, y0, x1, y1, net, ref, num, layers-front?, layers-back?)
for fp in b.GetFootprints():
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        pads.append((MM(bb.GetLeft()), MM(bb.GetTop()), MM(bb.GetRight()), MM(bb.GetBottom()),
                     p.GetNetname(), fp.GetReference(), p.GetNumber(), p.IsOnLayer(F), p.IsOnLayer(pcbnew.B_Cu)))
tracks, vias = [], []
for i in range(len(b.Tracks())):
    t = b.Tracks()[i]
    if t.GetClass() == 'PCB_VIA':
        v = pcbnew.Cast_to_PCB_VIA(t)
        vias.append((MM(v.GetPosition().x), MM(v.GetPosition().y), MM(v.GetWidth(F)) / 2, v.GetNetname()))
    else:
        tracks.append((MM(t.GetStart().x), MM(t.GetStart().y), MM(t.GetEnd().x), MM(t.GetEnd().y),
                       MM(t.GetWidth()) / 2, t.GetLayer(), t.GetNetname()))
u4 = b.FindFootprintByReference('U4').GetPosition()
ANT = (MM(u4.x) - 7.25, EY0, MM(u4.x) + 7.25, MM(u4.y) - 3.3 + 0.5)    # RM2 antenna keep-out
holes = [(MM(f.GetPosition().x), MM(f.GetPosition().y)) for f in b.GetFootprints()
         if f.GetReference().startswith('H')]


# older ground stubs that start exactly on a pad's bounding-box corner can miss rounded copper:
# pull such ends a little inside the pad
for i in range(len(b.Tracks())):
    t = b.Tracks()[i]
    if t.GetClass() != 'PCB_TRACK' or t.GetNetname() != 'GND':
        continue
    for get, put in ((t.GetStart, t.SetStart), (t.GetEnd, t.SetEnd)):
        q = get(); x, y = MM(q.x), MM(q.y)
        for x0, y0, x1, y1, net, ref, num, onf, onb in pads:
            if net == 'GND' and onf and x0 - 0.01 <= x <= x1 + 0.01 and y0 - 0.01 <= y <= y1 + 0.01:
                ix, iy = min(0.15, (x1 - x0) / 4), min(0.15, (y1 - y0) / 4)
                nx, ny = min(max(x, x0 + ix), x1 - ix), min(max(y, y0 + iy), y1 - iy)
                if (nx, ny) != (x, y):
                    put(pcbnew.VECTOR2I(FM(nx), FM(ny)))
                break


def dseg(px, py, x0, y0, x1, y1):
    dx, dy = x1 - x0, y1 - y0
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - x0) * dx + (py - y0) * dy) / L))
    return math.hypot(px - (x0 + t * dx), py - (y0 + t * dy))


def drect(px, py, x0, y0, x1, y1):
    return math.hypot(max(x0 - px, 0, px - x1), max(y0 - py, 0, py - y1))


def samples(a, c, step=0.05):
    n = max(1, int(math.hypot(c[0] - a[0], c[1] - a[1]) / step))
    return [(a[0] + (c[0] - a[0]) * k / n, a[1] + (c[1] - a[1]) * k / n) for k in range(n + 1)]


VINC = {'/VIN'} | {n for n in b.GetNetsByName().keys() if str(n).startswith('Net-(J') and str(n).endswith('Pin_1)')}
VINC = {str(n) for n in VINC}


def gap(net):
    return 0.3 if net in VINC else CLR


def clear(x, y, r, front_only, own):
    """Is a disc of radius r at (x, y) clear of every other-net item? (front_only: a front-layer stub)"""
    for x0, y0, x1, y1, net, ref, num, onf, onb in pads:
        if (ref, num) == own or net == 'GND':
            continue
        if front_only and not onf:
            continue
        if drect(x, y, x0, y0, x1, y1) < r + gap(net):
            return False
    for x0, y0, x1, y1, hw, layer, net in tracks:
        if net == 'GND' or (front_only and layer != F):
            continue
        if dseg(x, y, x0, y0, x1, y1) < r + hw + gap(net):
            return False
    for vx, vy, vr, net in vias:
        if math.hypot(x - vx, y - vy) < r + vr + (0.1 if net == 'GND' else gap(net)):
            if net != 'GND' or not front_only:
                return False
    return True


def via_ok(x, y, own):
    if x < EX0 + VR + 0.5 or y < EY0 + VR + 0.5 or x > EX1 - VR - 0.5 or y > EY1 - VR - 0.5:
        return False
    if ANT[0] - VR <= x <= ANT[2] + VR and y <= ANT[3] + VR:
        return False
    if any(math.hypot(x - hx, y - hy) < 3.0 + VR for hx, hy in holes):
        return False
    # own pad: the via may not sit on it (no via-in-pad)
    for x0, y0, x1, y1, net, ref, num, onf, onb in pads:
        if net == 'GND' and drect(x, y, x0, y0, x1, y1) < VR + 0.1:
            return False
    return clear(x, y, VR, False, own)


def stub_ok(a, c, own):
    return all(clear(x, y, STUB / 2, True, own) for x, y in samples(a, c))


added = missing = 0
SKIP = {('U1', '61'), ('U1', '47'), ('C2', '2')}
for x0, y0, x1, y1, net, ref, num, onf, onb in sorted(pads, key=lambda p: (p[5], p[6])):
    if net != 'GND' or (ref, num) in SKIP:
        continue
    fp = b.FindFootprintByReference(ref)
    pad = [p for p in fp.Pads() if p.GetNumber() == num][0]
    if pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
        continue
    # already has a ground via touching it (e.g. the exposed-pad vias)?
    if any(drect(vx, vy, x0, y0, x1, y1) < vr for vx, vy, vr, n in vias if n == 'GND'):
        continue
    # or a ground stub from an earlier run?
    if any(n == 'GND' and l == F and (drect(ax, ay, x0, y0, x1, y1) < 0.01 or drect(bx, by, x0, y0, x1, y1) < 0.01)
           for ax, ay, bx, by, hw, l, n in tracks):
        continue
    cx, cy, hx, hy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    best = None
    for ring in (0.45, 0.6, 0.8, 1.0, 1.3, 1.7, 2.2):
        for k in range(36):
            a = k * math.pi / 18
            vx = cx + math.cos(a) * (hx + ring)
            vy = cy + math.sin(a) * (hy + ring)
            if not via_ok(vx, vy, (ref, num)):
                continue
            # start a little inside the pad (rounded corners: a bare corner point can miss the copper)
            ix, iy = min(0.15, hx / 2), min(0.15, hy / 2)
            sx, sy = min(max(vx, x0 + ix), x1 - ix), min(max(vy, y0 + iy), y1 - iy)
            if not stub_ok((sx, sy), (vx, vy), (ref, num)):
                continue
            d = math.hypot(vx - sx, vy - sy)
            if best is None or d < best[0]:
                best = (d, vx, vy, sx, sy)
        if best:
            break
    if not best:
        print('no room for a ground via next to %s pad %s' % (ref, num))
        missing += 1
        continue
    _, vx, vy, sx, sy = [round(v, 3) for v in best]
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(pcbnew.VECTOR2I(FM(vx), FM(vy)))
    v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(F, pcbnew.B_Cu)
    v.SetWidth(F, FM(0.6)); v.SetDrill(FM(0.3)); v.SetNet(GND)
    b.Add(v)
    vias.append((vx, vy, VR, 'GND'))
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(pcbnew.VECTOR2I(FM(sx), FM(sy))); t.SetEnd(pcbnew.VECTOR2I(FM(vx), FM(vy)))
    t.SetWidth(FM(STUB)); t.SetLayer(F); t.SetNet(GND)
    b.Add(t)
    tracks.append((sx, sy, vx, vy, STUB / 2, F, 'GND'))
    added += 1
pcbnew.SaveBoard(sys.argv[2], b, True)
print('ground vias added %d, no room %d' % (added, missing))
