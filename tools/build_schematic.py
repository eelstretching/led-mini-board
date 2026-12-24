"""Build the LED mini board schematic (one A3 sheet).

A small RP2350A + RM2 board for indoor props: four 3-wire LED outputs, 5 V or 12 V strips
powered straight from the board's input, USB-C for programming and bench work. The radio
uses the Pico 2 W's pins (GPIO 23/24/25/29), so pico2_w firmware runs on it unchanged.

    KICAD_SYMBOL_DIR=/usr/share/kicad/symbols python3 tools/build_schematic.py [outdir]

This script is the source of the schematic: change it here and regenerate. Re-running it
overwrites the .kicad_sch, so hand edits made in KiCad are lost.
"""
import sys, os, copy, math, uuid as _uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sx, libs
from sx import Sym, S

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..')
PROJECT = 'led-mini-board'
RM2_LIB = os.path.join(HERE, '..', 'led-mini-board.kicad_sym')
_seed = [0]


def uid():
    # deterministic UUIDs so re-running the generator gives the same files
    _seed[0] += 1
    return str(_uuid.uuid5(_uuid.NAMESPACE_URL, PROJECT + '/%d' % _seed[0]))


ROOT = uid()


def effects(justify=None, size=1.27):
    e = S('effects', S('font', S('size', size, size)))
    if justify:
        e.append(S('justify', *[Sym(j) for j in justify.split()]))
    return e


def prop(name, value, x, y, ang=0.0, hide=False, justify=None, size=1.27):
    p = S('property', name, value, S('at', x, y, ang))
    if hide:
        p.append(S('hide', Sym('yes')))
    p += [S('show_name', Sym('no')), S('do_not_autoplace', Sym('no')), effects(justify, size=size)]
    return p


def r4(v):
    return round(v + 0.0, 4)


def unit_pins(sym, unit):
    """{number: (x, y, angle, name, type)} for one unit (plus the shared unit 0)."""
    out = {}
    for u in sx.findall(sym, 'symbol'):
        parts = u[1].rsplit('_', 2)
        un = int(parts[-2])
        if un not in (0, unit):
            continue
        for p in sx.findall(u, 'pin'):
            at = sx.find(p, 'at'); num = sx.find(p, 'number')[1]; nm = sx.find(p, 'name')[1]
            out[num] = (at[1], at[2], at[3], nm, str(p[1]))
    return out


class Sheet:
    def __init__(self, path):
        self.path = path
        self.items = []
        self.lib = {}

    def wire(self, *pts):
        for a, b in zip(pts, pts[1:]):
            if r4(a[0]) == r4(b[0]) and r4(a[1]) == r4(b[1]):
                continue
            self.items.append(S('wire', S('pts', S('xy', r4(a[0]), r4(a[1])), S('xy', r4(b[0]), r4(b[1]))),
                                S('stroke', S('width', 0.0), S('type', Sym('default'))), S('uuid', uid())))

    def junction(self, p):
        self.items.append(S('junction', S('at', r4(p[0]), r4(p[1])), S('diameter', 0.0),
                            S('color', 0.0, 0.0, 0.0, 0.0), S('uuid', uid())))

    def nc(self, p):
        self.items.append(S('no_connect', S('at', r4(p[0]), r4(p[1])), S('uuid', uid())))

    def label(self, name, p, ang=0.0):
        just = {0: 'left bottom', 90: 'left bottom', 180: 'right bottom', 270: 'right bottom'}[int(ang)]
        self.items.append(S('label', name, S('at', r4(p[0]), r4(p[1]), float(ang)),
                            effects(just), S('uuid', uid())))

    def text(self, s, p, size=1.27):
        self.items.append(S('text', s, S('exclude_from_sim', Sym('no')), S('at', r4(p[0]), r4(p[1]), 0.0),
                            effects('left bottom', size=size), S('uuid', uid())))

    def symbol(self, full, libsym, ref, value, at, rot=0, mirror=None, fields=None, ref_at=None,
               val_at=None, power=False, in_bom=True, hide_value=False, unit=1, dnp=False):
        self.lib.setdefault(full, libsym)
        pins = unit_pins(libsym, unit)
        x, y = at
        e = S('symbol', S('lib_id', full), S('at', r4(x), r4(y), float(rot)))
        if mirror:
            e.append(S('mirror', Sym(mirror)))
        e += [S('unit', float(unit)), S('body_style', 1.0), S('exclude_from_sim', Sym('no')),
              S('in_bom', Sym('yes' if in_bom else 'no')), S('on_board', Sym('yes')),
              S('in_pos_files', Sym('yes' if in_bom and not dnp else 'no')), S('dnp', Sym('yes' if dnp else 'no')),
              S('uuid', uid())]
        rx, ry = ref_at if ref_at else (x + 2.54, y - 1.27)
        vx, vy = val_at if val_at else (x + 2.54, y + 1.27)
        fa = 0.0 if power else float(rot % 180)
        jf = None if (power or rot % 180) else 'left'
        e.append(prop('Reference', ref, r4(rx), r4(ry), fa, hide=power, justify=jf))
        e.append(prop('Value', value, r4(vx), r4(vy), fa, hide=hide_value, justify=jf))
        fields = dict(fields or {})
        for k in ('Footprint', 'Datasheet', 'Description'):
            if k not in fields:
                lp = sx.prop(libsym, k)
                fields[k] = lp[2] if lp else ''
        order = ['Footprint', 'Datasheet', 'Description'] + [k for k in fields if k not in
                                                              ('Footprint', 'Datasheet', 'Description')]
        for k in order:
            e.append(prop(k, fields[k], r4(x), r4(y), 0.0, hide=True))
        for n in sorted(pins, key=lambda s: (len(s), s)):
            e.append(S('pin', n, S('uuid', uid())))
        e.append(S('instances', S('project', PROJECT, S('path', self.path, S('reference', ref),
                                                          S('unit', float(unit))))))
        self.items.append(e)
        return Placed(pins, x, y, rot, mirror)


class Placed:
    def __init__(self, pins, x, y, rot, mirror):
        self.pins, self.x, self.y, self.rot, self.mirror = pins, x, y, rot, mirror

    def _xf(self, px, py):
        if self.mirror == 'y':
            px = -px
        elif self.mirror == 'x':
            py = -py
        a = math.radians(self.rot)
        return (px * math.cos(a) - py * math.sin(a), px * math.sin(a) + py * math.cos(a))

    def __getitem__(self, n):
        vx, vy = self._xf(*self.pins[str(n)][:2])
        return (r4(self.x + vx), r4(self.y - vy))

    def out(self, n):
        """Unit vector (sheet coordinates) pointing away from the body at pin n."""
        a = math.radians(self.pins[str(n)][2])
        vx, vy = self._xf(-math.cos(a), -math.sin(a))
        return (round(vx), round(-vy))


