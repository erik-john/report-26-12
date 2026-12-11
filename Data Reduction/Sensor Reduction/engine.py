"""Fixed, non-overlapping event-time windows. Timestamps are integer nanoseconds."""
from aggregator import WindowAggregator

NS = 1_000_000_000

class WindowEngine:
    def __init__(self, rate_hz=100, window_s=1, origin_ns=0):
        if type(rate_hz) is not int or not 1 <= rate_hz <= 1000:
            raise ValueError('rate_hz must be an integer from 1 to 1000')
        if type(window_s) is not int or not 1 <= window_s <= 60:
            raise ValueError('window_s must be an integer from 1 to 60')
        self.duration = window_s * NS
        self.start = origin_ns
        self.last_time = origin_ns
        self.agg = WindowAggregator(rate_hz * window_s)

    def _close(self, end, partial=False):
        result = self.agg.finalize()
        if partial and result['quality'] == 'GOOD':
            result['quality'] = 'PARTIAL'
        return {**result, 'window_start_ns': self.start,
                'window_end_ns': end, 'partial_window': partial}

    def advance(self, timestamp_ns):
        """Close elapsed windows, including empty windows, before adding new samples."""
        if timestamp_ns < self.last_time:
            raise ValueError('timestamps must be nondecreasing')
        records = []
        while timestamp_ns >= self.start + self.duration:
            end = self.start + self.duration
            records.append(self._close(end))
            self.start = end
        self.last_time = timestamp_ns
        return records

    def add(self, timestamp_ns, value):
        records = self.advance(timestamp_ns)
        self.agg.add(value)
        return records

    def flush(self, timestamp_ns):
        """Close complete windows and report a non-empty unfinished window on stop."""
        records = self.advance(timestamp_ns)
        if self.agg.count or self.agg.invalid_count:
            # Half-open interval must include the last observed timestamp.
            end = min(self.start + self.duration, max(timestamp_ns, self.last_time + 1))
            records.append(self._close(end, partial=True))
            self.start = end
            self.last_time = end
        return records
