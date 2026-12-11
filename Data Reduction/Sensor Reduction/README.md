# CNC Sensor Data Reduction — V2.0

A single local application for five measurement types, based on the design report Rev 1.1, Sections 3.7–7.7. Upgrades the original CNC Current TWA V1.0 project. Data reduction, not noise smoothing.

## Run

Python 3.11+ (64-bit), Windows / Linux / macOS, modern browser. Install NumPy once for vibration processing:

```bash
python -m pip install -r requirements.txt
```

On Windows, if the launcher uses `py -3`, install with `py -3 -m pip install -r requirements.txt` to use the same interpreter.

On Windows double-click `Start.bat`, or run `python app.py`. On Linux/macOS use `sh start.sh` (use `python3 -m pip` to install dependencies if needed). Open http://127.0.0.1:8765 if the browser does not open. Stop the server with Ctrl+C. To use another port: `python app.py --port 8766`.

Current, voltage, temperature and humidity run without third-party dependencies; vibration requires NumPy. If using a virtual environment, run its Python directly or activate it before starting. No Node.js, database or cloud service required.

## Use

Choose **Measurement type**; the algorithm, default rate, relevant settings, graph and output columns change automatically. Click **Start simulation**, then **Stop** before switching sensors. One sensor is simulated per run (not concurrent acquisition). Existing export files are retained in `output/` with unique run IDs. Export the current run using CSV or JSONL before switching, or retrieve past runs directly from `output/`.

| Measurement | Algorithm | Default rate | Rule | Output |
|---|---|---:|---|---|
| Current (A) | TWA | 100 Hz | 1 s window | Mean, min/max, population std dev, first/last, quality |
| Voltage (V) | TWA | 100 Hz | 1 s window | Same statistics, voltage units |
| Vibration (m/s²) | FE | 12,800 Hz | Fixed 1 s block | RMS, absolute peak, peak-to-peak, Pearson kurtosis, dominant frequency (Hann FFT), quality |
| Temperature (°C) | DF | 1 Hz | >0.5 °C change or 10 s heartbeat | Actual value, reason, timestamp |
| Humidity (% RH) | DF | 1 Hz | >2 RH percentage points or 10 s heartbeat | Actual value, reason, timestamp |

Current and voltage share the report's original `WindowAggregator` and `WindowEngine`. Vibration and deadband use `sensors.py`. All rates are configurable within simulator limits: 1–1000 Hz for scalar sensors, 3000–25600 Hz for vibration (to resolve the simulated 1250 Hz component). Vibration block duration is fixed at 1 second as in the report. TWA window can be 1–60 seconds; DF thresholds/heartbeat are configurable. Settings are initial examples, not approved factory values.

## Simulation

- Current: original 12-second cycle (2/8/13/6 A) with a +7 A peak at 6.20–6.24 s, ripple and seeded Gaussian noise.
- Voltage: 230 V scalar, sinusoidal fluctuation and noise, 19 V dip at 4.42–4.48 s in each 12 s cycle.
- Vibration: one-axis 320 and 1250 Hz components, changing amplitude across a 12 s cycle and brief impact near 6.2 s, plus seeded noise.
- Temperature: 60 s repeating rise from 25 °C with slow fluctuation and temporary +0.7 °C step at 32–42 s.
- Humidity: 60 s repeating trend starting at 45% RH with slow fluctuation and +3 percentage-point step from 35 s.

These are repeatable synthetic models, not calibrated machine models. The dashboard uses a 12-second raw display buffer and peak-preserving display decimation; every generated sample enters the algorithm. For vibration the raw waveform and transmitted feature graph are separate. DF compares against last reported value with strict greater-than threshold, then heartbeat. On stop TWA flushes a partial window, vibration marks unfinished blocks BAD (no misleading features), and DF does not force an extra reading. Heartbeats require valid incoming readings.

## Files

`app.py` — localhost server, paced simulator worker, export sink; `simulator.py` — five signal models; `aggregator.py` — original TWA statistics; `engine.py` — original fixed time windows; `sensors.py` — sensor profiles, FE and DF engines; `static/index.html` — classic web dashboard; `tests/` — automated tests; `Start.bat` / `start.sh` — launchers.

```bash
python -m unittest discover -s tests -v
```

## Scope and production limitations

One simulated sensor at a time. Local CSV/JSONL files simulate MES delivery, not a real connection. No actual CNC/DAQ, event/alarm channel, watchdog, durable outbox/acknowledgement, full raw archive or concurrent acquisition. No hard real-time scheduling guarantee. Output count reduction is not byte-bandwidth reduction; additional events and payload fields affect actual traffic. Source timestamps, gap/duplicate detection, independent machine protection, retention and production validation must be designed before deployment. TWA is for already-calculated RMS/DC/controller scalar inputs, not signed AC waveform samples. FFT assumes contiguous uniform samples; partial vibration windows are rejected. Trusted localhost use only; do not expose this prototype to a factory network.