# --------------------------------------------------------------------------------------
# library symbols
# --------------------------------------------------------------------------------------
SYM = {}
for lib, name in [('Device', 'R'), ('Device', 'C'), ('Device', 'C_Polarized'), ('Device', 'D_Schottky'),
                  ('Device', 'D_Zener'), ('Device', 'LED'), ('Device', 'L'), ('Device', 'Polyfuse'),
                  ('Device', 'Crystal_GND24'),
                  ('power', 'GND'), ('power', '+3V3'), ('power', 'PWR_FLAG'),
                  ('Connector_Generic', 'Conn_01x03'), ('Connector_Generic', 'Conn_01x08'),
                  ('Connector', 'Screw_Terminal_01x02'), ('Connector', 'Barrel_Jack'), ('Connector', 'Screw_Terminal_01x03'),
                  ('Connector', 'USB_C_Receptacle_USB2.0_16P'),
                  ('Connector_Generic_MountingPin', 'Conn_01x04_MountingPin'),
                  ('Regulator_Switching', 'AP63203WU'), ('Regulator_Linear', 'HT75xx-1-SOT89'),
                  ('MCU_RaspberryPi', 'RP2350A'), ('Memory_Flash', 'W25Q128JVS'), ('74xx', '74AHCT125'),
                  ('Switch', 'SW_Push'), ('Mechanical', 'MountingHole')]:
    SYM[lib + ':' + name] = libs.get_symbol(lib, name)

# The RM2 symbol from rp2350b-rm2-reference, kept in this project's own library.
RM2 = libs.get_symbol('rp2350b_rm2', 'RM2',
                      os.path.join(HERE, '..', '..', 'rp2350b-rm2-reference', 'rp2350b_rm2.kicad_sym')
                      if not os.path.exists(RM2_LIB) else RM2_LIB)
RM2[1] = PROJECT + ':RM2'
for u in sx.findall(RM2, 'symbol'):
    u[1] = u[1].replace('rp2350b_rm2:', '')
sx.prop(RM2, 'Footprint')[2] = PROJECT + ':RPi_RM2'
SYM[RM2[1]] = RM2
# 74AHCT125 is a derived symbol in the stock library; keep a flattened copy in the project
# library so the schematic's cached copy matches it.
BUF = SYM.pop('74xx:74AHCT125')
BUF[1] = PROJECT + ':74AHCT125'
SYM[BUF[1]] = BUF

pwr_n = [0]
flg_n = [0]
GND_ROT = {(0, 1): 0, (0, -1): 180, (1, 0): 90, (-1, 0): 270}
P3_ROT = {(0, -1): 0, (0, 1): 180, (-1, 0): 90, (1, 0): 270}
LBL_ANG = {(1, 0): 0, (-1, 0): 180, (0, -1): 90, (0, 1): 270}


def gnd(sh, p, d=(0, 1)):
    pwr_n[0] += 1
    sh.symbol('power:GND', SYM['power:GND'], '#PWR%02d' % pwr_n[0], 'GND', p, rot=GND_ROT[d], power=True,
              in_bom=False, val_at=(p[0], p[1] + 3.81), hide_value=True)


def p3v3(sh, p, d=(0, -1)):
    pwr_n[0] += 1
    sh.symbol('power:+3V3', SYM['power:+3V3'], '#PWR%02d' % pwr_n[0], '+3V3', p, rot=P3_ROT[d], power=True,
              in_bom=False, val_at=(p[0], p[1] + (3.81 if d == (0, 1) else -3.81)),
              hide_value=d[1] == 0)


def flag(sh, p):
    flg_n[0] += 1
    sh.symbol('power:PWR_FLAG', SYM['power:PWR_FLAG'], '#FLG%02d' % flg_n[0], 'PWR_FLAG', p, power=True,
              in_bom=False, val_at=(p[0], p[1] - 3.81), hide_value=True)


def net_at(sh, p, d, net):
    """Terminate a wire end p (pointing in direction d) on a net."""
    if net == 'GND':
        gnd(sh, p, d)
    elif net == '+3V3':
        p3v3(sh, p, d)
    elif net == 'NC':
        sh.nc(p)
    else:
        sh.label(net, p, LBL_ANG[d])


def stub(sh, part, n, net, length=2.54):
    """A short wire out of pin n of a placed part, ending on a net."""
    p = part[n]
    if net == 'NC':
        sh.nc(p)
        return
    d = part.out(n)
    e = (r4(p[0] + d[0] * length), r4(p[1] + d[1] * length))
    sh.wire(p, e)
    net_at(sh, e, d, net)


def part(mpn, lcsc, mfr, desc, fp, **extra):
    f = {'Footprint': fp, 'Datasheet': '', 'Description': desc, 'manufacturer': mfr, 'manufacturer_pn': mpn}
    if lcsc:
        f['LCSC'] = lcsc
    f.update(extra)
    return f


R0402 = 'Resistor_SMD:R_0402_1005Metric'
C0402 = 'Capacitor_SMD:C_0402_1005Metric'
C0603 = 'Capacitor_SMD:C_0603_1608Metric'
C0805 = 'Capacitor_SMD:C_0805_2012Metric'
# Passives: the parts JLCPCB has already assembled on led-processor-board where possible.
P = {
    '27': part('0402WGF270JTCE', 'C25100', 'UNI-ROYAL', 'Resistor, 27, 1%, 0402 (USB series)', R0402),
    '33': part('0402WGF330JTCE', 'C25105', 'UNI-ROYAL', 'Resistor, 33, 5%, 0402', R0402),
    '470': part('0402WGF4700TCE', 'C25117', 'UNI-ROYAL', 'Resistor, 470, 1%, 0402', R0402),
    '1k': part('0402WGF1001TCE', 'C11702', 'UNI-ROYAL', 'Resistor, 1k, 1%, 0402', R0402),
    '5.1k': part('0402WGF5101TCE', 'C25905', 'UNI-ROYAL', 'Resistor, 5.1k, 1%, 0402 (USB-C CC pull-down)', R0402),
    '10k': part('0402WGF1002TCE', 'C25744', 'UNI-ROYAL', 'Resistor, 10k, 1%, 0402', R0402),
    '22k': part('0402WGF2202TCE', 'C25768', 'UNI-ROYAL', 'Resistor, 22k, 1%, 0402', R0402),
    '100k': part('0402WGF1003TCE', 'C25741', 'UNI-ROYAL', 'Resistor, 100k, 1%, 0402', R0402),
    '15p': part('0402CG150J500NT', 'C1548', 'FH', 'Capacitor, 15p, 50V, C0G, 0402', C0402),
    '100n': part('CL05B104KO5NNNC', 'C1525', 'Samsung', 'Capacitor, 100n, 16V, X7R, 0402', C0402),
    '100n50': part('CC0603KRX7R9BB104', 'C14663', 'YAGEO', 'Capacitor, 100n, 50V, X7R, 0603', C0603),
    '4.7u': part('CL05A475MP5NRNC', 'C23733', 'Samsung', 'Capacitor, 4.7u, 10V, X5R, 0402', C0402),
    '10u': part('CL21A106KAYNNNE', 'C15850', 'Samsung', 'Capacitor, 10u, 25V, X5R, 0805', C0805),
    '10u50': part('CL21A106KBYNNNE', 'C440198', 'Samsung', 'Capacitor, 10u, 50V, X5R, 0805', C0805),
    '22u': part('CL21A226MAQNNNE', 'C45783', 'Samsung', 'Capacitor, 22u, 25V, X5R, 0805', C0805),
    '220u': part('EEEFK1E221P', 'C128511', 'Panasonic',
                 'Aluminium electrolytic, 220u, 25V, 8 x 10.2 mm SMD: bulk for the strips', 'Capacitor_SMD:CP_Elec_8x10.5'),
}
cnt = {}


