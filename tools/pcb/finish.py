# kpy tools/pcb/finish.py IN.kicad_pcb DRC.rpt OUT.kicad_pcb
# Finishes what the autorouter left: a small two-layer maze router (A* on a 0.05 mm grid) that
# connects each unconnected pair DRC reports, around everything already on the board.
import sys, re, math, heapq
import numpy as np
from PIL import Image, ImageDraw
import pcbnew

b = pcbnew.LoadBoard(sys.argv[1])
MM, FM = pcbnew.ToMM, pcbnew.FromMM
F, B = pcbnew.F_Cu, pcbnew.B_Cu
DEBUG = False
G = 0.05                                    # grid, mm
e = b.GetBoardEdgesBoundingBox()
X0, Y0 = MM(e.GetLeft()), MM(e.GetTop())
NX, NY = int(MM(e.GetWidth()) / G) + 1, int(MM(e.GetHeight()) / G) + 1
CLR = {'/VIN': 0.3}
TRACK_W = {'+3V3': 0.2, '/+1V1': 0.2, '/VBUS': 0.3}
VIA_D, VIA_DRILL = 0.6, 0.3


def cls_clear(net):
    """Clearance of the net's class (led-mini-board.kicad_pro net classes)."""
    if net == '/VIN' or (net.startswith('Net-(J') and net.endswith('Pin_1)')):
        return 0.3
    if net in ('/VLOG', '/VBUS', '/+5V_SHIFT', 'Net-(U2-SW)'):
        return 0.15
    return 0.127


def g(x, y):
    return int(round((x - X0) / G)), int(round((y - Y0) / G))


# ---- every copper shape on each layer, as polygons with their net
shapes = {F: [], B: []}           # layer -> [(net, [(x, y), ...])]
holes = []


def add_item(item, net, layers):
    for L in layers:
        if item.IsOnLayer(L):
            shapes[L].append((net, item))


def outline(item, L, grow):
    """The item's copper on layer L grown by `grow` mm (KiCad does the exact Minkowski sum)."""
    ps = pcbnew.SHAPE_POLY_SET()
    item.TransformShapeToPolygon(ps, L, FM(grow), FM(0.005), pcbnew.ERROR_OUTSIDE)
    out = []
    for i in range(ps.OutlineCount()):
        o = ps.Outline(i)
        out.append([((MM(o.CPoint(j).x) - X0) / G, (MM(o.CPoint(j).y) - Y0) / G) for j in range(o.PointCount())])
    return out


for fp in b.GetFootprints():
    for p in fp.Pads():
        add_item(p, p.GetNetname(), (F, B))
        if p.GetDrillSize().x > 0:
            q = p.GetPosition()
            holes.append((MM(q.x), MM(q.y), MM(p.GetDrillSize().x) / 2))
for i in range(len(b.Tracks())):
    t = b.Tracks()[i]
    add_item(t, t.GetNetname(), (F, B))
u4 = b.FindFootprintByReference('U4').GetPosition()
ANT = (MM(u4.x) - 7.25, Y0, MM(u4.x) + 7.25, MM(u4.y) - 3.3 + 0.5)


POWER = {'/VIN', 'GND', '/VLOG', '/VBUS', '/+5V_SHIFT', 'Net-(U2-SW)', '+3V3', '/+1V1', '/VREG_LX'}
KEEP = set()          # nets routed in this pass: never ripped up again


def gkey(item):
    """A ground stub or via made by gndvias/pours, named by its geometry."""
    if item.GetClass() == 'PCB_VIA':
        q = item.GetPosition()
        return 'GND@v%d,%d' % (q.x, q.y)
    a, c = item.GetStart(), item.GetEnd()
    return 'GND@t%d,%d,%d,%d' % (a.x, a.y, c.x, c.y)


def ground_spare(item):
    """Ground vias (0.6 mm) and 0.3 mm top-layer stubs can move: gndvias puts them back."""
    if item.GetClass() == 'PCB_VIA':
        return abs(MM(pcbnew.Cast_to_PCB_VIA(item).GetWidth(F)) - 0.6) < 0.01
    return item.GetClass() == 'PCB_TRACK' and item.GetLayer() == F and abs(MM(item.GetWidth()) - 0.3) < 0.01


def rkey(n, item):
    return gkey(item) if n == 'GND' else n


