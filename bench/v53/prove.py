"""Bounded digital release check. Prove each cycle after the initial clear."""
import tempfile,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'test'))
from prove_v2 import instrument, run

with tempfile.TemporaryDirectory() as d:
    # AUTO remains enabled. Even arbitrary prior program and state must
    # respect the four-stage holdoff in the sampled digital model.
    lane=instrument().replace('output safe,','output blocked, input cs, output assumptions, output safe,')
    lane=lane.replace('endmodule','assign blocked = !oe[3]; assign assumptions = recover && guarded && pads[0]==cs; endmodule')
    sat='sat -seq 5 -set assumptions 1 -set-at 1 cs 1 -prove blocked 1 '
    report=run(Path(d),lane,sat+'-verify\n')
    assert 'SUCCESS!' in report
    mutant=lane.replace('!recover || grant[3]','!recover || grant[2]')
    assert 'model found: FAIL!' in run(Path(d),mutant,sat+'-falsify\n')
    print('PASS clear sample and four subsequent samples held off. Earlier re-enable fails.')