def nxt(prefix):
    cnt[prefix] = cnt.get(prefix, 0) + 1
    return '%s%d' % (prefix, cnt[prefix])


def R(sh, val, at, rot=0, **kw):
    return sh.symbol('Device:R', SYM['Device:R'], nxt('R'), val, at, rot=rot, fields=P[val], **kw)


def C(sh, val, at, rot=0, show=None, **kw):
    return sh.symbol('Device:C', SYM['Device:C'], nxt('C'), show or val.replace('50', ''), at, rot=rot,
                     fields=P[val], **kw)


def decap(sh, val, x, y, net='+3V3'):
    """A capacitor standing between a net (top) and GND (bottom)."""
    cc = C(sh, val, (x, y), ref_at=(x + 1.905, y - 1.27), val_at=(x + 1.905, y + 1.27))
    net_at(sh, cc[1], (0, -1), net)
    gnd(sh, cc[2])
    return cc


def hres(sh, val, x, y, left, right):
    """A horizontal resistor from net 'left' to net 'right' (labels on short stubs)."""
    rr = R(sh, val, (x, y), rot=90, ref_at=(x, y - 2.54), val_at=(x, y + 2.54))
    stub(sh, rr, 1, left)
    stub(sh, rr, 2, right)
    return rr


def vres(sh, val, x, y, top, bottom):
    rr = R(sh, val, (x, y), ref_at=(x + 1.905, y - 1.27), val_at=(x + 1.905, y + 1.27))
    stub(sh, rr, 1, top)
    stub(sh, rr, 2, bottom)
    return rr


sh = Sheet('/' + ROOT)

# ======================================================================================
# Power in: VIN goes straight to the strips; the logic runs from VIN or USB
# ======================================================================================
X0, Y0 = 25.4, 30.48
sh.text('Power in: 5 V or 12 V for the strips (4.5-15 V)', (X0, Y0), size=2.54)
J1 = sh.symbol('Connector:Screw_Terminal_01x02', SYM['Connector:Screw_Terminal_01x02'], 'J10', 'SCREW IN',
               (X0 + 5.08, Y0 + 15.24), mirror='y', dnp=True,
               fields=part('WJ2EDGRC-5.08-02P-14-00A', 'C3697', 'KANGNEX',
                           'Optional power in, not fitted: 5.08 mm pluggable terminal block header, right angle '
                           '(plug: WJ2EDGK-5.08-02P, C71370), 15 A, 14 AWG, in parallel with the barrel jack',
                           'Connector_Phoenix_MSTB:PhoenixContact_MSTBA_2,5_2-G-5,08_1x02_P5.08mm_Horizontal'),
               ref_at=(X0 - 2.54, Y0 + 10.16), val_at=(X0 - 2.54, Y0 + 12.7))
# VIN rail along y = Y0+15.24
vy = J1[1][1]
BJ = sh.symbol('Connector:Barrel_Jack', SYM['Connector:Barrel_Jack'], 'J1', 'POWER IN', (X0 - 2.54, vy + 22.86),
               fields=part('PJ-063AH', 'C22434582', 'CUI Devices',
                           'Power in: 5.5 x 2.1 mm barrel jack, centre positive, 24 V 8 A, through hole: '
                           'takes a stock 5 V or 12 V wall supply',
                           'Connector_BarrelJack:BarrelJack_CUI_PJ-063AH_Horizontal'),
               ref_at=(X0 - 7.62, vy + 15.24), val_at=(X0 - 7.62, vy + 30.48))
stub(sh, BJ, 1, 'VIN'); stub(sh, BJ, 2, 'GND')
xs = [J1[1][0], X0 + 15.24, X0 + 25.4, X0 + 35.56, X0 + 45.72, X0 + 55.88]
sh.wire(*[(x, vy) for x in xs])
for x in xs[1:-1]:
    sh.junction((x, vy))
sh.label('VIN', (X0 + 10.16, vy), 0)
flag(sh, (X0 + 15.24, vy))
sh.wire(J1[2], (X0 + 10.16, J1[2][1]), (X0 + 10.16, J1[2][1] + 7.62)); gnd(sh, (X0 + 10.16, J1[2][1] + 7.62))
flag(sh, (X0 + 7.62, J1[2][1] + 5.08)); sh.wire((X0 + 7.62, J1[2][1] + 5.08), (X0 + 10.16, J1[2][1] + 5.08))
sh.junction((X0 + 10.16, J1[2][1] + 5.08))
D = sh.symbol('Device:D_Zener', SYM['Device:D_Zener'], nxt('D'), 'SMBJ15A', (X0 + 25.4, vy + 7.62), rot=270,
              fields=part('SMBJ15A', 'C83846', 'Littelfuse',
                          'TVS, 15 V standoff, 600 W, SMB: clamps spikes on VIN; a reversed supply shorts '
                          'through it into the supply\'s own current limit', 'Diode_SMD:D_SMB'),
              ref_at=(X0 + 27.94, vy + 6.35), val_at=(X0 + 27.94, vy + 8.89))
sh.wire((X0 + 25.4, vy), D[1]); gnd(sh, D[2])
cp = sh.symbol('Device:C_Polarized', SYM['Device:C_Polarized'], nxt('C'), '220u', (X0 + 35.56, vy + 7.62),
               fields=P['220u'], ref_at=(X0 + 37.465, vy + 6.35), val_at=(X0 + 37.465, vy + 8.89))
sh.wire((X0 + 35.56, vy), cp[1]); gnd(sh, cp[2])
c = C(sh, '10u50', (X0 + 45.72, vy + 7.62), ref_at=(X0 + 47.625, vy + 6.35), val_at=(X0 + 47.625, vy + 8.89))
sh.wire((X0 + 45.72, vy), c[1]); gnd(sh, c[2])
# VIN to VLOG through D, VBUS to VLOG through D
Dv = sh.symbol('Device:D_Schottky', SYM['Device:D_Schottky'], nxt('D'), 'B5819W', (X0 + 62.23, vy), rot=180,
               fields=part('B5819W SL', 'C8598', 'Changjiang', 'Schottky 40 V 1 A: VIN to the logic supply',
                           'Diode_SMD:D_SOD-123'),
               ref_at=(X0 + 62.23, vy - 5.08), val_at=(X0 + 62.23, vy - 2.54))
