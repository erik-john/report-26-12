"""Deterministic synthetic scalar inputs; no physical CNC model or waveform filtering."""
import math
import random
from sensors import PROFILES

class SensorSimulator:
    def __init__(self,sensor,seed=48,scenario='exceptions'):
        self.sensor=sensor
        self.rng=random.Random(seed)
        self.scenario=scenario
    def sample(self,t):
        # Each 12 s cycle shows hold, a smaller normal reading, upper and lower events.
        phase=t%12
        p=PROFILES[self.sensor]; lo,hi=p['lower'],p['upper']; span=hi-lo
        f=.60 if phase<2 else .28 if phase<5 else .45 if phase<8 else .84 if phase<10 else .35
        value=lo+span*(f+.035*math.sin(2*math.pi*.8*t)+self.rng.uniform(-.02,.02))
        # Exact 20, 28, 14 for the current example; wide enough for default slow sensors.
        high,low=(28,14) if self.sensor=='current' else (hi+.35*span,lo-.30*span)
        if self.sensor=='vibration': low=lo/2
        if self.scenario=='exceptions':
            # Single-sample exceptions at low rates, short bursts at high rates.
            if 5<=phase<5.08: value=high
            if 9<=phase<9.08: value=low
        if self.sensor=='current' and phase<2: value=min(20,value) if phase!=0 else 20
        return round(value,4)
