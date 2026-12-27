# kpy tools/pcb/pours.py IN.kicad_pcb OUT.kicad_pcb : ground pours on both layers, filled.
import sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
for i in reversed(range(len(b.Zones()))):
    z = b.Zones()[i]
    if not z.GetIsRuleArea():
        b.Delete(z)
bb = b.GetBoardEdgesBoundingBox()
gnd = b.FindNet('GND')
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    z = pcbnew.ZONE(b)
    z.SetLayer(layer)
    z.SetNet(gnd)
    z.SetLocalClearance(pcbnew.FromMM(0.2))
    z.SetMinThickness(pcbnew.FromMM(0.15))
    z.SetThermalReliefGap(pcbnew.FromMM(0.3))
    z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.4))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.SetAssignedPriority(0)
    ol = z.Outline()
    ol.NewOutline()
    for x, y in ((bb.GetLeft(), bb.GetTop()), (bb.GetRight(), bb.GetTop()),
                 (bb.GetRight(), bb.GetBottom()), (bb.GetLeft(), bb.GetBottom())):
        ol.Append(x, y)
    b.Add(z)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())

# stitching vias: wherever both pours are solid for a via's width, every 2 mm, so no piece of
# either pour is left hanging
zf = [b.Zones()[i] for i in range(len(b.Zones())) if not b.Zones()[i].GetIsRuleArea()]
fills = [z.GetFilledPolysList(z.GetLayer()) for z in zf]
import math
R = pcbnew.FromMM(0.3 + 0.05)
STEP = pcbnew.FromMM(2.5)
drills = []
for fp in b.GetFootprints():
    for p in fp.Pads():
        if p.GetDrillSize().x > 0:
            drills.append((p.GetPosition().x, p.GetPosition().y))
for i in range(len(b.Tracks())):
    t = b.Tracks()[i]
    if t.GetClass() == 'PCB_VIA':
        drills.append((t.GetPosition().x, t.GetPosition().y))
GAP = pcbnew.FromMM(1.2)
added = 0
y = bb.GetTop() + STEP // 2
while y < bb.GetBottom():
    x = bb.GetLeft() + STEP // 2
    while x < bb.GetRight():
        ring = [pcbnew.VECTOR2I(int(x + R * math.cos(a * math.pi / 4)), int(y + R * math.sin(a * math.pi / 4)))
                for a in range(8)] + [pcbnew.VECTOR2I(int(x), int(y))]
        if all(math.hypot(x - dx, y - dy) > GAP for dx, dy in drills) and \
                all(all(f.Contains(p) for p in ring) for f in fills):
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(pcbnew.VECTOR2I(int(x), int(y)))
            v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            v.SetWidth(pcbnew.F_Cu, pcbnew.FromMM(0.6)); v.SetDrill(pcbnew.FromMM(0.3)); v.SetNet(gnd)
            b.Add(v)
            drills.append((x, y))
            added += 1
        x += STEP
    y += STEP
print('stitching vias', added)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())


# any piece of either pour that still has no via in it (it hangs off a single pad) gets one,
# wherever a via fits inside that piece and inside the other layer's pour
def via_pts():
    out = []
    for i in range(len(b.Tracks())):
        t = b.Tracks()[i]
        if t.GetClass() == 'PCB_VIA' and t.GetNetname() == 'GND':
            out.append(t.GetPosition())
    return out


def pieces(f):
    out = []
    for oi in range(f.OutlineCount()):
        piece = pcbnew.SHAPE_POLY_SET()
        piece.AddOutline(f.Outline(oi))
        for h in range(f.HoleCount(oi)):
            piece.AddHole(f.Hole(oi, h))
        out.append(piece)
    return out


extra = 0
fine = pcbnew.FromMM(0.2)
for rnd in range(3):
    fills = [z.GetFilledPolysList(z.GetLayer()) for z in zf]
    parts = [pieces(f) for f in fills]
    main = [max(ps, key=lambda p: p.Area()) for ps in parts]       # the big pour on each side
    vias = via_pts()
    added_now = 0
    for k in (0, 1):
        for piece in parts[k]:
            if piece is main[k] or any(piece.Contains(v) and main[1 - k].Contains(v) for v in vias):
                continue
            pb = piece.BBox()
            done = False
            y = pb.GetTop()
            while y < pb.GetBottom() and not done:
                x = pb.GetLeft()
                while x < pb.GetRight() and not done:
                    ring = [pcbnew.VECTOR2I(int(x + R * math.cos(a * math.pi / 4)), int(y + R * math.sin(a * math.pi / 4)))
                            for a in range(8)] + [pcbnew.VECTOR2I(int(x), int(y))]
                    if all(math.hypot(x - dx, y - dy) > pcbnew.FromMM(0.7) for dx, dy in drills) and \
                            all(piece.Contains(p) and main[1 - k].Contains(p) for p in ring):
                        v = pcbnew.PCB_VIA(b)
                        v.SetPosition(pcbnew.VECTOR2I(int(x), int(y)))
                        v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                        v.SetWidth(pcbnew.F_Cu, pcbnew.FromMM(0.6)); v.SetDrill(pcbnew.FromMM(0.3)); v.SetNet(gnd)
                        b.Add(v)
                        drills.append((x, y))
                        extra += 1; added_now += 1
                        done = True
                    x += fine
                y += fine
    if not added_now:
        break
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
print('vias for loose pour pieces', extra)
pcbnew.SaveBoard(sys.argv[2], b, True)
print('poured')