sh.wire((X0 + 55.88, vy), Dv[2])
# VIN sense divider
vs_x = X0 + 15.24
r1 = R(sh, '100k', (vs_x, vy + 38.1), ref_at=(vs_x + 1.905, vy + 36.83), val_at=(vs_x + 1.905, vy + 39.37))
stub(sh, r1, 1, 'VIN')
r2 = R(sh, '22k', (vs_x, vy + 50.8), ref_at=(vs_x + 1.905, vy + 49.53), val_at=(vs_x + 1.905, vy + 52.07))
sh.wire(r1[2], r2[1]); gnd(sh, r2[2])
cs = C(sh, '100n', (vs_x + 10.16, vy + 50.8), ref_at=(vs_x + 12.065, vy + 49.53), val_at=(vs_x + 12.065, vy + 52.07))
mid = (vs_x, vy + 44.45)
sh.wire(mid, (vs_x + 10.16, vy + 44.45), cs[1]); gnd(sh, cs[2]); sh.junction(mid)
sh.wire((vs_x + 10.16, vy + 44.45), (vs_x + 20.32, vy + 44.45)); sh.junction((vs_x + 10.16, vy + 44.45))
sh.label('VIN_SENSE', (vs_x + 20.32, vy + 44.45), 0)
sh.text('VIN_SENSE = VIN x 22/122 on GPIO26 (ADC0):\n15 V reads 2.7 V. Firmware can tell 5 V\nfrom 12 V and log a sagging supply.',
        (vs_x - 12.7, vy + 63.5))

# ======================================================================================
# USB-C
# ======================================================================================
UX, UY = 25.4, 152.4
sh.text('USB-C: programming, serial, bench power for the logic', (UX, UY - 7.62), size=2.54)
J2 = sh.symbol('Connector:USB_C_Receptacle_USB2.0_16P', SYM['Connector:USB_C_Receptacle_USB2.0_16P'], 'J2',
               'USB-C', (UX + 12.7, UY + 22.86),
               fields=part('TYPE-C-31-M-12', 'C165948', 'Korean Hroparts Elec',
                           'USB-C receptacle, USB 2.0, SMD (same as led-processor-board)',
                           'Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12'),
               ref_at=(UX + 2.54, UY - 1.27), val_at=(UX + 2.54, UY + 1.27))
stub(sh, J2, 'A4', 'VBUS', 5.08)
flag(sh, (J2['A4'][0] + 5.08, J2['A4'][1]))
# D+ pins A6/B6 tied, D- pins A7/B7 tied
xd = J2['A6'][0] + 5.08
sh.wire(J2['A6'], (xd, J2['A6'][1]), (xd, J2['B6'][1]), J2['B6']); sh.junction((xd, J2['A6'][1]))
sh.wire((xd, J2['A6'][1]), (xd + 5.08, J2['A6'][1]))
xm = J2['A7'][0] + 7.62
sh.wire(J2['B7'], (xm, J2['B7'][1]), (xm, J2['A7'][1]), J2['A7']); sh.junction((xm, J2['A7'][1]))
sh.wire((xm, J2['A7'][1]), (xm + 2.54, J2['A7'][1]))
rp = R(sh, '27', (xd + 8.89, J2['A6'][1]), rot=90, ref_at=(xd + 8.89, J2['A6'][1] + 2.54),
       val_at=(xd + 8.89, J2['A6'][1] + 4.572))
sh.wire((xd + 5.08, J2['A6'][1]), rp[1]); stub(sh, rp, 2, 'USB_DP')
rm = R(sh, '27', (xd + 8.89, J2['A7'][1]), rot=90, ref_at=(xd + 7.62, J2['A7'][1] - 1.905),
       val_at=(xd + 10.795, J2['A7'][1] - 1.905))
sh.wire((xm + 2.54, J2['A7'][1]), rm[1]); stub(sh, rm, 2, 'USB_DM')
for n, off in (('A5', 43.18), ('B5', 35.56)):
    p = J2[n]
    rr = R(sh, '5.1k', (p[0] + off, p[1] + 3.81), ref_at=(p[0] + off + 1.905, p[1] + 2.54),
           val_at=(p[0] + off + 1.905, p[1] + 5.08))
    sh.wire(p, rr[1])
    gnd(sh, rr[2])
sh.nc(J2['A8']); sh.nc(J2['B8'])
gnd(sh, J2['A1'])
gnd(sh, J2['SH'])     # shield straight to GND, as on the processor board
Du = sh.symbol('Device:D_Schottky', SYM['Device:D_Schottky'], nxt('D'), 'B5819W', (UX + 63.5, UY + 2.54), rot=180,
               fields=part('B5819W SL', 'C8598', 'Changjiang',
                           'Schottky 40 V 1 A: USB VBUS to the logic supply; keeps VIN out of the USB port',
                           'Diode_SMD:D_SOD-123'),
               ref_at=(UX + 63.5, UY - 5.08), val_at=(UX + 63.5, UY - 2.54))
stub(sh, Du, 2, 'VBUS'); stub(sh, Du, 1, 'VLOG')
sh.text('CC1/CC2 5.1k: a USB-C host sees a USB 2.0\ndevice and turns on 5 V. 27R series on D+/D-\nat the RP2350, as on the Pico 2.',
        (UX, UY + 58.42))

# ======================================================================================
# Logic supplies: 3.3 V buck and the shifter's 5 V
# ======================================================================================
LX, LY = 152.4, 30.48
sh.text('Logic: VLOG = VIN or USB (diode OR) -> 3.3 V buck, 5 V for the shifter', (LX, LY), size=2.54)
vly = LY + 12.7
sh.label('VLOG', (LX, vly), 180)
taps = [LX, LX + 7.62, LX + 15.24, LX + 25.4]
sh.wire(*[(x, vly) for x in taps]); [sh.junction((x, vly)) for x in taps[1:-1]]
sh.wire((Dv[1][0], Dv[1][1]), (Dv[1][0] + 5.08, Dv[1][1])); sh.label('VLOG', (Dv[1][0] + 5.08, Dv[1][1]), 0)
flag(sh, (LX + 7.62, vly))
c = C(sh, '10u50', (LX + 15.24, vly + 6.35), ref_at=(LX + 17.145, vly + 5.08), val_at=(LX + 17.145, vly + 7.62))
sh.wire((LX + 15.24, vly), c[1]); gnd(sh, c[2])
U2 = sh.symbol('Regulator_Switching:AP63203WU', SYM['Regulator_Switching:AP63203WU'], 'U2', 'AP63203WU',
               (LX + 38.1, vly + 2.54),
               fields=part('AP63203WU-7', 'C780769', 'Diodes Inc',
                           '3.8-32 V in, 3.3 V fixed, 2 A sync buck, 1.1 MHz, TSOT-26; runs near 100% duty, so '
                           'USB through a Schottky (4.5 V) is enough', 'Package_TO_SOT_SMD:TSOT-23-6'),
               ref_at=(LX + 33.02, vly - 6.35), val_at=(LX + 33.02, vly - 3.81))
