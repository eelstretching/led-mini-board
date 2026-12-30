#!/bin/sh
# route.sh BOARD.kicad_pcb OUT.kicad_pcb : autoroute the signals with Freerouting 1.9.0.
# Hand-drawn copper is frozen (protect), GND is left to the pours and the ground vias.
set -e
B=$1; O=$2; D=$(dirname "$B"); T=$(dirname "$0")
FR=${FREEROUTING_JAR:-$D/fr19.jar}
kpy "$T/dsn.py" "$B" "$D/r.dsn"
python3 - "$D/r.dsn" <<'PY'
import re, sys
p = sys.argv[1]; s = open(p).read()
# freeze the hand-drawn copper (VIN, the strand + feeds, ground); on a re-run (CONTINUE=1) leave
# the router's own earlier tracks movable so it can rip them up to finish the job
import os
keep = ('(net /VIN)', '(net "Net-(J', '(net GND)')
s = '\n'.join(l.replace('(type route)', '(type protect)')
              if os.environ.get('CONTINUE') != '1' or any(k in l for k in keep) else l
              for l in s.split('\n'))
# GND goes in a class of its own that the router ignores (-inc): it is left to the pours and
# the hand-placed ground vias, which stay in the wiring as fixed obstacles
s = re.sub(r'(\(class kicad_default[^(]*?) GND(?=[\s)])', r'\1', s)
i = s.index('(class kicad_default')
s = s[:i] + '(class GNDX GND (circuit (use_via "Via[0-1]_600:300_um")) (rule (width 300) (clearance 150)))\n    ' + s[i:]
open(p, 'w').write(s)
PY
xvfb-run -a java -jar "$FR" -de "$D/r.dsn" -do "$D/r.ses" -mp ${PASSES:-30} -inc GNDX > "$D/fr.log" 2>&1 || true
tail -3 "$D/fr.log"
kpy "$T/dsn.py" "$B" "$D/r.ses" "$O"
