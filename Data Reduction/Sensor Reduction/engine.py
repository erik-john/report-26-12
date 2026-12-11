"""Fixed 1 s processing, independent send and observed-range timers."""
import math
NS=1_000_000_000

class PeakHoldEngine:
    def __init__(self, config):
        self.c=config.copy()
        self.duration=NS
        self.start=self.last_time=0
        self.next_send=config['send_interval']*NS
        self.next_limit=config['limit_interval']*NS
        self.reference=self.reference_time=None
        self.active=self.extreme=None
        self.dynamic_lower=config['lower']; self.dynamic_upper=config['upper']
        self.limit_updates=0; self.last_limit_time=None; self.last_limit_count=0
        self._clear_limits(); self._clear_send(); self._clear_window()

    def _clear_limits(self):
        self.limit_min=self.limit_max=self.limit_max_time=None
        self.limit_count=0

    def _clear_send(self):
        self.send_normal_count=0; self.send_max=None
        self.send_count=self.send_invalid=self.send_exceptions=0

    def _clear_window(self):
        self.count=self.valid=self.normal_count=self.invalid=self.outside=self.exceptions=0
        self.window_max=self.window_max_time=None

    def reset_reference(self):
        self.reference=self.reference_time=None
        self.normal_count=0; self.window_max=self.window_max_time=None
        self.send_normal_count=0; self.send_max=None

    def _record(self, kind, value, t, **extra):
        return dict(type=kind,value=value,timestamp_ns=t,normal_reference=self.reference,
                    reference_timestamp_ns=self.reference_time,window_start_ns=self.start,
                    dynamic_lower=self.dynamic_lower,dynamic_upper=self.dynamic_upper,**extra)

    def _close(self,end):
        result=[]; expected=self.c['rate']
        common=dict(window_end_ns=end,sample_count=self.count,expected_samples=expected,normal_count=self.normal_count,
                    invalid_count=self.invalid,exception_count=self.exceptions,partial_window=False)
        if not self.valid:
            result.append(self._record('DATA_UNAVAILABLE',None,end,quality='BAD',**common))
        elif self.invalid or self.count!=expected:
            result.append(self._record('DATA_QUALITY',None,end,quality='PARTIAL',**common))
        if self.window_max is not None:
            if self.reference is None or self.window_max>self.reference:
                self.reference,self.reference_time=self.window_max,self.window_max_time
            self.send_normal_count+=self.normal_count
            self.send_max=self.window_max if self.send_max is None else max(self.send_max,self.window_max)
        self.send_count+=self.count; self.send_invalid+=self.invalid; self.send_exceptions+=self.exceptions
        self._clear_window()
        return result

    def _send(self,end):
        records=[]; expected=self.c['rate']*self.c['send_interval']
        if self.send_normal_count and self.reference is not None:
            records.append(self._record('NORMAL',self.reference,end,quality='GOOD' if self.send_count==expected and not self.send_invalid else 'PARTIAL',
                window_end_ns=end,window_max=self.send_max,
                held_from_previous_window=self.reference_time<end-self.c['send_interval']*NS,
                sample_count=self.send_count,expected_samples=expected,normal_count=self.send_normal_count,
                invalid_count=self.send_invalid,exception_count=self.send_exceptions,partial_window=False))
            records[-1]['window_start_ns']=end-self.c['send_interval']*NS
        self._clear_send(); return records

    def _update_limits(self,end):
        self.last_limit_count=self.limit_count
        if self.limit_count:
            self.dynamic_lower,self.dynamic_upper=self.limit_min,self.limit_max
            self.limit_updates+=1; self.last_limit_time=end
            # Reinitialize a historical peak outside the new observed range using a real sample.
            if self.reference is not None and not self.dynamic_lower<=self.reference<=self.dynamic_upper:
                self.reference,self.reference_time=self.limit_max,self.limit_max_time
        self._clear_limits()

    def advance(self,t):
        if type(t) is not int or t<self.last_time: raise ValueError('Timestamps must be nondecreasing integer nanoseconds')
        records=[]
        while t>=self.start+NS:
            end=self.start+NS
            records.extend(self._close(end)); self.start=end
            # Shared boundaries: close processing, update limits, then send.
            if end==self.next_limit:
                self._update_limits(end); self.next_limit+=self.c['limit_interval']*NS
            if end==self.next_send:
                records.extend(self._send(end)); self.next_send+=self.c['send_interval']*NS
        self.last_time=t
        return records

    def add(self,t,value):
        records=self.advance(t); self.count+=1
        if type(value) not in (int,float) or not math.isfinite(value):
            self.invalid+=1; return records
        self.valid+=1; x=float(value)
        if self.c['lower']<=x<=self.c['upper']:
            self.active=self.extreme=None; self.normal_count+=1
            if self.window_max is None or x>self.window_max: self.window_max,self.window_max_time=x,t
            self.limit_count+=1
            self.limit_min=x if self.limit_min is None else min(self.limit_min,x)
            if self.limit_max is None or x>self.limit_max: self.limit_max,self.limit_max_time=x,t
            return records
        self.outside+=1
        kind='LOWER_EXCEPTION' if x<self.c['lower'] else 'UPPER_EXCEPTION'
        enabled=self.c['enable_lower'] if kind=='LOWER_EXCEPTION' else self.c['enable_upper']
        if not enabled:
            self.active=self.extreme=None; return records
        self.exceptions+=1
        entry=self.active!=kind
        worse=not entry and (x<self.extreme if kind=='LOWER_EXCEPTION' else x>self.extreme)
        if entry or worse: self.extreme=x
        self.active=kind
        if self.c['policy']=='every_sample' or entry or worse:
            records.append(self._record(kind,x,t,quality='GOOD',reason='ENTRY' if entry else 'NEW_EXTREME' if worse else 'SAMPLE'))
        return records

    def flush(self,t):
        # Stop does not invent a scheduled report or update from an incomplete period.
        return self.advance(t)