sh.wire((LX + 25.4, vly), U2[3])
sh.wire(U2[2], (LX + 25.4, U2[2][1]), (LX + 25.4, vly)); sh.junction((LX + 25.4, vly))
gnd(sh, U2[4])
# bootstrap cap between BST and SW; SW climbs to the inductor row at swy
cb = C(sh, '100n50', (LX + 53.34, vly - 1.27), show='100n', ref_at=(LX + 55.245, vly - 2.54), val_at=(LX + 55.245, vly))
assert cb[2][1] == U2[6][1], (cb[2], U2[6])
sh.wire(U2[6], cb[2])
swy = cb[1][1]
sh.wire(U2[5], (LX + 50.8, U2[5][1]), (LX + 50.8, swy), cb[1])
L2 = sh.symbol('Device:L', SYM['Device:L'], nxt('L'), '3.9u', (LX + 63.5, swy), rot=90,
               fields=part('SWPA4030S3R9MT', 'C96899', 'Sunlord', 'Inductor, 3.9 uH, shielded, 4 x 4 x 3 mm',
                           'Inductor_SMD:L_Sunlord_SWPA4030S'),
               ref_at=(LX + 63.5, swy - 3.81), val_at=(LX + 63.5, swy - 1.905))
sh.wire(cb[1], L2[1]); sh.junction(cb[1])
o3 = [L2[2][0], LX + 73.66, LX + 81.28, LX + 88.9, LX + 96.52]
sh.wire(*[(x, swy) for x in o3]); [sh.junction((x, swy)) for x in o3[1:-1]]
p3v3(sh, (LX + 96.52, swy))
for x in (LX + 81.28, LX + 88.9):
    cc = C(sh, '22u', (x, swy + 3.81), ref_at=(x + 1.905, swy + 2.54), val_at=(x + 1.905, swy + 5.08))
    gnd(sh, cc[2])
flag(sh, (LX + 73.66, swy))
# FB straight to the output (fixed 3.3 V part)
sh.wire(U2[1], (LX + 58.42, U2[1][1]), (LX + 58.42, U2[1][1] + 5.08))
p3v3(sh, (LX + 58.42, U2[1][1] + 5.08), (0, 1))
# 5 V LDO for the shifter
U3 = sh.symbol('Regulator_Linear:HT75xx-1-SOT89', SYM['Regulator_Linear:HT75xx-1-SOT89'], 'U3', 'HT7550S',
               (LX + 38.1, vly + 25.4),
               fields=part('HT7550S', 'C347217', 'UMW',
                           '5 V LDO, 30 V in, 100 mV dropout, SOT-23 (1 GND, 2 VIN, 3 VOUT): the shifter\'s 5 V. '
                           'On a 5 V supply it gives about 4.6 V, still a solid high for 5 V pixels',
                           'Package_TO_SOT_SMD:SOT-23'),
               ref_at=(LX + 33.02, vly + 19.05), val_at=(LX + 40.64, vly + 19.05))
stub(sh, U3, 2, 'VLOG', 5.08); gnd(sh, U3[1])
oy5 = U3[3][1]
sh.wire(U3[3], (LX + 50.8, oy5), (LX + 55.88, oy5)); sh.label('+5V_SHIFT', (LX + 55.88, oy5), 0)
c5 = C(sh, '10u', (LX + 50.8, oy5 + 3.81), ref_at=(LX + 52.705, oy5 + 2.54), val_at=(LX + 52.705, oy5 + 5.08))
gnd(sh, c5[2]); sh.junction((LX + 50.8, oy5))
sh.text('VLOG is 4.5-4.7 V on USB alone (B5819W drop) and VIN - 0.3 V otherwise. The buck runs\n'
        'near 100% duty, so the RP2350 and RM2 work from USB with no LED supply, and from\n'
        'a 5 V or 12 V supply with USB unplugged. VIN never reaches the USB port and USB never\n'
        'powers the strips: the LED outputs get VIN only.', (LX, vly + 43.18))

# ======================================================================================
# RP2350A
# ======================================================================================
MX, MY = 289.56, 231.14
sh.text('RP2350A (QFN-60)', (MX - 25.4, MY + 60.96), size=2.54)
U1 = sh.symbol('MCU_RaspberryPi:RP2350A', SYM['MCU_RaspberryPi:RP2350A'], 'U1', 'RP2350A', (MX, MY),
               fields=part('RP2350A', 'C42411118', 'Raspberry Pi', 'RP2350A, 30 GPIO, QFN-60 7 x 7 mm',
                           'Package_DFN_QFN:QFN-60-1EP_7x7mm_P0.4mm_EP3.4x3.4mm'),
               ref_at=(MX + 27.94, MY + 48.26), val_at=(MX + 27.94, MY + 50.8))
# top power pins: one stub per stacked location
top = {'1': '+3V3', '6': '+1V1', '44': '+3V3', '46': 'VREG_AVDD', '48': 'VREG_LX', '49': '+3V3', '50': '+1V1',
       '53': '+3V3', '54': '+3V3'}
for i, (n, net) in enumerate(sorted(top.items(), key=lambda kv: U1[kv[0]][0])):
    stub(sh, U1, n, net, 2.54 if i % 2 == 0 else 10.16)
stub(sh, U1, '47', 'GND'); stub(sh, U1, '61', 'GND')
GP_NET = {0: 'GP0', 1: 'GP1', 2: 'GP2', 3: 'GP3', 4: 'I2C_SDA', 5: 'I2C_SCL', 6: 'GP6', 7: 'GP7', 8: 'GP8',
          9: 'GP9', 23: 'WL_ON', 24: 'WL_DATA', 25: 'WL_CS', 26: 'VIN_SENSE', 27: 'GP27', 28: 'GP28', 29: 'WL_CLK'}
gpin = {}
for n, (x, y, a, nm, t) in U1.pins.items():
    if nm.startswith('GPIO'):
        gpin[int(nm[4:].split('/')[0])] = n
for g in range(30):
    stub(sh, U1, gpin[g], GP_NET.get(g, 'NC'), 5.08)
left = {'21': 'XIN', '22': 'XOUT', '24': 'SWCLK', '25': 'SWDIO', '26': 'RUN', '51': 'USB_DM', '52': 'USB_DP',
        '55': 'QSPI_SD3', '56': 'QSPI_SCLK', '57': 'QSPI_SD0', '58': 'QSPI_SD2', '59': 'QSPI_SD1', '60': 'QSPI_SS'}
for n, net in left.items():
    stub(sh, U1, n, net, 5.08)
# decoupling row under the title, above the chip
dy = MY - 66.04
sh.text('RP2350A decoupling (place at the pins): 100n per IOVDD (6), QSPI_IOVDD, USB_OTP_VDD, ADC_AVDD;\n'
        '4.7u on VREG_VIN; 3 x 100n + 4.7u on DVDD (+1V1); 33R + 4.7u filter for VREG_AVDD.', (MX - 101.6, dy - 25.4))
x = MX - 101.6
sp = 7.62
for i in range(9):
    decap(sh, '100n', x + sp * i, dy - 10.16)
decap(sh, '4.7u', x + sp * 9, dy - 10.16)
for i in range(3):
    decap(sh, '100n', x + sp * (10.5 + i), dy - 10.16, '+1V1')
