"""Current time-window statistics, adapted from report section 3.7."""
import math

class WindowAggregator:
    def __init__(self, expected_samples):
        if expected_samples <= 0:
            raise ValueError("expected_samples must be positive")
        self.expected_samples = expected_samples
        self.reset()

    def reset(self):
        self.count = 0
        self.invalid_count = 0
        self.total = 0.0
        self.sum_squares = 0.0
        self.minimum = None
        self.maximum = None
        self.first = None
        self.last = None

    def add(self, value):
        try:
            x = float(value)
        except (TypeError, ValueError):
            self.invalid_count += 1
            return False
        if not math.isfinite(x):
            self.invalid_count += 1
            return False

        if self.count == 0:
            self.first = x
            self.minimum = x
            self.maximum = x

        self.count += 1
        self.total += x
        self.sum_squares += x * x
        self.minimum = min(self.minimum, x)
        self.maximum = max(self.maximum, x)
        self.last = x
        return True

    def finalize(self):
        if self.count == 0:
            result = {
                "sample_count": 0,
                "expected_samples": self.expected_samples,
                "invalid_count": self.invalid_count,
                "quality": "BAD"
            }
            self.reset()
            return result

        mean = self.total / self.count
        variance = max(0.0, self.sum_squares / self.count - mean**2)
        quality = (
            "GOOD"
            if self.count == self.expected_samples
            and self.invalid_count == 0
            else "PARTIAL"
        )
        result = {
            "sample_count": self.count,
            "expected_samples": self.expected_samples,
            "invalid_count": self.invalid_count,
            "mean": mean,
            "min": self.minimum,
            "max": self.maximum,
            "std_dev": math.sqrt(variance),
            "first": self.first,
            "last": self.last,
            "quality": quality
        }
        self.reset()
        return result


if __name__ == "__main__":
    # Five samples used for a short demonstration.
    aggregator = WindowAggregator(expected_samples=5)
    for sample in [7.1, 7.0, 7.3, 18.0, 7.2]:
        aggregator.add(sample)
    print(aggregator.finalize())
