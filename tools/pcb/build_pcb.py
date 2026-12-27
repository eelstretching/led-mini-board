#!/usr/bin/env python3
"""Build led-mini-board.kicad_pcb: outline, placement, silkscreen, hand-planned power copper.

    kpy tools/pcb/build_pcb.py NETLIST.xml OUT.kicad_pcb

Needs KiCad's pcbnew Python module (`kpy` in the cloud chroot). NETLIST.xml is
`kicad-cli sch export netlist --format kicadxml`. Signals are routed afterwards by tools/pcb/route.sh
(Freerouting), then tools/pcb/finish.py fills the pours.

Where things are (board origin = top-left corner, coordinates below are relative to it):
- The four output headers sit side by side along the bottom edge, plugs facing out. Their width
  (4 x 13 mm) sets the board's width. Each output's PTC sits right behind its header, VIN runs along
  a wide rail behind the PTCs, data comes down on the bottom layer between each PTC's pads.
- RM2 at the top edge with its antenna in free air, the RP2350 right under it (rotated so its radio
  pins face up, QSPI/USB/regulator face left, GP0-9/I2C face down, crystal/SWD/RUN face right).
- USB-C and the barrel jack on the top edge, the 3.3 V buck in the top-right corner.
"""
import sys, os, math
import xml.etree.ElementTree as ET
import pcbnew

NETXML, OUT = sys.argv[1:3]
HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # the repo
STOCK = os.environ.get('KICAD_FOOTPRINT_DIR', '/usr/share/kicad/footprints')
mm = pcbnew.FromMM
MM = pcbnew.ToMM
OX, OY = 100.0, 100.0          # board origin on the KiCad page


def V(x, y):
    return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))


b = pcbnew.BOARD()

# ---------------------------------------------------------------- netlist
root = ET.parse(NETXML).getroot()
comps = {}
for c in root.find('components'):
    fp = c.findtext('footprint')
    if not fp:
        continue
    props = {p.get('name'): p.get('value') for p in c.findall('property')}
    props.setdefault('Datasheet', c.findtext('datasheet') or '')
    props.setdefault('Description', c.findtext('description') or '')
    comps[c.get('ref')] = dict(value=c.findtext('value'), fp=fp, props=props,
                               path=c.find('sheetpath').get('tstamps') + c.findtext('tstamps'))
pinnet = {}
netpins = {}
for n in root.find('nets'):
    for nd in n.findall('node'):
        pinnet[(nd.get('ref'), nd.get('pin'))] = n.get('name')
        netpins.setdefault(n.get('name'), []).append((nd.get('ref'), nd.get('pin')))


def net(name):
    n = b.FindNet(name)
    if n is None:
        n = pcbnew.NETINFO_ITEM(b, name)
        b.Add(n)
    return n


FP = {}
for ref, c in sorted(comps.items()):
    lib, name = c['fp'].split(':')
    here = os.path.join(HERE, lib + '.pretty')
    f = pcbnew.FootprintLoad(here if os.path.isdir(here) else os.path.join(STOCK, lib + '.pretty'), name)
    f.SetFPID(pcbnew.LIB_ID(lib, name))
    f.SetReference(ref)
    f.SetValue(c['value'])
    f.SetPath(pcbnew.KIID_PATH(c['path']))
    for k in ('Datasheet', 'Description', 'LCSC', 'manufacturer', 'manufacturer_pn'):
        if k in c['props'] and c['props'][k] != '~':
            f.SetField(k, c['props'][k])
            for fld in f.GetFields():
                if fld.GetName() == k:
                    fld.SetVisible(False)
    if c['props'].get('dnp') is not None or 'DNP' in c['props']:
        f.SetDNP(True)
    b.Add(f)
    for p in f.Pads():
        nm = pinnet.get((ref, p.GetNumber()))
        if nm:
            p.SetNet(net(nm))
    FP[ref] = f
for ref in ('J8', 'J9'):          # not fitted (DNP in the schematic)
    FP[ref].SetDNP(True)
    FP[ref].SetExcludedFromBOM(True)
    FP[ref].SetExcludedFromPosFiles(True)

placed = set()


def place(ref, x, y, rot=0):
    f = FP[ref]
    f.SetOrientationDegrees(0)
    f.SetPosition(V(x, y))
    f.SetOrientationDegrees(rot)
    placed.add(ref)
    return f


def pad(ref, num):
    p = [p for p in FP[ref].Pads() if p.GetNumber() == str(num)][0].GetPosition()
    return (round(MM(p.x) - OX, 4), round(MM(p.y) - OY, 4))


F, B = pcbnew.F_Cu, pcbnew.B_Cu


def seg(netname, layer, w, *pts):
    for a, c in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(V(*a)); t.SetEnd(V(*c)); t.SetWidth(mm(w)); t.SetLayer(layer)
        t.SetNet(net(netname))
        b.Add(t)


def via(netname, x, y, dia=0.6, drill=0.3):
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(V(x, y)); v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetLayerPair(F, B)
    v.SetDrill(mm(drill)); v.SetWidth(F, mm(dia))
    v.SetNet(net(netname))
    b.Add(v)


# ---------------------------------------------------------------- outline
W, H = float(os.environ.get('BW', 52.5)), float(os.environ.get('BH', 49.0))
RAD = 2.0


def edge_line(x0, y0, x1, y1):
    s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_SEGMENT)
    s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1))
    s.SetStart(V(x0, y0)); s.SetEnd(V(x1, y1)); b.Add(s)


def edge_arc(cx, cy, sx, sy, ang):
    s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_ARC)
    s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1))
    s.SetCenter(V(cx, cy)); s.SetStart(V(sx, sy)); s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(ang, pcbnew.DEGREES_T), True)
    b.Add(s)


edge_line(RAD, 0, W - RAD, 0); edge_line(W, RAD, W, H - RAD)
edge_line(W - RAD, H, RAD, H); edge_line(0, H - RAD, 0, RAD)
edge_arc(W - RAD, RAD, W - RAD, 0, 90); edge_arc(W - RAD, H - RAD, W, H - RAD, 90)
edge_arc(RAD, H - RAD, RAD, H, 90); edge_arc(RAD, RAD, 0, RAD, 90)

TOOLS = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(TOOLS, 'placement.py')).read())
if os.environ.get('PLACE_ONLY') != '1':
    exec(open(os.path.join(TOOLS, 'power.py')).read())
exec(open(os.path.join(TOOLS, 'silk.py')).read())

missing = sorted(set(FP) - placed)
if missing:
    print('NOT PLACED:', ' '.join(missing))
pcbnew.SaveBoard(OUT, b, True)
print('saved', OUT)