decap(sh, '4.7u', x + sp * 13.5, dy - 10.16, '+1V1')
flag(sh, (x + sp * 15, dy - 12.7)); sh.label('+1V1', (x + sp * 15, dy - 12.7), 270)
# VREG inductor and AVDD filter
ax = x + sp * 17
L1 = sh.symbol('Device:L', SYM['Device:L'], nxt('L'), '3.3u', (ax + 3.81, dy - 15.24), rot=90,
               fields=part('AOTA-B201610S3R3-101-T', 'C42411119', 'Abracon',
                           'RP2350 core regulator inductor, 3.3 uH, 2016: the part Raspberry Pi specifies. '
                           'Polarised: dot to VREG_LX. Hand-solder if LCSC is out of stock',
                           PROJECT + ':abracon_aota-b201610s3r3-101-t'),
               ref_at=(ax + 3.81, dy - 19.05), val_at=(ax + 3.81, dy - 17.145))
stub(sh, L1, 1, 'VREG_LX'); stub(sh, L1, 2, '+1V1')
ra = R(sh, '33', (ax, dy - 5.08), ref_at=(ax + 1.905, dy - 6.35), val_at=(ax + 1.905, dy - 3.81))
p3v3(sh, ra[1])
an = ra[2]
sh.wire(an, (an[0] + 7.62, an[1]), (an[0] + 15.24, an[1])); sh.junction((an[0] + 7.62, an[1]))
ca = C(sh, '4.7u', (an[0] + 7.62, an[1] + 3.81), ref_at=(an[0] + 9.525, an[1] + 2.54), val_at=(an[0] + 9.525, an[1] + 5.08))
gnd(sh, ca[2])
sh.label('VREG_AVDD', (an[0] + 15.24, an[1]), 0); flag(sh, (an[0] + 15.24, an[1]))

# ======================================================================================
# Flash, crystal, buttons, SWD (left of the chip)
# ======================================================================================
FX, FY = 152.4, 190.5
U6 = sh.symbol('Memory_Flash:W25Q128JVS', SYM['Memory_Flash:W25Q128JVS'], 'U6', 'W25Q128JVS', (FX, FY),
               fields=part('W25Q128JVSIQ', 'C97521', 'Winbond', '16 MB QSPI flash, SOIC-8 208 mil (as on the processor board)',
                           'Package_SO:SOIC-8_5.3x5.3mm_P1.27mm'),
               ref_at=(FX + 3.81, FY - 13.97), val_at=(FX + 3.81, FY - 16.51))
for n, net in {'1': 'QSPI_SS', '2': 'QSPI_SD1', '3': 'QSPI_SD2', '5': 'QSPI_SD0', '6': 'QSPI_SCLK',
               '7': 'QSPI_SD3', '4': 'GND', '8': '+3V3'}.items():
    stub(sh, U6, n, net, 5.08 if n not in ('4', '8') else 2.54)
decap(sh, '100n', FX + 17.78, FY - 10.16)
vres(sh, '10k', FX - 33.02, FY - 20.32, '+3V3', 'QSPI_SS')
# BOOTSEL
sw = sh.symbol('Switch:SW_Push', SYM['Switch:SW_Push'], 'SW1', 'BOOT', (FX - 12.7, FY + 25.4),
               fields=part('TS-1088R-02526', 'C455281', 'XKB Connection',
                           'Tactile switch, SMD: hold while plugging in USB (or tapping RUN) for the UF2 drive',
                           'Button_Switch_SMD:SW_SPST_TS-1088-xR025'),
               ref_at=(FX - 12.7, FY + 21.59), val_at=(FX - 12.7, FY + 29.21))
rb = R(sh, '1k', (FX - 25.4, FY + 25.4), rot=90, ref_at=(FX - 25.4, FY + 22.86), val_at=(FX - 25.4, FY + 27.94))
stub(sh, rb, 1, 'QSPI_SS'); sh.wire(rb[2], sw[1]); stub(sh, sw, 2, 'GND')
sw2 = sh.symbol('Switch:SW_Push', SYM['Switch:SW_Push'], 'SW2', 'RUN', (FX - 12.7, FY + 38.1),
                fields=part('TS-1088R-02526', 'C455281', 'XKB Connection', 'Tactile switch, SMD: reset (RUN low)',
                            'Button_Switch_SMD:SW_SPST_TS-1088-xR025'),
                ref_at=(FX - 12.7, FY + 34.29), val_at=(FX - 12.7, FY + 41.91))
stub(sh, sw2, 1, 'RUN', 7.62); stub(sh, sw2, 2, 'GND')
# crystal
XX, XY = FX - 7.62, FY + 58.42
X1 = sh.symbol('Device:Crystal_GND24', SYM['Device:Crystal_GND24'], 'Y1', '12MHz', (XX, XY),
               fields=part('ABM8-272-T3', 'C20625731', 'Abracon', 'Crystal 12 MHz, 3.2 x 2.5 mm (Pico 2 part)',
                           'Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm'),
               ref_at=(XX - 2.54, XY - 5.08), val_at=(XX + 2.54, XY - 5.08))
gnd(sh, X1[2])
c1 = C(sh, '15p', (XX - 7.62, XY + 5.08), ref_at=(XX - 13.335, XY + 3.81), val_at=(XX - 13.335, XY + 6.35))
sh.wire(X1[1], (XX - 7.62, XY), c1[1]); gnd(sh, c1[2]); sh.junction((XX - 7.62, XY))
sh.wire((XX - 7.62, XY), (XX - 12.7, XY)); sh.label('XIN', (XX - 12.7, XY), 180)
c2 = C(sh, '15p', (XX + 7.62, XY + 5.08), ref_at=(XX + 9.525, XY + 3.81), val_at=(XX + 9.525, XY + 6.35))
sh.wire(X1[3], (XX + 7.62, XY), c2[1]); gnd(sh, c2[2]); sh.junction((XX + 7.62, XY))
rx = R(sh, '1k', (XX + 15.24, XY), rot=90, ref_at=(XX + 15.24, XY - 2.54), val_at=(XX + 15.24, XY + 2.54))
sh.wire((XX + 7.62, XY), rx[1]); stub(sh, rx, 2, 'XOUT')
# SWD header
J9 = sh.symbol('Connector_Generic:Conn_01x03', SYM['Connector_Generic:Conn_01x03'], 'J9', 'SWD',
               (FX - 22.86, FY + 78.74), dnp=True,
               fields=part('', '', '', 'SWD, Pico order (SWCLK, GND, SWDIO): 1x3 2.54 mm, not fitted',
                           'Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical'),
               ref_at=(FX - 22.86, FY + 72.39), val_at=(FX - 22.86, FY + 86.36))
for n, net in ((1, 'SWCLK'), (2, 'GND'), (3, 'SWDIO')):
    stub(sh, J9, n, net, 5.08)

