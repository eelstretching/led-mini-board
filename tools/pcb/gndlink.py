# kpy tools/pcb/gndlink.py IN.kicad_pcb OUT.kicad_pcb   (run on a poured board)
# Finds pieces of ground that the pours left cut off from the main ground (a decoupling cap whose
# via landed in a bottom-layer pocket boxed in by signal tracks, say), and maze-routes a ground track
# from each one to the nearest point of the main pour. Then refills.
import sys, math, heapq
src = open(__file__.replace('gndlink.py', 'finish.py')).read()
exec(src[:src.index("# ---- what's unconnected")])        # the board, grids and helpers of finish.py
exec(src[src.index("def rip(nets):"):src.index("# ---- copper rule violations")])

zs = [b.Zones()[i] for i in range(len(b.Zones())) if not b.Zones()[i].GetIsRuleArea()]


def ground_groups():
    """Union-find over ground pads, vias, tracks and pour pieces; returns (groups, main group)."""
    par = {}

    def f(a):
        while par.setdefault(a, a) != a:
            a = par[a]
        return a

    def u(a, c):
        par[f(a)] = f(c)
    pcs = []
    for z in zs:
        fl = z.GetFilledPolysList(z.GetLayer())
        for oi in range(fl.OutlineCount()):
            p = pcbnew.SHAPE_POLY_SET(); p.AddOutline(fl.Outline(oi))
            for h in range(fl.HoleCount(oi)):
                p.AddHole(fl.Hole(oi, h))
            pcs.append((z.GetLayer(), p, ('Z', z.GetLayer(), oi)))
    items = {}
    for fp in b.GetFootprints():
        for pd in fp.Pads():
            if pd.GetNetname() != 'GND':
                continue
            k = ('P', fp.GetReference(), pd.GetNumber()); f(k); items[k] = pd
            for L, p, kk in pcs:
                if pd.IsOnLayer(L) and p.Collide(pd.GetPosition(), int(min(pd.GetSize().x, pd.GetSize().y) / 2)):
                    u(k, kk)
    trk = []
    for i in range(len(b.Tracks())):
        t = b.Tracks()[i]
        if t.GetNetname() != 'GND':
            continue
        k = ('T', i); f(k); items[k] = t
        pts = [t.GetPosition()] if t.GetClass() == 'PCB_VIA' else [t.GetStart(), t.GetEnd()]
        lays = (F, B) if t.GetClass() == 'PCB_VIA' else (t.GetLayer(),)
        for L, p, kk in pcs:
            if L in lays and any(p.Contains(q) for q in pts):
                u(k, kk)
        trk.append((k, pts))
    for k, pd in list(items.items()):
        if k[0] == 'P':
            for kt, pts in trk:
                if any(pd.HitTest(q) for q in pts):
                    u(kt, k)
    for i, (k, pts) in enumerate(trk):
        for k2, pts2 in trk[i + 1:]:
            if any(abs(p.x - q.x) < 2000 and abs(p.y - q.y) < 2000 for p in pts for q in pts2):
                u(k, k2)
    groups = {}
    for k in list(par):
        groups.setdefault(f(k), []).append(k)
    gl = sorted(groups.values(), key=len, reverse=True)
    return gl, pcs, items


def main_masks(pcs, main):
    """Per layer: cells well inside the main ground pour."""
    out = []
    for L in (F, B):
        img = Image.new('L', (NX, NY), 0)
        d = ImageDraw.Draw(img)
        for LL, p, k in pcs:
            if LL == L and k in main:
                for oi in range(p.OutlineCount()):
                    o = p.Outline(oi)
                    d.polygon([((MM(o.CPoint(j).x) - X0) / G, (MM(o.CPoint(j).y) - Y0) / G) for j in range(o.PointCount())], fill=255)
                    for h in range(p.HoleCount(oi)):
                        hh = p.Hole(oi, h)
                        d.polygon([((MM(hh.CPoint(j).x) - X0) / G, (MM(hh.CPoint(j).y) - Y0) / G) for j in range(hh.PointCount())], fill=0)
        a = np.array(img) > 0
        for _ in range(int(0.3 / G)):          # erode: end well inside the pour
            a = a & np.roll(a, 1, 0) & np.roll(a, -1, 0) & np.roll(a, 1, 1) & np.roll(a, -1, 1)
        out.append(a)
    return out


