# kpy tools/pcb/dsn.py BOARD.kicad_pcb OUT.dsn   (export)   |   kpy tools/pcb/dsn.py BOARD IN.ses OUT.kicad_pcb (import)
import sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
if sys.argv[2].endswith('.dsn'):
    ok = pcbnew.ExportSpecctraDSN(b, sys.argv[2])
    print('export', ok)
else:
    keep = []
    for i in range(len(b.Tracks())):
        t = b.Tracks()[i]
        if t.GetNetname() == 'GND' and False:
            keep.append(t.Duplicate())
    ok = pcbnew.ImportSpecctraSES(b, sys.argv[2])
    for t in keep:
        b.Add(t)
    print('kept', len(keep), 'GND items')
    print('import', ok)
    pcbnew.SaveBoard(sys.argv[3], b, True)