def rippable(n, item):
    if n == 'GND':
        return ground_spare(item)
    return item.GetClass() in ('PCB_TRACK', 'PCB_VIA', 'PCB_ARC') and n not in POWER and \
        not n.startswith('Net-(J') and n not in KEEP


def obstacle_grid(net, inflate_extra, soft=False, label=None):
    """Boolean [layer][y][x] grid: cells where a track centre (or via centre) may NOT go.
    soft: leave out other signal nets' tracks and vias (they can be ripped up).
    label: list to fill with per-layer arrays naming which rippable net covers each cell."""
    out = []
    names = sorted({rkey(n, it) for L in (F, B) for n, it in shapes[L] if n != net and rippable(n, it)})
    for L in (F, B):
        img = Image.new('L', (NX, NY), 0)
        d = ImageDraw.Draw(img)
        lab = Image.new('I', (NX, NY), 0) if label is not None else None
        dl = ImageDraw.Draw(lab) if lab is not None else None
        for n, item in shapes[L]:
            if n == net:
                continue
            if soft and rippable(n, item):
                if dl is not None:
                    r = max(cls_clear(n), cls_clear(net)) + inflate_extra + 0.03
                    for gp in outline(item, L, r):
                        if len(gp) > 2:
                            dl.polygon(gp, fill=names.index(rkey(n, item)) + 1)
                continue
            r = max(cls_clear(n) if n else 0.127, cls_clear(net)) + inflate_extra + 0.05   # + grid margin
            for gp in outline(item, L, r):
                if len(gp) > 2:
                    d.polygon(gp, fill=255, outline=255)
        for zi in range(len(b.Zones())):          # keep-out areas (no tracks on this layer)
            z = b.Zones()[zi]
            if z.GetIsRuleArea() and z.GetDoNotAllowTracks() and z.IsOnLayer(L) and net != 'GND':
                o = z.Outline().Outline(0)
                d.polygon([((MM(o.CPoint(j).x) - X0) / G, (MM(o.CPoint(j).y) - Y0) / G)
                           for j in range(o.PointCount())], fill=255)
        for i in range(len(b.Tracks())):          # via drills: 0.25 mm copper-to-hole, and
            t = b.Tracks()[i]                      # hole-to-hole even within our own net
            if t.GetClass() == 'PCB_VIA':
                q = t.GetPosition()
                own_via = inflate_extra >= VIA_D / 2 - 1e-6
                if t.GetNetname() == net and not own_via:
                    continue
                rr = (VIA_DRILL / 2 + (0.3 + VIA_DRILL / 2 if own_via else 0.25 + inflate_extra) + 0.03) / G
                cx, cy = (MM(q.x) - X0) / G, (MM(q.y) - Y0) / G
                d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=255)
        for hx, hy, hr in holes:
            rr = (hr + 0.25 + inflate_extra) / G
            cx, cy = (hx - X0) / G, (hy - Y0) / G
            d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=255)
        a = np.array(img) > 0
        m = int((0.3 + inflate_extra) / G) + 1          # board edge
        a[:m, :] = a[-m:, :] = True
        a[:, :m] = a[:, -m:] = True
        ax0, ay0 = g(ANT[0], ANT[1]); ax1, ay1 = g(ANT[2], ANT[3])
        a[max(ay0, 0):ay1 + 1, max(ax0, 0):ax1 + 1] = True
        out.append(a)
        if label is not None:
            label.append((np.array(lab), names))
    return out


