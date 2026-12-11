# Engineering Report — December 2026

![Report](https://img.shields.io/badge/Report-December%202026-blue) ![Category](https://img.shields.io/badge/Category-Engineering-orange) ![Sections](https://img.shields.io/badge/Sections-5-green)
## 📖 Overview

This repository contains the engineering report materials for **December 2026**, organized into five technical areas.

The purpose of this repository is to document engineering activities, technical developments, progress, and supporting materials in a structured and accessible manner.

## 📂 Table of Contents

- [Control](#-control)
- [Face Gear](#-face-gear)
- [Quality Inspection](#-quality-inspection)
- [TC](#-tc)
- [Data Reduction](#-data-reduction)
  - [Installation and Usage](#installation-and-usage)

---
## ⚙️ Control

Documentation and technical materials related to control engineering activities.

📁 [View Control Report](https://github.com/erik-john/report-26-12/tree/HEAD/Control)

## 🔩 Face Gear

Documentation and technical materials related to face gear engineering and development.

📁 [View Face Gear Report](https://github.com/erik-john/report-26-12/tree/HEAD/Face%20Gear)
## 🔍 Quality Inspection

Documentation and technical materials related to quality inspection, measurement, and verification.

📁 [View Quality Inspection Report](https://github.com/erik-john/report-26-12/tree/HEAD/Quality%20Inspection)

## 🛠️ TC

Technical documentation, engineering activities, and supporting materials associated with TC.

📁 [View TC Report](https://github.com/erik-john/report-26-12/tree/HEAD/TC)

## 📉 Data Reduction

Technical reports and simulation projects for reducing CNC sensor data before transmission to MES. The application supports current, voltage, vibration, temperature and humidity. It selects representative measurements and exceptional signals after existing signal preprocessing, rather than performing noise reduction.

📁 [View Data Reduction Report and Project](https://github.com/erik-john/report-26-12/tree/HEAD/Data%20Reduction)

### Project versions

| Measurement | V2.0 algorithm | V3.2 algorithm |
|---|---|---|
| Current | Time-Window Aggregation (TWA) | DRPHER |
| Voltage | Time-Window Aggregation (TWA) | DRPHER |
| Vibration | Feature Extraction (FE) | DRPHER |
| Temperature | Deadband Filtering (DF) | DRPHER |
| Humidity | Deadband Filtering (DF) | DRPHER |

V2.0 demonstrates window statistics, vibration features (RMS, peak, peak-to-peak, kurtosis and FFT dominant frequency), and change-based reporting. V3.2 uses a shared Dynamic Range-Based Peak Hold and Exception Reporting (DRPHER) algorithm: normal peak hold, immediate upper/lower exception reporting and periodic observed min/max calculation excluding exceptions.

### Installation and Usage

#### 1. Required software (Windows)

| Software | Version / requirement | Download |
|---|---|---|
| Python | 3.11 or newer; example: standard Python 3.13.7, Windows x64 | [Python 3.13.7 installer](https://www.python.org/ftp/python/3.13.7/python-3.13.7-amd64.exe) · [Release page](https://www.python.org/downloads/release/python-3137/) |
| NumPy | V2.0 vibration only: `numpy>=1.26,<3`; example: 2.2.6 for Python 3.13 x64 | [NumPy 2.2.6 wheel](https://files.pythonhosted.org/packages/cb/3b/d58c12eafcb298d4e6d0d40216866ab15f59e55d148a5658bb3132311fcf/numpy-2.2.6-cp313-cp313-win_amd64.whl) · [PyPI files](https://pypi.org/project/numpy/2.2.6/#files) |
| Web browser | Microsoft Edge, Chrome or another modern browser | Existing browser is sufficient |

V3.2 requires only Python and a browser. Git, an IDE, a database server, Node.js, SciPy and Pandas are not needed to run either simulation. The downloads above assume standard (not free-threaded) CPython and Intel/AMD 64-bit Windows. Choose a matching wheel for other Python versions or architectures. The listed versions are a compatible example, not a requirement to use these older releases.

#### 2. Download and install

1. Download the Python installer, NumPy wheel (if testing V2.0 vibration) and project materials on an internet-connected computer. In GitHub, select **Code → Download ZIP**, extract the repository, then open `Data Reduction`. Alternatively, download the relevant project archive from that folder.
2. Copy the files to the engineer's laptop and extract the project archive if necessary.
3. Run `python-3.13.7-amd64.exe`, select **Add python.exe to PATH**, and install Python with pip. Open a new Command Prompt (CMD).

```cmd
python --version
python -m pip --version
```

For V2.0 vibration, open CMD in the folder containing the downloaded wheel and install offline:

```cmd
python -m pip install --no-index numpy-2.2.6-cp313-cp313-win_amd64.whl
python -c "import numpy; print(numpy.__version__)"
```

Expected NumPy version for this wheel: `2.2.6`. If internet access is available, install from the V2.0 project folder instead:

```cmd
python -m pip install -r requirements.txt
```

Use the same interpreter for installation and launch. If the launcher selects `py -3` rather than `python`, use `py -3 -m pip` for installation and `py -3 -c "import numpy; print(numpy.__version__)"` for verification. No NumPy installation is necessary for V3.2.

#### 3. Run the application

1. Open the extracted folder of the version to test (the folder containing `Start.bat` and `app.py`).
2. Double-click `Start.bat`, or execute `python app.py` in CMD from that folder.
3. If the browser does not open automatically, visit [http://127.0.0.1:8765](http://127.0.0.1:8765).
4. Keep the server command window open during testing. Stop the simulation before changing measurement types. Use `Ctrl+C` in the server command window to close the server.

Both versions use port 8765 by default. Close the first server before running the other version, or start the second with `python app.py --port 8766` and open http://127.0.0.1:8766.

#### 4. V2.0 operation

1. Select the measurement type. The algorithm and default parameters are selected automatically.
2. Configure the sampling rate and applicable window, deadband or heartbeat parameters.
3. Start simulation and compare the original signal graph with the reduced output.
4. Stop and export the results as CSV or JSONL. Repeat for another measurement type.

#### 5. V3.2 operation

| Parameter | Default | Description |
|---|---:|---|
| Processing window | 1 s (fixed) | Select normal maximum and update the held reference |
| Display interval | 1 s | Refresh dashboard |
| Send interval | 5 s | Generate scheduled normal MES records |
| Update limit interval | 60 s | Recalculate minimum and maximum of accepted normal measurements |

Select a measurement type, set the sampling rate, intervals, fixed lower/upper exception thresholds and reporting policy, then start the simulation. Upper and lower exception records are generated immediately and excluded from the normal reference and limit statistics. After the configured limit update interval, the read-only calculated limit boxes refresh automatically. These observed limits do **not** replace the fixed exception thresholds in V3.2. If no valid normal sample is available for a limit period, the previous calculated limits are retained.

For a quick current-sensor test, use the default 18–21 A fixed thresholds and 60-second limit update interval. Confirm the injected 28 A upper exception and 14 A lower exception, verify the held normal value and scheduled normal reports, and check the calculated limit boxes after 60 seconds. These settings are synthetic examples, not approved machine limits.

#### 6. Results and scope

Use the CSV/JSONL export controls or inspect the `output/` folder in the running project. The applications simulate one sensor at a time and save local files representing MES records; no real CNC or MES connection is implemented. V2.0 uses a signed vibration waveform for feature extraction; V3.2 uses a nonnegative vibration condition magnitude. No internet is required during local operation after installation. Validate machine-specific thresholds, timing and safety independently before factory deployment.

---
## 📊 Report Summary

| No. | Technical Area | Documentation |
|:---:|---|:---:|
| 01 | Control | [View](https://github.com/erik-john/report-26-12/tree/HEAD/Control) |
| 02 | Face Gear | [View](https://github.com/erik-john/report-26-12/tree/HEAD/Face%20Gear) |
| 03 | Quality Inspection | [View](https://github.com/erik-john/report-26-12/tree/HEAD/Quality%20Inspection) |
| 04 | TC | [View](https://github.com/erik-john/report-26-12/tree/HEAD/TC) |
| 05 | Data Reduction | [View](https://github.com/erik-john/report-26-12/tree/HEAD/Data%20Reduction) |
## 💻 Getting Started

Clone this repository to access the report materials locally, or use **Code → Download ZIP** without installing Git.

```bash
git clone https://github.com/erik-john/report-26-12.git
cd report-26-12
```

## 📝 Report Information

| Item | Description |
|---|---|
| Reporting Period | December 2026 |
| Category | Engineering & Technical Report |
| Maintainer | [erik-john](https://github.com/erik-john) |
| Repository | `report-26-12` |

---

*Engineering Report · December 2026*

**[↑ Back to Top](#engineering-report--december-2026)**
