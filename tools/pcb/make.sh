#!/bin/sh
# make.sh WORKDIR : the whole layout flow, start to finish, into WORKDIR/led-mini-board.kicad_pcb
#   placement + hand-drawn power copper -> ground vias -> Freerouting -> finish.py (maze router for
#   whatever Freerouting left) -> more ground vias -> pours -> gndlink.py (ties cut-off ground pieces in)
# needs KiCad 10's python with numpy and PIL (python3-numpy, python3-pil)
set -e
T=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$(dirname "$T")"); D=$1
mkdir -p "$D"
kicad-cli sch export netlist --format kicadxml -o "$D/net.xml" "$R/led-mini-board.kicad_sch" >/dev/null
for s in a b c; do cp "$R/led-mini-board.kicad_pro" "$D/$s.kicad_pro"; done
cp "$R/led-mini-board.kicad_pro" "$D/led-mini-board.kicad_pro"; cp "$R/led-mini-board.kicad_dru" "$D/"
sed "s|\${KIPRJMOD}|$R|" "$R/fp-lib-table" > "$D/fp-lib-table"
BH=${BH:-54} kpy "$T/build_pcb.py" "$D/net.xml" "$D/a.kicad_pcb"
kpy "$T/gndvias.py" "$D/a.kicad_pcb" "$D/b.kicad_pcb" | tail -1
sh "$T/route.sh" "$D/b.kicad_pcb" "$D/c.kicad_pcb"
# finish what Freerouting left, then ground: vias, pours, tie in cut-off pieces; repeat while the
# maze router's rip-ups keep moving things
cp "$D/c.kicad_pcb" "$D/i0.kicad_pcb"
for k in 0 1 2 3 4; do
  for s in i$k h$k g$k p$k i$((k+1)); do cp "$R/led-mini-board.kicad_pro" "$D/$s.kicad_pro"; done
  kicad-cli pcb drc -o "$D/i$k.rpt" "$D/i$k.kicad_pcb" >/dev/null || true
  kpy "$T/finish.py" "$D/i$k.kicad_pcb" "$D/i$k.rpt" "$D/h$k.kicad_pcb" | grep -v explored
  kpy "$T/gndvias.py" "$D/h$k.kicad_pcb" "$D/g$k.kicad_pcb" | tail -1
  kpy "$T/pours.py" "$D/g$k.kicad_pcb" "$D/p$k.kicad_pcb" | tail -1
  kpy "$T/gndlink.py" "$D/p$k.kicad_pcb" "$D/i$((k+1)).kicad_pcb"
  kicad-cli pcb drc -o "$D/n.rpt" "$D/i$((k+1)).kicad_pcb" >/dev/null || true
  grep -q "Found 0 unconnected" "$D/n.rpt" && break
done
cp "$D/i$((k+1)).kicad_pcb" "$D/led-mini-board.kicad_pcb"
kicad-cli pcb drc --severity-all -o "$D/drc.rpt" "$D/led-mini-board.kicad_pcb" >/dev/null || true
grep Found "$D/drc.rpt"