def route(net, start, goal, w=None, soft=False):
    """A* from start to goal. soft: other signals' tracks may be crossed at a cost; returns the
    set of nets in the way instead of drawing anything."""
    w = w or TRACK_W.get(net, 0.127)
    labs, vlabs = [], []
    blk = obstacle_grid(net, w / 2, soft, labs if soft else None)
    vblk = obstacle_grid(net, VIA_D / 2, soft, vlabs if soft else None)
    vok = ~(vblk[0] | vblk[1])
    (sx, sy, sl), (tx, ty, tl) = start, goal
    sx, sy = g(sx, sy); tx, ty = g(tx, ty)
    # the endpoints sit on our own copper; if rasterising closed them in, open a cell or two
    for (cx, cy, lays) in ((sx, sy, sl), (tx, ty, tl)):
        rr = 2
        for L in (0, 1):
            if L in lays and blk[L][cy, cx]:
                blk[L][max(cy - rr, 0):cy + rr + 1, max(cx - rr, 0):cx + rr + 1] = False
    VIA_COST = int(1.5 / G)
    moves = [(1, 0, 10), (-1, 0, 10), (0, 1, 10), (0, -1, 10), (1, 1, 14), (1, -1, 14), (-1, 1, 14), (-1, -1, 14)]
    dist = {}
    prev = {}
    pq = []
    for L in sl:
        if not blk[L][sy, sx]:
            dist[(sx, sy, L)] = 0
            heapq.heappush(pq, (0, sx, sy, L))
    h = lambda x, y: 10 * max(abs(x - tx), abs(y - ty)) + 4 * min(abs(x - tx), abs(y - ty))
    found = None
    n = 0
    while pq:
        f, x, y, L = heapq.heappop(pq)
        dcur = dist[(x, y, L)]
        if f - h(x, y) > dcur:
            continue
        if (x, y) == (tx, ty) and L in tl:
            found = (x, y, L)
            break
        n += 1
        if n > 3000000:
            break
        for dx, dy, c in moves:
            nx_, ny_ = x + dx, y + dy
            if 0 <= nx_ < NX and 0 <= ny_ < NY and not blk[L][ny_, nx_]:
                k = (nx_, ny_, L)
                nd = dcur + c + (80 if soft and labs[L][0][ny_, nx_] else 0)
                if nd < dist.get(k, 1 << 60):
                    dist[k] = nd; prev[k] = (x, y, L)
                    heapq.heappush(pq, (nd + h(nx_, ny_), nx_, ny_, L))
        if vok[y, x]:
            k = (x, y, 1 - L)
            nd = dcur + VIA_COST + (400 if soft and (vlabs[0][0][y, x] or vlabs[1][0][y, x]) else 0)
            if not blk[1 - L][y, x] and nd < dist.get(k, 1 << 60):
                dist[k] = nd; prev[k] = (x, y, L)
                heapq.heappush(pq, (nd + h(x, y), x, y, 1 - L))
    if not found:
        print('   explored', n, 'start blocked', [bool(blk[L][sy, sx]) for L in (0, 1)],
              'goal blocked', [bool(blk[L][ty, tx]) for L in (0, 1)])
        if DEBUG:
            im = np.zeros((NY, NX, 3), np.uint8)
            im[blk[0]] = (200, 0, 0); im[blk[1] & ~blk[0]] = (0, 0, 200)
            for (x, y, L) in dist:
                im[y, x] = (0, 255, 0)
            Image.fromarray(im).save('/home/user/tmp/pcb/dbg_%s.png' % net.strip('/').replace('+', 'p'))
        return False
    path = [found]
    while path[-1] in prev:
        path.append(prev[path[-1]])
    path.reverse()
    if soft:
        hit = set()
        for i, (x, y, L) in enumerate(path):
            v = labs[L][0][y, x]
            if v:
                hit.add(labs[L][1][v - 1])
            if i and path[i - 1][2] != L:            # a via here
                for VL in (0, 1):
                    v = vlabs[VL][0][y, x]
                    if v:
                        hit.add(vlabs[VL][1][v - 1])
        return hit
    # emit: straight runs as tracks, layer changes as vias
    nc = b.FindNet(net)
    lay = {0: F, 1: B}

    def P(c):
        return pcbnew.VECTOR2I(FM(X0 + c[0] * G), FM(Y0 + c[1] * G))
    i = 0
    while i < len(path) - 1:
        if path[i + 1][2] != path[i][2]:
            v = pcbnew.PCB_VIA(b); v.SetPosition(P(path[i])); v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(F, B); v.SetWidth(F, FM(VIA_D)); v.SetDrill(FM(VIA_DRILL)); v.SetNet(nc)
            b.Add(v); add_item(v, net, (F, B)); i += 1
            continue
        j = i + 1
        d0 = (path[j][0] - path[i][0], path[j][1] - path[i][1])
        while j + 1 < len(path) and path[j + 1][2] == path[i][2] and \
                (path[j + 1][0] - path[j][0], path[j + 1][1] - path[j][1]) == d0:
            j += 1
        t = pcbnew.PCB_TRACK(b); t.SetStart(P(path[i])); t.SetEnd(P(path[j])); t.SetWidth(FM(w))
        t.SetLayer(lay[path[i][2]]); t.SetNet(nc); b.Add(t)
        add_item(t, net, (F, B))
        i = j
    return True


