# CNC Sensor Data Reduction — V3.2

## Run

Requires Python 3.11 or newer. No third-party packages.

- Windows: extract the ZIP, double-click `Start.bat`.
- Linux/macOS: `sh start.sh`.
- Alternatively: `python app.py`.
- Open http://127.0.0.1:8765 if needed. Use `--port 8766` for a different port or `--no-browser` to skip automatic launch.

Select the measurement type and enter the three intervals (seconds). Set the sampling rate, fixed exception limits, exception switches and reporting policy. Start simulation. Stop before changing settings. The calculated lower and upper limit input boxes, placed next to the Update Limit Interval setting, are read-only and show the initial limits until the first successful calculation. They then automatically display the exact observed min/max after each configured update interval (default 60 s), with no restart. The last successful update time is shown beside them. A lightweight one-second status poll refreshes these boxes independently of the graph display interval; browser/network delay may add latency. Fixed exception threshold inputs remain separate and are not overwritten. The dashboard has the following editable fields:

| Field | Default | Valid range | Meaning |
|---|---:|---:|---|
| Display interval | 1 s | 1–60 s | Browser refresh period, independent of acquisition and output. |
| Send interval | 5 s | 1–3600 s | Scheduled normal MES report period. |
| Update limit interval | 60 s | 1–3600 s | Period for recalculating observed normal min/max. |

All are whole seconds. The internal processing window is fixed at **1 second** for all five sensors and is not editable. The display refresh is a browser timer, not a real-time deadline; network/browser delays may add latency. The chart retains the latest 12 seconds of samples, not necessarily the whole display interval. Start/stop/reset actions refresh the dashboard immediately.

## Algorithm

V3.2 uses one common Dynamic Range-Based Peak Hold and Exception Reporting (DRPHER) engine. This is a project-specific name. There are no means, FFTs or statistical feature calculations in this engine.

| Sensor | Input rate (Hz) | Fixed lower limit | Fixed upper limit |
|---|---:|---:|---:|
| Current (A) | 100 | 18 | 21 |
| Voltage (V) | 100 | 210 | 240 |
| Vibration magnitude (m/s²) | 12800 | 0.2 | 2.0 |
| Temperature (°C) | 1 | 20 | 45 |
| Humidity (% RH) | 1 | 40 | 65 |

All values are synthetic test defaults. Current and voltage are assumed to be preprocessed scalars (not raw AC). Vibration is a nonnegative condition magnitude, not a signed waveform.

### Processing and timing

1. Classify every valid input using inclusive **fixed exception thresholds**. Upper/lower exceptional inputs are never included in the normal peak or the limit statistics. Disabled exceptions still remain excluded.
2. Immediately generate exception messages according to the chosen policy; do not wait for a processing or send boundary. The default policy sends every enabled exceptional sample. The alternative sends the first exceptional sample and new worsening extremes until recovery or a change of direction. No separate recovery event or hysteresis is implemented.
3. Every one second, finalize the normal maximum for that second and increase the held normal reference if appropriate. A smaller normal maximum never reduces the reference between limit updates. The exception payload contains the most recently finalized held reference, which can be null at startup.
4. At each send boundary, send the held normal reference if at least one eligible normal sample was processed during that send period. Normal reporting is independent of exceptions elsewhere in the same interval. The payload includes the send-period maximum and original reference source time. No premature normal report at Stop.
5. At each limit update boundary, compute the exact minimum and maximum of **all eligible raw normal samples** collected since the preceding limit boundary. Exclude special and invalid samples. Keep the previous calculated limits if there are no eligible samples. A constant signal may yield equal calculated limits. If the held reference is outside the new observed range, reinitialize it from the actual maximum normal sample in that limit period. Reset the limit accumulators after each boundary.
6. If boundaries coincide: close the 1-second window, update calculated limits, then generate the scheduled normal report. A sample exactly on a boundary belongs to the next interval. Timers use monotonic integer nanoseconds. All counters start when a new simulation begins.
7. Data-unavailable and quality messages are independent of the send interval and may be generated at one-second boundaries. Manual reference reset clears the held peak and pending normal candidates for the current send period, but does not clear the exception episode or limit-calculation statistics.

**Design assumption pending factory confirmation:** the editable lower/upper thresholds identify exceptions and remain fixed during a run. The automatically calculated lower/upper limits track the observed normal range and are displayed/exported, but do not replace the fixed exception thresholds. This avoids a progressively shrinking range if newly calculated min/max were also the only criteria for rejecting the next period's samples. The observed range can expand within the fixed thresholds. The two sets of limits are shown separately on the dashboard.

### Output and dashboard

The simulated MES sink writes `output/<run_id>.jsonl` and `.csv`. Use the export buttons to retrieve the current run. The file output is generated independently of the browser display interval. `timestamp_ns` is elapsed time in the simulation; UTC `timestamp` is the source sample time for exceptions and scheduled boundary for normal messages. `reference_timestamp` identifies the original measurement held as the normal reference. `dynamic_lower` and `dynamic_upper` show the calculated limits as of message generation. The calculated limits themselves are not sent as separate MES messages. The latest calculated range is shown on the chart as dotted green horizontal lines, not historical limits. All measurements reach the engine even when the plot is decimated. The table retains 120 recent messages; exports include all messages.

The simulation repeats a deterministic 12-second cycle. Exceptions occur around 5 and 9 seconds (current: 28 A and 14 A). `Normal signal only` omits injected exceptions; edited thresholds can still classify normal simulation samples as exceptions. Models are synthetic, not calibrated machine physics.

## Project structure

```
CNC_Sensor_Reduction_V3.2/
  Start.bat
  start.sh
  app.py                 Local HTTP server, simulation and output
  engine.py              Common DRPHER engine and independent timers
  sensors.py             Sensor profiles and interval validation
  simulator.py           Five sensor models
  static/index.html      Dashboard, three interval inputs and live calculated-limit boxes
  tests/test_rpher.py     Automated tests
  requirements.txt       No third-party dependencies
  README.md
```

Run tests from the project folder:

```
python -m unittest discover -s tests -v
```

This release is a single-sensor-at-a-time simulation, not a production CNC or MES connector. The local file sink is not a durable network outbox, and Python/browser timers are not hard real-time or safety-certified. Validate latency, event traffic, limits, source health and machine-specific behavior before deployment. Existing machine protection and diagnostic processing must remain independent. The Word report is not updated by this release.