# ======================================================================================
# RM2 radio (Pico 2 W pins)
# ======================================================================================
RX, RY = 431.8, 251.46
sh.text('RM2 radio on the Pico 2 W\'s pins', (RX - 22.86, RY - 30.48), size=2.54)
U4 = sh.symbol(RM2[1], RM2, 'U4', 'RM2', (RX, RY),
               fields={'manufacturer': 'Raspberry Pi', 'manufacturer_pn': 'SC1169 (RMC20452T)', 'LCSC': 'C49451547',
                       'Description': 'Raspberry Pi RM2 (CYW43439 WiFi + Bluetooth), LCSC C49451547'},
               ref_at=(RX + 2.54, RY - 20.32), val_at=(RX + 2.54, RY - 22.86))
for n, net in {'12': 'WL_ON', '13': 'WL_ON', '9': 'WL_CS', '3': 'WL_CLK', '5': 'WL_DATA',
               '14': '+3V3', '16': '+3V3', '2': 'NC', '19': 'NC', '20': 'NC', '17': 'NC', '18': 'NC'}.items():
    stub(sh, U4, n, net, 5.08)
for n in ('1', '4', '7', '11', '15', '21'):
    pass
gnd(sh, (U4['1'][0], U4['1'][1] + 2.54)); sh.wire(U4['1'], (U4['1'][0], U4['1'][1] + 2.54))
sh.wire(*[U4[n] for n in ('1', '4', '7', '11', '15', '21')])
r470 = R(sh, '470', (RX - 20.32, U4['6'][1]), rot=90, ref_at=(RX - 22.86, U4['6'][1] - 2.54),
         val_at=(RX - 17.78, U4['6'][1] - 2.54))
sh.wire(r470[2], U4['6']); stub(sh, r470, 1, 'WL_DATA')
r10 = R(sh, '10k', (RX - 20.32, U4['10'][1]), rot=90, ref_at=(RX - 22.86, U4['10'][1] + 2.54),
        val_at=(RX - 17.78, U4['10'][1] + 2.54))
sh.wire(r10[2], U4['10']); stub(sh, r10, 1, 'WL_DATA')
# WL_GPIO0 LED
rl = R(sh, '1k', (RX + 20.32, U4['8'][1]), rot=90, ref_at=(RX + 20.32, U4['8'][1] - 2.54),
       val_at=(RX + 20.32, U4['8'][1] + 2.54))
sh.wire(U4['8'], rl[1])
dl = sh.symbol('Device:LED', SYM['Device:LED'], nxt('D'), 'Green', (RX + 30.48, U4['8'][1]), rot=180,
               fields=part('KT-0603YG', 'C2289', 'Hubei KENTO', 'Status LED on RM2 WL_GPIO0 (the Pico 2 W LED pin)',
                           'LED_SMD:LED_0603_1608Metric'),
               ref_at=(RX + 30.48, U4['8'][1] - 5.08), val_at=(RX + 30.48, U4['8'][1] - 2.54))
sh.wire(rl[2], dl[2]); stub(sh, dl, 1, 'GND')
for i, v in enumerate(['10u', '100n', '100n']):
    decap(sh, v, RX + 22.86 + 7.62 * i, RY + 15.24)
sh.text('GPIO23 WL_ON + BT_ON, GPIO24 gSPI DATA (DO through 470R, IRQ through 10k),\n'
        'GPIO25 CS, GPIO29 CLK, LED on WL_GPIO0: exactly the Pico 2 W, so the SDK\'s\n'
        'pico2_w board works as-is. WL_GPIO1/2 unused. VIN and VDDIO on +3V3.', (RX - 22.86, RY + 30.48))

# ======================================================================================
# Level shifter and outputs
# ======================================================================================
OX, OY = 482.6, 38.1
sh.text('Outputs: GPIO0-3 -> 74AHCT125 -> 33R; V+ fused from VIN', (OX - 76.2, OY - 7.62),
        size=2.54)
OUT_CONN = part('WJ15EDGRC-3.81-03P-14-00A', 'C8406', 'KANGNEX',
                'LED output: 3.81 mm pluggable terminal block header, right angle, 8 A '
                '(plug: WJ15EDGK-3.81-03P, C8413, takes 16-26 AWG). 1 = V+, 2 = DATA, 3 = GND',
                'Connector_Phoenix_MC:PhoenixContact_MC_1,5_3-G-3.81_1x03_P3.81mm_Horizontal')
PTC = part('2920L330/24MR', 'C720183', 'Littelfuse',
           'PTC resettable fuse, 3.3 A hold, 6.5 A trip, 24 V, 2920: one per output', 'Fuse:Fuse_2920_7451Metric')
units = [(1, 2, 1, 3), (2, 5, 4, 6), (3, 9, 10, 8), (4, 12, 13, 11)]   # unit, A, OE, Y
for k, (un, a, oe, yp) in enumerate(units):
    y = OY + 6.35 + 33.02 * k
    buf = sh.symbol(BUF[1], BUF, 'U5', '74AHCT125', (OX - 30.48, y), unit=un,
                    fields=part('SN74AHCT125PWR', 'C36365', 'Texas Instruments',
                                'Quad buffer, 3.3 V-friendly (TTL) inputs, 5 V outputs, TSSOP-14',
                                'Package_SO:TSSOP-14_4.4x5mm_P0.65mm'),
                    ref_at=(OX - 27.94, y - 5.08), val_at=(OX - 27.94, y + 5.08))
    stub(sh, buf, a, 'GP%d' % k, 5.08)
    stub(sh, buf, oe, 'GND')
    rr = R(sh, '33', (OX - 15.24, y), rot=90, ref_at=(OX - 15.24, y - 2.54), val_at=(OX - 15.24, y + 2.54))
    sh.wire(buf[yp], rr[1])
    J = sh.symbol('Connector:Screw_Terminal_01x03', SYM['Connector:Screw_Terminal_01x03'], 'J%d' % (3 + k),
                  'OUT%d' % (k + 1), (OX + 20.32, y), fields=OUT_CONN,
                  ref_at=(OX + 22.86, y - 6.35), val_at=(OX + 22.86, y + 6.35))
    sh.wire(rr[2], J[2])
    sh.wire(J[3], (OX + 10.16, J[3][1]), (OX + 10.16, J[3][1] + 5.08)); gnd(sh, (OX + 10.16, J[3][1] + 5.08))
    F = sh.symbol('Device:Polyfuse', SYM['Device:Polyfuse'], 'F%d' % (k + 1), '3.3A', (OX + 2.54, y - 7.62),
                  rot=90, fields=PTC, ref_at=(OX + 2.54, y - 11.43), val_at=(OX + 2.54, y - 9.525))
    sh.wire(F[1], (OX - 5.08, y - 7.62)); sh.label('VIN', (OX - 5.08, y - 7.62), 180)
    sh.wire(F[2], (OX + 10.16, y - 7.62), (OX + 10.16, J[1][1]), J[1])
