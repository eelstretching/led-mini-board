# Silkscreen, exec'd by build_pcb.py last. The board is too dense for reference designators on the
# top (JLC assembles from the placement file), so they move to the fab layer; the labels a person
# needs at the bench go on the top, the full pinout story on the bottom.
for ref, f in FP.items():
    f.Reference().SetLayer(pcbnew.F_Fab if f.GetLayer() == F else pcbnew.B_Fab)
    f.Reference().SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(0.5), pcbnew.FromMM(0.5)))
    f.Reference().SetTextThickness(pcbnew.FromMM(0.08))


TOP_LABELS = [('BOOT', 3.4, 17.7, 0.8), ('RUN', 3.4, 26.6, 0.8)]


def text(s, x, y, size=0.8, layer=pcbnew.F_SilkS, rot=0, bold=False):
    t = pcbnew.PCB_TEXT(b)
    t.SetText(s)
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(size), pcbnew.FromMM(size)))
    t.SetTextThickness(pcbnew.FromMM(size * (0.2 if bold else 0.15)))
    t.SetPosition(V(x, y))
    t.SetTextAngle(pcbnew.EDA_ANGLE(rot, pcbnew.DEGREES_T))
    if layer == pcbnew.B_SilkS:
        t.SetMirrored(True)
    b.Add(t)
    return t


# ---- top side: just what you need at the bench (x, y in board mm)
for s_, x, y, size in TOP_LABELS:
    text(s_, x, y, size)

# ---- bottom side: what plugs in where
BS = pcbnew.B_SilkS
# the RM2 antenna keep-out has no copper on either side: the name goes there
text('led-mini-board', RMX, 2.3, 1.3, BS, bold=True)
text('rev 1.0  2026-12', RMX, 4.3, 0.9, BS)
jx, jy = FP['J1'].GetPosition().x, FP['J1'].GetPosition().y
text('POWER IN 5-12 V', MM(jx) - OX, 14.8, 1.0, BS)
text('5.5 x 2.1 mm, centre +', MM(jx) - OX, 16.4, 0.8, BS)
for k in range(4):
    hx, hy = pad('J%d' % (k + 3), 1)
    cx = hx + 3.81
    text('OUT%d' % (k + 1), cx, hy + 3.4, 1.2, BS, bold=True)     # below the pins: clear of + D -
    for p, lab in ((1, '+'), (2, 'D'), (3, '-')):
        px, py = pad('J%d' % (k + 3), p)
        text(lab, px, py - 2.2, 1.0, BS, bold=True)
text('strand + = input V', MM(jx) - OX, 18.0, 0.8, BS)
# the two not-fitted headers: a label over each pin, the header's name above those
for ref, name, labs in (('J8', 'UART', ('G', '3V3', 'TX', 'RX')), ('J9', 'SWD', ('CLK', 'G', 'DIO'))):
    for p, lab in enumerate(labs, 1):
        px, py = pad(ref, p)
        text(lab, px, py - 1.9, 0.8, BS)
    (x1, py), (x2, _) = pad(ref, 1), pad(ref, len(labs))
    text(name, (x1 + x2) / 2, py - 3.5, 0.9, BS, bold=True)


def logo(cx, cy, height, layer=pcbnew.B_SilkS):
    """Steve's LED guy (led-mini-board.pretty/LEDGuy.kicad_mod, from the output board), scaled to
    `height` mm, as filled silkscreen polygons; mirrored when it goes on the bottom."""
    import re
    src = open(os.path.join(HERE, 'led-mini-board.pretty', 'LEDGuy.kicad_mod')).read()
    polys = [[(float(a), float(c)) for a, c in re.findall(r'\(xy ([-\d.]+) ([-\d.]+)\)', blk)]
             for blk in src.split('(fp_poly')[1:]]
    ys = [y for p in polys for _, y in p]
    xs = [x for p in polys for x, _ in p]
    k = height / (max(ys) - min(ys))
    mx, my = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    flip = -1 if layer == pcbnew.B_SilkS else 1
    for p in polys:
        s = pcbnew.PCB_SHAPE(b)
        s.SetShape(pcbnew.SHAPE_T_POLY)
        s.SetLayer(layer)
        s.SetFilled(True)
        s.SetWidth(0)
        s.SetPolyPoints([V(cx + flip * (x - mx) * k, cy + (y - my) * k) for x, y in p])
        b.Add(s)


LOGO_AT = (W - 4.4, 26.5, 9.0)      # x, y, height: bottom side, right edge (the clearest spot)
logo(*LOGO_AT)
