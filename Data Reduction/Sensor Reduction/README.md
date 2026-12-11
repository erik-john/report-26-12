# CNC Sensor Data Reduction — V3.0

## Run

Requires Python 3.11 or newer. No third-party Python packages are required, including for vibration magnitude. Extract the entire ZIP to a writable folder.

- Windows: double-click `Start.bat` (uses `py -3` or `python`).
- Linux/macOS: `sh start.sh`.
- Alternatively: `python app.py`.
- Open http://127.0.0.1:8765 if the browser does not open automatically. Use `python app.py --port 8766` if the port is busy, or `--no-browser` for manual launch.

Select a measurement type, set the input rate, duration, lower/upper limits, exception switches, policy and simulation scenario. Click **Start simulation**. Click **Stop** before switching sensors or changing settings. The dashboard polls every 0.5 s; simulated MES output is written at processing time, not at dashboard refresh.

## What changed from V2.0

V3.0 replaces the three earlier transmission algorithms (TWA, FE and DF) with one common **Range-Based Peak Hold and Exception Reporting (RPHER)** engine. This is a project-specific name. No averages, FFT, RMS features or deadband calculations are performed in the selection engine. Existing upstream preprocessing, diagnosis and safety controls remain independent.

| Sensor | Input rate (Hz) | Window (s) | Lower | Upper |
|---|---:|---:|---:|---:|
| Current (A) | 100 | 1 | 18 | 21 |
| Voltage (V) | 100 | 1 | 210 | 240 |
| Vibration magnitude (m/s²) | 12800 | 1 | 0.2 | 2.0 |
| Temperature (°C) | 1 | 10 | 20 | 45 |
| Humidity (% RH) | 1 | 10 | 40 | 65 |

All numbers are illustrative; use approved machine/operation-specific limits in production. Current and voltage are preprocessed scalar readings, not raw signed AC. Vibration is a **nonnegative synthetic condition magnitude**, not a signed waveform. A low-amplitude exception should use an appropriate upstream condition indicator rather than waveform zero crossings. The simulator remains independent of edited thresholds so engineers can test threshold effects.

## Selection rules

For each valid sample x and inclusive normal range [L,U]:

- x < L: send LOWER_EXCEPTION immediately if enabled.
- x > U: send UPPER_EXCEPTION immediately if enabled.
- L ≤ x ≤ U: initialize the reference from the first eligible sample, then retain max(reference,x). A lower normal reading never decreases it.
- At each fixed window boundary, if at least one normal sample arrived and no enabled exception occurred, send the held reference (NORMAL). Include the actual maximum normal sample of the current window and the source time of the held value.
- Suppress NORMAL for any window containing an enabled exception, even when repeated exceptions were suppressed by the chosen policy. Normal samples can still increase the reference in that same window; exception samples cannot.
- Window boundaries do not move when an exception occurs. No reference reset at a normal boundary.
- Disabled exceptions are ignored for event reporting but remain ineligible for peak hold. If every valid sample is outside a disabled limit, no normal record is sent.
- Empty/all-invalid windows report DATA_UNAVAILABLE. Missing expected samples or mixed invalid data can yield DATA_QUALITY / PARTIAL. A partial window at stop is marked PARTIAL. Data-quality reports are separate from normal/exception messages.

Example with 18–21 A limits:

| Window | Input examples | Held reference | MES output |
|---|---|---:|---|
| T1 | 18, 20, 19 | 20 | NORMAL 20 at end |
| T2 | 18, 19, 18.5 | 20 | NORMAL 20 at end |
| T3 | 19, 28, 18.5 | 20 | UPPER_EXCEPTION 28 immediately |
| T4 | 20, 21, 20 | 21 | NORMAL 21 at end |
| T5 | 20, 14, 19 | 21 | LOWER_EXCEPTION 14 immediately |
| T6 | 18, 19, 20 | 21 | NORMAL 21 at end |

The held value is a historical peak, not the latest measurement. **Reset normal reference** clears the held peak and restarts collection of normal candidates in the current window; it does not clear a window's exception evidence or the active exception episode. The next in-range value initializes the new reference. Starting a new run resets everything. Operation/cycle-triggered reset is not wired to live CNC inputs; the manual reset endpoint is available for future integration.

### Exception policy

- **Every exceptional sample (default):** sends each enabled out-of-range input without waiting for the window. A sustained high-rate exception can result in high output traffic.
- **New event / worsening extreme:** sends the first out-of-range reading, a new more extreme value in the same excursion, and a switch between upper and lower exception types. An in-range reading (or a disabled opposite excursion) rearms the detection. No separate recovery message is emitted. A continuing episode can span windows without an additional message if no new extreme occurs. No hysteresis/dwell is implemented; near-limit chatter can create many events. Choose this mode only if the factory accepts suppression of repeated abnormal samples.

### Simulator

The 12-second deterministic cycle shows lower normal values after the initial peak, a higher normal phase, an upper excursion at about 5 s and a lower excursion at about 9 s. Current exceptions are 28 A and 14 A. The `Normal signal only` scenario omits injected exceptions (custom limits can still classify inputs as exceptional). Exceptions are short bursts of about 80 ms; rates of 1 Hz hit them at integer seconds. The magnitude and timing are synthetic, not validated motor or vibration physics.

## Project structure

```
CNC_Sensor_Reduction_V3.0/
  Start.bat              Windows launcher
  start.sh               Linux/macOS launcher
  app.py                 Local HTTP server, real-time simulation, output
  engine.py              Shared RPHER state machine and window timer logic
  sensors.py             Five profiles and validated settings
  simulator.py           Deterministic sensor models
  static/index.html      Dashboard, limits, chart and exports
  tests/test_rpher.py     Automated unit and local API tests
  requirements.txt       No external dependencies
  README.md              This guide
```

## Output and testing

Each run saves `output/<run_id>.jsonl` and `.csv` (created automatically). Use the export buttons to retrieve the current run. The timestamp of an exception refers to its simulated source sample, the timestamp of a normal report refers to the window boundary; `reference_timestamp` refers to the sample that established the held peak. `published_at` records local file write time. Nanosecond elapsed time fields are relative to the simulation start. `held_from_previous_window` distinguishes an old peak from one established this window. The recent output table shows the last 120 records; exports include the full run. The graph uses peak-preserving display decimation; every simulated sample reaches the selection engine.

Run automated verification from the project folder:

```
python -m unittest discover -s tests -v
```

The core algorithm has constant state per sensor and O(1) sample classification/peak update. The application separately keeps bounded plotting and recent-record buffers and writes output files. No real CNC, PLC, broker or MES connection is provided. The local file sink is not a durable, acknowledged network outbox. The Python simulator and dashboard are not hard real-time or safety-certified; measure actual latency, output traffic and behavior with real factory signals before deployment. Only one selected sensor runs at a time, as in V2.0. Production parallel acquisition and operation-specific reference reset need integration. This release updates the source project and README, not the prior Word design report.
