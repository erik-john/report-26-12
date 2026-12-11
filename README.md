# Engineering Report — December 2026

![Report](https://img.shields.io/badge/Report-December%202026-blue) ![Category](https://img.shields.io/badge/Category-Engineering-orange) ![Sections](https://img.shields.io/badge/Sections-5-green)
## 📖 Overview

This repository contains the engineering report materials for **December 2026**, organized into five technical areas.

The purpose of this repository is to document engineering activities, technical developments, progress, and supporting materials in a structured and accessible manner.

## 💻 Getting Started

Clone this repository to access the report materials locally, or use **Code → Download ZIP** without installing Git.

```bash
git clone https://github.com/erik-john/report-26-12.git
cd report-26-12
```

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

**[↑ Back to Top](#engineering-report--december-2026)**
