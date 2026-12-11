"""Sensor profiles, shared reduction interface and algorithm implementations."""
from decimal import Decimal
import math
from engine import NS, WindowEngine

PROFILES = {
    'current': dict(label='Current', unit='A', sensor_id='CUR-01', algorithm='TWA', section='3.7', rate=100, window=1, max_rate=1000),
    'voltage': dict(label='Voltage', unit='V', sensor_id='VOLT-01', algorithm='TWA', section='4.7', rate=100, window=1, max_rate=1000),
    'vibration': dict(label='Vibration', unit='m/s²', sensor_id='VIB-01', algorithm='FE', section='5.7', rate=12800, window=1, max_rate=25600),
    'temperature': dict(label='Temperature', unit='°C', sensor_id='TEMP-01', algorithm='DF', section='6.7', rate=1, deadband=0.5, heartbeat=10, max_rate=1000),
    'humidity': dict(label='Humidity', unit='% RH', sensor_id='HUM-01', algorithm='DF', section='7.7', rate=1, deadband=2.0, heartbeat=10, max_rate=1000),
}

class FeatureWindow:
    """Non-overlapping, uniformly sampled 1-second blocks; no FFT of partial blocks."""
    def __init__(self, rate):
        try:
            import numpy as np
        except ImportError as exc:
            raise ValueError('Vibration requires NumPy. Run python -m pip install -r requirements.txt') from exc
        self.np = np
        self.rate = rate
        self.start = self.last_time = 0
        self.samples = []

    def _close(self, end, partial=False):
        np = self.np
        x = np.asarray(self.samples, dtype=float)
        invalid = int((~np.isfinite(x)).sum())
        good = x.size == self.rate and invalid == 0 and not partial
        r = dict(window_start_ns=self.start, window_end_ns=end, partial_window=partial,
                 sample_count=int(x.size)-invalid, expected_samples=self.rate,
                 invalid_count=invalid, sample_rate_hz=self.rate, quality='GOOD' if good else 'BAD')
        if good:
            x = x - x.mean()
            rms = float(np.sqrt(np.mean(x*x)))
            peak = float(np.max(np.abs(x)))
            kurtosis = dominant = None
            if rms > 1e-12:
                kurtosis = float(np.mean((x/rms)**4))
                magnitude = np.abs(np.fft.rfft(x*np.hanning(x.size)))
                dominant = float(np.fft.rfftfreq(x.size, 1/self.rate)[1+np.argmax(magnitude[1:])])
            r.update(rms=rms, peak=peak, peak_to_peak=float(np.ptp(x)),
                     kurtosis_pearson=kurtosis, dominant_frequency_hz=dominant)
        else:
            r['reason'] = 'INCOMPLETE_OR_INVALID_BLOCK'
        self.samples.clear()
        return r

    def advance(self, ts):
        if ts < self.last_time: raise ValueError('timestamps must be nondecreasing')
        rows = []
        while ts >= self.start + NS:
            end = self.start + NS
            rows.append(self._close(end))
            self.start = end
        self.last_time = ts
        return rows

    def add(self, ts, value):
        rows = self.advance(ts)
        try: x = float(value)
        except (ValueError, TypeError): x = float('nan')
        self.samples.append(x)
        return rows

    def flush(self, ts):
        rows = self.advance(ts)
        if self.samples:
            end = min(self.start+NS, max(ts,self.last_time+1))
            rows.append(self._close(end, partial=True))
            self.start = self.last_time = end
        return rows

class DeadbandEngine:
    """Section 6.7/7.7: absolute deadband versus last reported value, then heartbeat."""
    def __init__(self, delta, heartbeat, humidity=False):
        self.delta = Decimal(str(delta)); self.heartbeat_ns = round(heartbeat*NS)
        self.last_value = self.last_report = None
        self.last_time = 0
        self.humidity = humidity
    def add(self, ts, value):
        if ts < self.last_time: raise ValueError('timestamps must be nondecreasing')
        self.last_time = ts
        try: x = float(value)
        except (TypeError, ValueError): x = float('nan')
        if not math.isfinite(x) or (self.humidity and not 0 <= x <= 100):
            return []  # Production quality reporting is a separate channel.
        d = Decimal(str(x))
        if self.last_value is None: reason = 'INITIAL'
        elif abs(d-self.last_value) > self.delta: reason = 'CHANGE'
        elif ts-self.last_report >= self.heartbeat_ns: reason = 'HEARTBEAT'
        else: return []
        self.last_value, self.last_report = d, ts
        return [dict(timestamp_ns=ts, value=x, reason=reason, quality='GOOD')]
    def flush(self, ts): return []

def create_engine(sensor, rate=None, window=None, deadband=None, heartbeat=None):
    if not isinstance(sensor,str) or sensor not in PROFILES: raise ValueError('Unknown sensor type')
    p = PROFILES[sensor]
    rate = p['rate'] if rate is None else rate
    if type(rate) is not int or not 1 <= rate <= p['max_rate']:
        raise ValueError(f"Input rate must be an integer from 1 to {p['max_rate']}")
    cfg = dict(sensor=sensor, rate=rate, algorithm=p['algorithm'])
    if p['algorithm']=='TWA':
        window = p['window'] if window is None else window
        cfg['window'] = window
        return WindowEngine(rate, window), cfg
    if p['algorithm']=='FE':
        if rate < 3000: raise ValueError('Vibration simulator requires at least 3000 Hz to resolve its 1250 Hz component')
        if window is not None and (type(window) is not int or window != 1): raise ValueError('Vibration uses a fixed 1-second block')
        cfg['window'] = 1
        return FeatureWindow(rate), cfg
    deadband = p['deadband'] if deadband is None else deadband
    heartbeat = p['heartbeat'] if heartbeat is None else heartbeat
    for name,value,maximum in [('deadband',deadband,1000),('heartbeat',heartbeat,3600)]:
        if type(value) not in (int,float) or not math.isfinite(value) or not 0 < value <= maximum:
            raise ValueError(f'{name} must be positive and at most {maximum}')
    cfg.update(deadband=deadband,heartbeat=heartbeat)
    return DeadbandEngine(deadband,heartbeat,sensor=='humidity'), cfg