pu = sh.symbol(BUF[1], BUF, 'U5', '74AHCT125', (OX - 71.12, OY + 50.8), unit=5,
               fields=part('SN74AHCT125PWR', 'C36365', 'Texas Instruments',
                           'Quad buffer, 3.3 V-friendly (TTL) inputs, 5 V outputs, TSSOP-14',
                           'Package_SO:TSSOP-14_4.4x5mm_P0.65mm'),
               ref_at=(OX - 67.31, OY + 43.18), val_at=(OX - 67.31, OY + 58.42))
stub(sh, pu, '14', '+5V_SHIFT'); stub(sh, pu, '7', 'GND')
decap(sh, '100n', OX - 58.42, OY + 50.8, '+5V_SHIFT')
sh.text('Outputs carry VIN (5 or 12 V), so the strip\'s voltage is the supply\'s.\n'
        '3.3 A per output (PTC), 10 A for the board in all.\n'
        'GPIO0-3 are one run of four pins: one PIO state machine.', (OX - 50.8, OY + 137.16))

# ======================================================================================
# I2C (STEMMA QT), spare header, power LED, holes
# ======================================================================================
HX, HY = 25.4, 345.44
sh.text('I2C (STEMMA QT), spare pins, power LED', (HX, HY), size=2.54)
QT = 'Connector_Generic_MountingPin:Conn_01x04_MountingPin'
J7 = sh.symbol(QT, SYM[QT], 'J7', 'STEMMA QT', (HX + 12.7, HY + 15.24),
               fields=part('SM04B-SRSS-TB(LF)(SN)', 'C160404', 'JST',
                           'STEMMA QT / Qwiic I2C socket: JST SH 4-pin 1.0 mm, side entry, SMD (as on the budget board)',
                           'Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal'),
               ref_at=(HX + 15.24, HY + 7.62), val_at=(HX + 15.24, HY + 10.16))
for n, net in ((1, 'GND'), (2, '+3V3'), (3, 'I2C_SDA'), (4, 'I2C_SCL')):
    stub(sh, J7, n, net, 5.08)
gnd(sh, J7['MP'])
vres(sh, '10k', HX + 33.02, HY + 15.24, '+3V3', 'I2C_SDA')
vres(sh, '10k', HX + 45.72, HY + 15.24, '+3V3', 'I2C_SCL')
sh.text('I2C0 on GPIO4 SDA / GPIO5 SCL (Pico defaults), 10k pull-ups:\nan RTC, a display, the knob board.',
        (HX, HY + 35.56))
J8 = sh.symbol('Connector_Generic:Conn_01x08', SYM['Connector_Generic:Conn_01x08'], 'J8', 'SPARE',
               (HX + 76.2, HY + 17.78), dnp=True,
               fields=part('', '', '', 'Spare pins, 1x8 2.54 mm, not fitted: GND, 3V3, GP6, GP7, GP8 (UART1 TX), '
                           'GP9 (UART1 RX), GP27 (ADC1), GP28 (ADC2)',
                           'Connector_PinHeader_2.54mm:PinHeader_1x08_P2.54mm_Vertical'),
               ref_at=(HX + 76.2, HY + 6.35), val_at=(HX + 76.2, HY + 31.75))
for n, net in enumerate(['GND', '+3V3', 'GP6', 'GP7', 'GP8', 'GP9', 'GP27', 'GP28'], 1):
    stub(sh, J8, n, net, 5.08)
sh.text('1 GND\n2 3V3\n3 GP6\n4 GP7\n5 GP8 / UART1 TX\n6 GP9 / UART1 RX\n7 GP27 / ADC1\n8 GP28 / ADC2',
        (HX + 83.82, HY + 33.02))
rpw = R(sh, '1k', (HX + 116.84, HY + 12.7), ref_at=(HX + 118.745, HY + 11.43), val_at=(HX + 118.745, HY + 13.97))
p3v3(sh, rpw[1])
dpw = sh.symbol('Device:LED', SYM['Device:LED'], nxt('D'), 'Green', (HX + 116.84, HY + 21.59), rot=90,
                fields=part('KT-0603YG', 'C2289', 'Hubei KENTO', '+3V3 present (green LED, 0603)',
                            'LED_SMD:LED_0603_1608Metric'),
                ref_at=(HX + 120.65, HY + 20.32), val_at=(HX + 120.65, HY + 22.86))
sh.wire(rpw[2], dpw[2]); gnd(sh, dpw[1])
for i in range(4):
    x = HX + 134.62 + 7.62 * i
    sh.symbol('Mechanical:MountingHole', SYM['Mechanical:MountingHole'], 'H%d' % (i + 1), 'M3', (x, HY + 12.7),
              fields={'Footprint': 'MountingHole:MountingHole_3.2mm_M3'}, in_bom=False,
              ref_at=(x - 1.27, HY + 8.89), val_at=(x - 1.27, HY + 17.78))

# ======================================================================================
# write files
# ======================================================================================
ls = S('lib_symbols')
for full in sorted(sh.lib):
    ls.append(sh.lib[full])
tree = S('kicad_sch', S('version', 20260306.0), S('generator', 'eeschema'), S('generator_version', '10.0'),
         S('uuid', ROOT), S('paper', 'A2'),
         S('title_block', S('title', 'LED mini board (RP2350A + RM2, 4 outputs, 5 V or 12 V)'),
           S('date', '2026-12-24'), S('rev', 'A'),
           S('comment', 1.0, 'Radio on the Pico 2 W pins; outputs fed from the board input')),
         ls)
tree += sh.items
tree.append(S('sheet_instances', S('path', '/', S('page', '1'))))
tree.append(S('embedded_fonts', Sym('no')))

os.makedirs(OUT_DIR, exist_ok=True)
with open(os.path.join(OUT_DIR, PROJECT + '.kicad_sch'), 'w') as f:
    f.write(sx.dump(tree) + '\n')

lib_sym = copy.deepcopy(RM2)
lib_sym[1] = 'RM2'
buf_sym = copy.deepcopy(BUF)
buf_sym[1] = '74AHCT125'
lib = S('kicad_symbol_lib', S('version', 20251024.0), S('generator', 'kicad_symbol_editor'),
        S('generator_version', '10.0'), lib_sym, buf_sym)
with open(os.path.join(OUT_DIR, PROJECT + '.kicad_sym'), 'w') as f:
    f.write(sx.dump(lib) + '\n')
with open(os.path.join(OUT_DIR, 'sym-lib-table'), 'w') as f:
    f.write('(sym_lib_table\n  (version 7)\n  (lib (name "%s")(type "KiCad")(uri "${KIPRJMOD}/%s.kicad_sym")'
            '(options "")(descr "RM2 radio module, 74AHCT125"))\n)\n' % (PROJECT, PROJECT))
with open(os.path.join(OUT_DIR, 'fp-lib-table'), 'w') as f:
    f.write('(fp_lib_table\n  (version 7)\n  (lib (name "%s")(type "KiCad")(uri "${KIPRJMOD}/%s.pretty")'
            '(options "")(descr "RM2 and RP2350 VREG inductor footprints"))\n)\n' % (PROJECT, PROJECT))
print('ok:', ', '.join('%s%d' % kv for kv in sorted(cnt.items())))