def link(starts, goal, soft=False):
    """Route ground from any start to the goal mask. soft: signal tracks may be crossed at a cost,
    and the nets in the way are returned (to be ripped up and rerouted) instead of drawing."""
    w = 0.25
    labs, vlabs = [], []
    blk = obstacle_grid('GND', w / 2, soft, labs if soft else None)
    vblk = obstacle_grid('GND', VIA_D / 2, soft, vlabs if soft else None)
    vok = ~(vblk[0] | vblk[1])
    dist, prev, pq = {}, {}, []
    for x, y, lays in starts:
        gx, gy = g(x, y)
        for L in lays:
            blk[L][max(gy - 2, 0):gy + 3, max(gx - 2, 0):gx + 3] = False
            dist[(gx, gy, L)] = 0
            heapq.heappush(pq, (0, gx, gy, L))
    moves = [(1, 0, 10), (-1, 0, 10), (0, 1, 10), (0, -1, 10), (1, 1, 14), (1, -1, 14), (-1, 1, 14), (-1, -1, 14)]
    found = None
    while pq:
        dcur, x, y, L = heapq.heappop(pq)
        if dcur > dist[(x, y, L)]:
            continue
        if goal[L][y, x]:
            found = (x, y, L); break
        for dx, dy, c in moves:
            nx_, ny_ = x + dx, y + dy
            if 0 <= nx_ < NX and 0 <= ny_ < NY and not blk[L][ny_, nx_]:
                k = (nx_, ny_, L)
                c2 = c + (150 if soft and labs[L][0][ny_, nx_] else 0)
                if dcur + c2 < dist.get(k, 1 << 60):
                    dist[k] = dcur + c2; prev[k] = (x, y, L); heapq.heappush(pq, (dcur + c2, nx_, ny_, L))
        if vok[y, x] and not blk[1 - L][y, x]:
            k = (x, y, 1 - L)
            if dcur + 30 < dist.get(k, 1 << 60):
                dist[k] = dcur + 30; prev[k] = (x, y, L); heapq.heappush(pq, (dcur + 30, x, y, 1 - L))
    if not found:
        return False
    path = [found]
    while path[-1] in prev:
        path.append(prev[path[-1]])
    path.reverse()
    if soft:
        hit = set()
        for i, (x, y, L) in enumerate(path):
            if labs[L][0][y, x]:
                hit.add(labs[L][1][labs[L][0][y, x] - 1])
            if i and path[i - 1][2] != L:
                for VL in (0, 1):
                    if vlabs[VL][0][y, x]:
                        hit.add(vlabs[VL][1][vlabs[VL][0][y, x] - 1])
        return hit
    nc = b.FindNet('GND'); lay = {0: F, 1: B}

    def P(c):
        return pcbnew.VECTOR2I(FM(X0 + c[0] * G), FM(Y0 + c[1] * G))
    i = 0
    while i < len(path) - 1:
        if path[i + 1][2] != path[i][2]:
            v = pcbnew.PCB_VIA(b); v.SetPosition(P(path[i])); v.SetViaType(pcbnew.VIATYPE_THROUGH)
            v.SetLayerPair(F, B); v.SetWidth(F, FM(VIA_D)); v.SetDrill(FM(VIA_DRILL)); v.SetNet(nc); b.Add(v)
            add_item(v, 'GND', (F, B)); i += 1
            continue
        j = i + 1
        d0 = (path[j][0] - path[i][0], path[j][1] - path[i][1])
        while j + 1 < len(path) and path[j + 1][2] == path[i][2] and \
                (path[j + 1][0] - path[j][0], path[j + 1][1] - path[j][1]) == d0:
            j += 1
        t = pcbnew.PCB_TRACK(b); t.SetStart(P(path[i])); t.SetEnd(P(path[j])); t.SetWidth(FM(w))
        t.SetLayer(lay[path[i][2]]); t.SetNet(nc); b.Add(t); add_item(t, 'GND', (F, B))
        i = j
    return True


for rnd in range(4):
    gl, pcs, items = ground_groups()
    main, rest = gl[0], [grp for grp in gl[1:] if any(k[0] in 'PT' for k in grp)]
    if not rest:
        break
    goal = main_masks(pcs, set(main))
    for grp in rest:
        starts = []
        for k in grp:
            if k[0] == 'P':
                pd = items[k]; q = pd.GetPosition()
                starts.append((MM(q.x), MM(q.y), tuple(i for i, L in enumerate((F, B)) if pd.IsOnLayer(L))))
            elif k[0] == 'T' and items[k].GetClass() == 'PCB_VIA':
                q = items[k].GetPosition(); starts.append((MM(q.x), MM(q.y), (0, 1)))
        names = [('%s.%s' % (k[1], k[2])) for k in grp if k[0] == 'P']
        ok = link(starts, goal) if starts else False
        if not ok and starts:
            hit = link(starts, goal, soft=True)
            if hit:
                print('   ripping up', ' '.join(sorted(hit)), 'to reach ground')
                rip(hit)
                ok = link(starts, goal)
        print('ground island', ' '.join(names) or '(vias only)', 'linked' if ok else 'NO PATH')
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(sys.argv[2], b, True)
