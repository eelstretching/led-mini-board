#!/bin/sh
# make.sh WORKDIR : the whole layout flow, start to finish, into WORKDIR/led-mini-board.kicad_pcb
#   placement + hand-drawn power copper -> ground vias -> Freerouting -> more ground vias -> pours
set -e
T=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$(dirname "$T")"); D=$1
mkdir -p "$D"
kicad-cli sch export netlist --format kicadxml -o "$D/net.xml" "$R/led-mini-board.kicad_sch" >/dev/null
for s in a b c d; do cp "$R/led-mini-board.kicad_pro" "$D/$s.kicad_pro"; done
cp "$R/led-mini-board.kicad_pro" "$D/led-mini-board.kicad_pro"; cp "$R/led-mini-board.kicad_dru" "$D/"
sed "s|\${KIPRJMOD}|$R|" "$R/fp-lib-table" > "$D/fp-lib-table"
BH=${BH:-52} kpy "$T/build_pcb.py" "$D/net.xml" "$D/a.kicad_pcb"
kpy "$T/gndvias.py" "$D/a.kicad_pcb" "$D/b.kicad_pcb" | tail -1
sh "$T/route.sh" "$D/b.kicad_pcb" "$D/c.kicad_pcb"
kpy "$T/gndvias.py" "$D/c.kicad_pcb" "$D/d.kicad_pcb"
kpy "$T/pours.py" "$D/d.kicad_pcb" "$D/led-mini-board.kicad_pcb"
kicad-cli pcb drc --severity-all -o "$D/drc.rpt" "$D/led-mini-board.kicad_pcb" >/dev/null || true
grep Found "$D/drc.rpt"