# ---- what's unconnected (skip ground: the pours and the via pass handle it)
rpt = open(sys.argv[2]).read().split('\n')
todo = []
for i, l in enumerate(rpt):
    if not l.startswith('[unconnected_items]'):
        continue
    items = re.findall(r'@\(([\d.]+) mm, ([\d.]+) mm\): (.*)', '\n'.join(rpt[i + 1:i + 4]))
    if len(items) != 2 or any('Zone' in it[2] for it in items):
        continue
    net = re.search(r'\[([^\]]+)\]', items[0][2]).group(1)
    if net == 'GND':
        continue
    ends = []
    for x, y, desc in items:
        lays = (0, 1) if 'PTH' in desc or 'Via' in desc else ((0,) if 'F.Cu' in desc else (1,))
        ends.append((float(x), float(y), lays))
    todo.append((net, ends[0], ends[1]))

def rip(nets):
    """Delete every track and via of these nets (the next pass routes them again)."""
    gone = lambda n, it: it.GetClass() != 'PAD' and (n in nets or (n == 'GND' and gkey(it) in nets))
    for L in (F, B):          # forget them first: the objects die with b.Delete
        shapes[L][:] = [(n, it) for n, it in shapes[L] if not gone(n, it)]
    for i in reversed(range(len(b.Tracks()))):
        t = b.Tracks()[i]
        if gone(t.GetNetname(), t):
            b.Delete(t)


# ---- copper rule violations left by an earlier pass: rip the signal net (rerouted below) or drop
# the ground via (gndvias puts one back somewhere legal)
bad_nets, bad_vias = set(), []
for i, l in enumerate(rpt):
    if not re.match(r'\[(clearance|hole_clearance|hole_to_hole|shorting_items|tracks_crossing)\]', l):
        continue
    items = re.findall(r'@\(([\d.]+) mm, ([\d.]+) mm\): (.*)', '\n'.join(rpt[i + 1:i + 4]))
    for x, y, desc in items:
        m = re.search(r'\[([^\]]+)\]', desc)
        if not m:
            continue
        n = m.group(1)
        if n == 'GND' and desc.startswith('Via'):
            bad_vias.append((float(x), float(y)))
        elif n not in POWER and not n.startswith('Net-(J') and ('Track' in desc or 'Via' in desc):
            bad_nets.add(n)
for vx, vy in bad_vias:
    for i in reversed(range(len(b.Tracks()))):
        t = b.Tracks()[i]
        if t.GetNetname() == 'GND' and ground_spare(t) and t.GetClass() == 'PCB_VIA' and \
                abs(MM(t.GetPosition().x) - vx) < 0.01 and abs(MM(t.GetPosition().y) - vy) < 0.01:
            k = gkey(t)
            stubs = [gkey(b.Tracks()[j]) for j in range(len(b.Tracks()))
                     if b.Tracks()[j].GetClass() == 'PCB_TRACK' and b.Tracks()[j].GetNetname() == 'GND'
                     and ground_spare(b.Tracks()[j]) and b.Tracks()[j].GetEnd() == t.GetPosition()]
            rip({k, *stubs})
            print('   dropped ground via at %.2f,%.2f' % (vx, vy))
            break
if bad_nets:
    print('   ripping up', ' '.join(sorted(bad_nets)), '(rule violations)')
    rip(bad_nets)
    for n in sorted(bad_nets):
        pts = []
        for fp in b.GetFootprints():
            for p in fp.Pads():
                if p.GetNetname() == n:
                    q = p.GetPosition()
                    pts.append((MM(q.x), MM(q.y), (0, 1) if p.GetDrillSize().x > 0 else (0,)))
        for j in range(1, len(pts)):
            todo.append((n, pts[j], min(pts[:j], key=lambda q: math.hypot(q[0] - pts[j][0], q[1] - pts[j][1]))))

ok = 0
for net, a, c in todo:
    KEEP.add(net)
    r = route(net, a, c)
    if not r and TRACK_W.get(net, 0.127) > 0.127:
        r = route(net, a, c, 0.127)          # a thin last-resort hop
    if not r:
        hit = route(net, a, c, 0.127, soft=True)
        if hit:
            print('   ripping up', ' '.join(sorted(hit)), 'for', net)
            rip(hit)
            r = route(net, a, c, 0.127)
    print('%-14s %s' % (net, 'routed' if r else 'NO PATH'))
    ok += bool(r)
pcbnew.SaveBoard(sys.argv[3], b, True)
print('finished %d of %d' % (ok, len(todo)))
