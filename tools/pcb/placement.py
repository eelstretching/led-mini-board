# Placement, exec'd by build_pcb.py. Coordinates are mm from the board's top-left corner.

# ---- bottom edge: four output headers, a PTC right behind each
P1 = [2.9 + 13.0 * k for k in range(4)]          # pin 1 (V+) of OUT1..OUT4
HDR_Y = H - 8.0                                  # header pin row; the plug face is on the board edge
PTC_Y = H - 13.4
for k in range(4):
    place('J%d' % (k + 3), P1[k], HDR_Y, 0)
    place('F%d' % (k + 1), P1[k] + 3.39, PTC_Y, 180)   # pad 2 (to the header) right above pin 1
RAIL_Y, RAIL_W = PTC_Y, 3.0      # VIN rail: bottom layer, under the PTCs
TOPZ = PTC_Y - 3.02              # parts above the PTC band keep their courtyards above this

# ---- top edge, left to right: hole, USB-C, RM2, barrel jack, hole
place('H1', 3.2, 3.2)
place('H2', W - 3.2, 3.2)
place('J2', 11.05, 4.0, 180)                     # USB-C, opening up
RMX, RMY = 24.75, 8.45
place('U4', RMX, RMY, 0)                         # RM2, antenna at the top edge
place('J1', 40.5, 12.3, 180)                     # barrel jack, opening up; centre pin (VIN) at the back

# ---- RP2350
MX, MY = RMX - 3.4, 25.7        # WL_CS (pin 37) right under the RM2's CS (pin 9)
place('U1', MX, MY, 90)         # radio pins up, QSPI/USB/VREG left, GP0-9 + I2C down, XTAL/SWD/RUN right
# pins: top y MY-3.45, bottom MY+3.45, left x MX-3.45, right x MX+3.45 (0.4 mm pitch)

# radio: data resistors, RM2 decoupling (row between the RM2's bottom pads and the RP2350)
TOPROW = 18.6
place('R12', MX + 1.6, TOPROW, 0)        # 10k DATA -> IRQ (RM2 pin 10)
place('R11', 16.0, 15.4, 90)             # 470R DATA -> DO (RM2 pin 6, left side)
place('C28', RMX + 4.6, TOPROW, 0)       # RM2 pin 14 (3V3)
place('C29', 33.4, 13.6, 90)             # RM2 pin 16 (3V3)
place('C27', RMX + 6.6, 20.4, 0)         # 10u
place('C9', MX - 2.6, TOPROW, 0)         # pins 44/45
place('C20', MX - 0.6, TOPROW + 1.1, 0)  # +1V1 pin 39 (below C9's row: the CS track runs up at MX+0.4)
place('C10', MX - 0.6, TOPROW, 0)        # pin 38

# right side: decoupling, crystal
place('C11', MX + 5.6, MY - 2.8, 0)      # pin 30
place('C21', MX + 5.6, MY - 0.4, 0)      # +1V1 pin 23
place('C18', MX + 5.6, MY - 4.2, 0)      # 4.7u bulk 3V3
place('Y1', MX + 7.6, MY + 3.4, 0)
place('R10', MX + 6.6, MY + 1.1, 0)      # 1k in XOUT
place('C26', MX + 10.6, MY + 3.4, 90)    # XOUT-side load cap
place('C25', MX + 5.4, MY + 5.8, 0)      # XIN load cap
place('C12', MX + 4.85, MY + 2.4, 90)     # pin 20

# bottom: decoupling
place('C13', MX - 2.6, MY + 5.1, 0)      # pin 1
place('C14', MX + 1.6, MY + 5.1, 0)      # pin 11
place('C17', MX - 0.5, MY + 6.2, 0)      # spare 3V3

# left: VREG (pins 46-50), 3V3 (49, 53/54), flash (QSPI 55-60)
place('C23', 16.0, 19.9, 0)              # VREG_AVDD 4.7u
place('R7', 13.9, 19.9, 0)               # 33R 3V3 -> AVDD
place('L2', 16.0, 22.3, 90)
place('C22', 14.0, 22.3, 90)             # +1V1 4.7u
place('C19', 12.8, 22.3, 90)             # +1V1 100n
place('C16', 11.6, 22.3, 90)             # pin 49 (VREG_VIN)
place('C15', 10.4, 22.3, 90)             # pins 53/54
place('U6', 11.0, MY + 2.5, 0)           # flash: right column (VCC, SD3, SCLK, SD0) faces QSPI pins 55-57
place('C24', 11.0, 31.7, 0)
place('R8', 16.45, 28.9, 90)             # QSPI_SS pull-up
place('R9', 14.0, 31.7, 0)               # 1k to BOOT

# under the USB socket: CC and USB series resistors, I2C pull-ups, VBUS diode, LEDs
for i, r in enumerate(('R18', 'R19', 'R5', 'R3', 'R4', 'R6')):
    place(r, 7.4 + 1.05 * i, 10.4, 90)
place('D3', 9.5, 13.0, 0)                # VBUS -> VLOG
place('D5', 13.6, 13.0, 0)               # power LED
place('D4', 9.6, 15.8, 0)                # radio LED (WL_GPIO0)
place('R13', 12.6, 15.8, 0)
place('R20', 14.6, 15.8, 0)

# left edge: STEMMA QT (opening left), buttons
place('J7', 3.4, 13.4, -90)
place('SW1', 3.25, 20.2, 0)              # BOOT
place('SW2', 3.25, 24.0, 0)              # RUN

# ---- holes
place('H3', 3.2, TOPZ - 4.0)
place('H4', W - 3.2, TOPZ - 4.0)

# ---- power: jack -> C1 -> VIN; buck top right
place('C1', 39.2, 19.3, 180)             # pad 1 (VIN) on the right, under the jack's centre pin
place('U2', 48.6, 9.6, 0)
place('C4', 48.6, 12.4, 0)               # input cap straight across VIN (pin 3) and GND (pin 4)
place('C5', 51.5, 9.1, 90)               # BST
place('L1', 49.9, 15.8, 0)
place('C6', 50.6, 19.3, 0)
place('C7', 47.2, 19.3, 180)        # 3.3 V pad next to C6's
place('D1', 50.0, 24.3, -90)             # TVS, cathode (VIN) at the top
place('R2', 29.5, 22.6, 90)              # VIN sense divider
place('C3', 30.6, 22.6, 90)
place('R1', 31.7, 22.6, 90)
# in the gaps between the PTCs
place('D2', P1[1] + 9.9, PTC_Y, 90)      # VIN -> VLOG
place('C2', P1[2] + 9.9, PTC_Y, 90)      # VIN 10u

# ---- shifter (under C1), LDO and the 33R
place('U5', 37.0, 27.2, 0)
place('C30', 41.6, 25.4, 90)
for i, r in enumerate(('R14', 'R15', 'R16', 'R17')):
    place(r, 41.8 + 1.1 * i, 28.4, 90)
place('U3', 39.3, TOPZ - 2.6, 180)       # 5 V LDO for the shifter
place('C8', 43.4, TOPZ - 2.2, 90)        # its output cap

# ---- spare and SWD headers (not fitted), in a row above the PTC band
place('J8', 8.0, TOPZ - 1.9, 90)          # spare UART (not fitted)
place('J9', 29.8, TOPZ - 1.9, 90)

rest = [r for r in sorted(FP) if r not in placed]
if rest:
    print('to place:', ' '.join(rest))
for i, r in enumerate(rest):
    place(r, 70 + (i % 8) * 6, (i // 8) * 6)
