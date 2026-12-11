"""Repeatable scalar current source; not a raw AC waveform."""
import math
import random

class CurrentSimulator:
    def __init__(self, seed=48):
        self.rng = random.Random(seed)

    def sample(self, elapsed_s):
        phase = elapsed_s % 12
        load = 2 if phase < 2 else 8 if phase < 5 else 13 if phase < 9 else 6
        # A short load peak to demonstrate why max matters.
        peak = 7 if 6.20 <= phase < 6.24 else 0
        return round(load + peak + .3 * math.sin(2*math.pi*5*elapsed_s)
                     + self.rng.gauss(0, .12), 4)

class SensorSimulator:
    """Synthetic, repeatable scalar or single-axis vibration signal per measurement."""
    def __init__(self, sensor, seed=48):
        self.sensor = sensor
        self.rng = random.Random(seed)
        self.current = CurrentSimulator(seed)

    def sample(self, t):
        if self.sensor == 'current': return self.current.sample(t)
        p = t % 60
        if self.sensor == 'voltage':
            value = 230 + .7*math.sin(2*math.pi*1.4*t) + self.rng.gauss(0,.25)
            if 4.42 <= t % 12 < 4.48: value -= 19
        elif self.sensor == 'vibration':
            phase = t % 12
            amplitude = .6 if phase < 5 else .95 if phase < 9 else .4
            value = amplitude*math.sin(2*math.pi*320*t)+.15*math.sin(2*math.pi*1250*t)+self.rng.gauss(0,.04)
            if 6.2 <= phase < 6.2005: value += 2.8
        elif self.sensor == 'temperature':
            value = 25+.06*p+.12*math.sin(p/3)+(.7 if 32<=p<42 else 0)
        elif self.sensor == 'humidity':
            value = 45+.05*p+.35*math.sin(p/4)+(3 if p>=35 else 0)
        else: raise ValueError('Unknown sensor')
        return round(value,4)
