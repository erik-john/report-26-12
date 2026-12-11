"""Range-Based Peak Hold and Exception Reporting, no external dependencies."""
import math
NS=1_000_000_000

class PeakHoldEngine:
    def __init__(self, config):
        self.c=config.copy()
        self.duration=config['window']*NS
        self.start=self.last_time=0
        self.reference=self.reference_time=None
        self.active=None
        self.extreme=None
        self._clear_window()

    def _clear_window(self):
        self.count=self.valid=self.normal_count=self.invalid=self.outside=self.exceptions=0
        self.window_max=None

    def reset_reference(self):
        # Reset just the hold; keep the current window's exception evidence and alarm episode.
        self.reference=self.reference_time=None
        self.normal_count=0
        self.window_max=None

    def _record(self, kind, value, t, **extra):
        return dict(type=kind,value=value,timestamp_ns=t,normal_reference=self.reference,
                    reference_timestamp_ns=self.reference_time,window_start_ns=self.start,**extra)

    def _close(self,end,partial=False):
        result=[]
        expected=self.c['rate']*self.c['window']
        incomplete=not partial and self.count!=expected
        common=dict(window_end_ns=end,sample_count=self.count,expected_samples=expected,normal_count=self.normal_count,
                    invalid_count=self.invalid,exception_count=self.exceptions,partial_window=partial)
        if not self.valid:
            result.append(self._record('DATA_UNAVAILABLE',None,end,quality='BAD',**common))
        elif self.invalid or incomplete:
            result.append(self._record('DATA_QUALITY',None,end,quality='PARTIAL',**common))
        if not self.exceptions and self.normal_count:
            result.append(self._record('NORMAL',self.reference,end,quality='PARTIAL' if partial or self.invalid or self.outside or incomplete else 'GOOD',
                window_max=self.window_max,held_from_previous_window=self.reference_time<self.start,**common))
        # No normal record for a window containing an enabled exception, even if an episode update was suppressed.
        self._clear_window()
        return result

    def advance(self,t):
        if type(t) is not int or t<self.last_time: raise ValueError('Timestamps must be nondecreasing integer nanoseconds')
        records=[]
        while t>=self.start+self.duration:
            end=self.start+self.duration
            records.extend(self._close(end)); self.start=end
        self.last_time=t
        return records

    def add(self,t,value):
        records=self.advance(t)
        self.count+=1
        if type(value) not in (int,float) or not math.isfinite(value):
            self.invalid+=1
            return records
        self.valid+=1
        x=float(value)
        if self.c['lower']<=x<=self.c['upper']:
            self.active=self.extreme=None
            self.normal_count+=1
            self.window_max=x if self.window_max is None else max(self.window_max,x)
            if self.reference is None or x>self.reference:
                self.reference,self.reference_time=x,t
            return records
        self.outside+=1
        kind='LOWER_EXCEPTION' if x<self.c['lower'] else 'UPPER_EXCEPTION'
        enabled=self.c['enable_lower'] if kind=='LOWER_EXCEPTION' else self.c['enable_upper']
        if not enabled:
            self.active=self.extreme=None
            return records  # Disabled out-of-range readings never enter the normal reference.
        self.exceptions+=1
        entry=self.active!=kind
        worse=not entry and (x<self.extreme if kind=='LOWER_EXCEPTION' else x>self.extreme)
        if entry or worse:
            self.extreme=x
        self.active=kind
        if self.c['policy']=='every_sample' or entry or worse:
            records.append(self._record(kind,x,t,quality='GOOD',reason='ENTRY' if entry else 'NEW_EXTREME' if worse else 'SAMPLE'))
        return records

    def flush(self,t):
        records=self.advance(t)
        if self.count:
            records.extend(self._close(t,partial=True))
            self.start=t
        return records
