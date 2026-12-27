# led-mini-board

An RP2350 board meant for small LED installations, up to four strands: Lisa's glass trees, the
model houses, anything indoors that's too small for a processor board and an output board.

It's a board of its own, not a Pico carrier: USB-C for programming and serial, an RM2 radio, four
3-wire LED outputs, and one power input that feeds the strips directly, so it drives **5 V or 12 V
pixels**, whichever supply you plug in. The radio is wired exactly like a Pico 2 W's, so firmware
built for `pico2_w` runs on it unchanged.

Status: **schematic done (ERC clean), waiting for review before layout.** No PCB yet.

![Schematic](docs/schematic.png)

[Schematic PDF](docs/schematic.pdf) · [BOM](docs/bom.csv)

## What's on it

| Block | Parts |
|---|---|
| MCU | RP2350A (QFN-60), 16 MB W25Q128JV flash, 12 MHz crystal, the RP2350's own 1.1 V regulator (3.3 uH Abracon inductor, as Raspberry Pi specifies) |
| Radio | RM2 (CYW43439 WiFi + Bluetooth), LCSC C49451547 |
| USB | USB-C (HRO TYPE-C-31-M-12, the processor board's), 5.1k CC pull-downs, 27R series on D+/D- |
| Power in | 5.5 x 2.1 mm barrel jack (centre positive) for a stock wall supply |
| Outputs | 4 x 3-pin pluggable terminal blocks: V+, DATA, GND |
| Level shifter | 74AHCT125 on 5 V, fed by GPIO0-3, 33R series per output |
| Protection | 3.3 A PTC per output, SMBJ15A TVS on the input, Schottky diodes keeping USB and VIN apart |
| Extras | STEMMA QT / Qwiic socket (I2C0), VIN sense on ADC0, BOOT and RUN buttons, power LED, radio LED, spare-UART and SWD footprints (not fitted) |

## Pin map

| GPIO | Use |
|---|---|
| 0-3 | LED outputs OUT1-OUT4, through the 74AHCT125 (one run of four pins: one PIO state machine) |
| 4, 5 | I2C0 SDA, SCL: the STEMMA QT socket J7, 10k pull-ups |
| 6, 7 | not connected |
| 8, 9 | J8 spare UART (UART1 TX, RX: the board header's default UART) |
| 10-22 | not connected |
| 23 | RM2 WL_ON + BT_ON |
| 24 | RM2 gSPI DATA (DO through 470R, IRQ through 10k) |
| 25 | RM2 gSPI CS |
| 26 | VIN sense: VIN x 22k / 122k (15 V reads 2.7 V) |
| 27, 28 | not connected |
| 29 | RM2 gSPI CLK |

GPIO 23/24/25/29 and the LED on the radio's WL_GPIO0 are the Pico 2 W's, which is why `pico2_w`
builds just work. `firmware/boards/led_mini_board.h` is that board with 16 MB of flash, the UART
moved off GPIO0/1 and a few names for this board's pins; use it once there's firmware that needs
the extra flash (OTA, for example).

## Power

One input, **5 V or 12 V** (4.5-15 V): **J1, a 5.5 x 2.1 mm barrel jack** (centre positive, the
standard for wall supplies), so a stock 5 V or 12 V brick plugs straight in.

- **The strips get VIN directly.** Each output's V+ is VIN through its own 3.3 A PTC fuse, so 5 V
  pixels need a 5 V supply and 12 V pixels a 12 V one. Nothing on the board converts it.
- **The logic runs from VIN or USB**, whichever is there. Each comes in through its own B5819W
  Schottky onto VLOG, so a 12 V supply can never reach the USB port, and USB never feeds the
  strips. With USB alone the board programs and runs (radio included), but the outputs have no
  power: plug in the LED supply for that.
- **3.3 V** comes from an AP63203 buck (3.8-32 V in, 2 A). It runs close to 100% duty, so it
  still makes 3.3 V from USB's 5 V minus a diode, about 4.5 V. That's why it's a buck straight to
  3.3 V, not a 5 V buck: a 5 V buck would have nothing to work with on a 5 V supply.
- **5 V for the level shifter** comes from an HT7550 LDO (30 V in, 100 mV dropout). On a 12 V
  supply it gives 5 V; on a 5 V supply it gives about 4.6 V, which is still a solid "high" for 5 V
  pixels (they need 3.5 V). The shifter draws a few mA, so the LDO stays cool even at 12 V.
- A 220 uF bulk capacitor and the TVS sit at the input.

### Current limits (to print on the silkscreen)

- **3.3 A per output** (the PTC's hold current; it trips at about twice that and resets when it
  cools). The 3.81 mm terminal blocks are rated 8 A.
- **8 A for the whole board** through the barrel jack (CUI PJ-063AH, rated 24 V 8 A); in practice
  the wall supply's rating is the limit.

What that means in pixels: a 5 V WS2812-type pixel draws up to about 60 mA at full white, so one
output carries about 55 pixels at full white, or 550 at a tenth of that. A typical 5 V 4 A wall
supply runs a glass tree or a model house with lots of room to spare; at the board's 8 A, 2,000
pixels average 4 mA each, about 7% of full white. A white-heavy scene at full brightness on 2,000
pixels would want 120 A, which no small board carries, so keep a brightness cap in firmware sized
to the supply. 12 V strips draw about a third of the current for the same light.

A reversed supply shorts through the TVS into the supply's own current limit; the logic is
protected by its diodes. The strips themselves won't like a reversed supply, so keyed plugs help.

## Connectors

Power comes in on a barrel jack. The LED wiring is screw-down pluggable terminal blocks: no crimp tool, takes ferrules, and the
plug comes off so a prop can be unplugged from its board.

| Ref | What | Header (on the board) | Plug (on the wire) |
|---|---|---|---|
| J1 | Power in: barrel jack, centre = +V | CUI PJ-063AH (LCSC C22434582), 5.5 x 2.1 mm | any 5.5 x 2.1 mm wall supply |
| J3-J6 | OUT1-OUT4: 1 = V+, 2 = DATA, 3 = GND | KANGNEX WJ15EDGRC-3.81-03P (C8406) | WJ15EDGK-3.81-03P (C8413), 16-26 AWG |
| J2 | USB-C | HRO TYPE-C-31-M-12 (C165948) | |
| J7 | STEMMA QT / Qwiic: GND, 3V3, SDA, SCL | JST SM04B-SRSS-TB (C160404) | ready-made Qwiic cables |
| J8 | Spare UART (not fitted): GND, 3V3, GP8 TX, GP9 RX | 1x4 2.54 mm | |
| J9 | SWD (not fitted): SWCLK, GND, SWDIO | 1x3 2.54 mm, Pico order | |

## JLCPCB parts: basic first

Every part is a JLCPCB basic or preferred part where one does the job (no extended-part fee,
always loaded), checked against [CDFER/JLCPCB-Kicad-Library](https://github.com/CDFER/JLCPCB-Kicad-Library)
on 2026-12-26. These 14 lines stay extended, because the basic/preferred list has nothing that fits:

| Part | Why it stays extended |
|---|---|
| RP2350A, RM2 | the only source |
| AP63203 3.3 V buck | no basic buck runs from USB's 5 V (3.8 V min) up to 24 V; the basic ones need 5.5-6 V in |
| 3.9 uH buck inductor, RP2350 VREG inductor | the basic list has no power inductors (signal parts only, 50 mA max); the VREG one is Raspberry Pi's part |
| 220 uF bulk cap | no electrolytics on the basic list |
| 2920 PTCs | no resettable fuses on the basic list |
| SN74AHCT125 | no basic 5 V buffer with 3.3 V-friendly inputs; SN74LVC4245A (preferred, 24 pins, 8 channels) would work if we want one fewer extended part |
| ABM8-272-T3 crystal, 27R USB resistors | Raspberry Pi's tested values; the basic X322512MSB4SI (C9002, 20 pF load) and 22R would save two fees but leave Pi's reference core |
| Barrel jack, USB-C, output headers, Qwiic socket | the basic list has no connectors at all (only two tactile buttons) |

## Layout

52.5 x 54 mm, two layers, every part on the top for JLC assembly. The width is set by the four
3.81 mm output headers along the bottom edge (13 mm apart); everything else packs in above them:

- Top edge: USB-C (left), the RM2 with its antenna over a copper-free cut-out in the middle,
  the barrel jack (right) with the 3.3 V buck beside it.
- Middle: the RP2350A with its decoupling, crystal and the regulator inductor around it, flash on
  the left, the 74AHCT125 and the 5 V LDO on the right. BOOT and RUN buttons and the Qwiic socket on
  the left edge.
- Bottom: a 3.3 A PTC above each output header. VIN comes from the jack on a wide top-layer track,
  drops to a 3 mm bottom-layer rail that runs under all four PTCs, and each PTC feeds its header's
  pin 1 straight down. Ground is poured on both layers, with a via next to every ground pad.
- Signals are 0.127 mm (5 mil) with 0.127 mm clearance, inside JLC's standard 2-layer rules; power
  nets are wider (see the net classes in `led-mini-board.kicad_pro`).
- Bottom silkscreen: board name and revision in the antenna cut-out, the LED guy, the power input
  and each output's `+ D -`.

The board is built by script, start to finish (KiCad 10 and Freerouting 1.9.0):

```sh
FREEROUTING_JAR=~/freerouting-1.9.0.jar sh tools/pcb/make.sh /tmp/mini   # -> /tmp/mini/led-mini-board.kicad_pcb, drc.rpt
```

`build_pcb.py` places the parts (`placement.py`), draws the power copper by hand (`power.py`) and
the silkscreen (`silk.py`); `gndvias.py` adds the ground vias, `route.sh` runs Freerouting on the
signals, `finish.py` (a small maze router with rip-up) finishes what Freerouting leaves and clears
rule violations, `pours.py` pours the ground with stitching vias, and `gndlink.py` ties in any
piece of ground the pours left cut off. `make.sh` repeats the last four until nothing is left.
Freerouting isn't deterministic, so each run comes out a little different; `finish.py` and
`gndlink.py` need numpy and PIL in KiCad's python. Change those scripts and rerun rather than
editing the board in KiCad.

## Files

- `led-mini-board.kicad_sch` - the schematic (KiCad 10)
- `led-mini-board.kicad_sym`, `led-mini-board.pretty/` - the RM2 symbol and footprint (from
  rp2350b-rm2-reference), the 74AHCT125 symbol, and the RP2350 regulator inductor footprint
  (from Raspberry Pi's reference design)
- `tools/build_schematic.py` - generates the schematic. It is the source: make changes there and
  regenerate (hand edits in KiCad get overwritten).
- `led-mini-board.kicad_pcb` - the layout, generated by `tools/pcb/make.sh`
- `firmware/boards/led_mini_board.h` - pico-sdk board header
- `docs/` - schematic PDF and PNG, BOM

To regenerate: `KICAD_SYMBOL_DIR=/usr/share/kicad/symbols python3 tools/build_schematic.py`, then
`kicad-cli sch erc led-mini-board.kicad_sch`.
