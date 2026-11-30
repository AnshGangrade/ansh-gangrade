Full Name: Ansh Gangrade
Email: ansh.gangrade@mitwpu.edu.in
Video: https://drive.google.com/file/d/1-wgL0NP5PCBiMcVJTDnonkrKDWPAA7LW/view?usp=sharing
Run: python checker.py "ridgeline_data_pack (2)"
To open report: Start-Process .\report.html

# Ridgeline Weather Station Data Checker

This project checks the six weeks of weather data from the eight Ridgeline stations. The main aim is to find which readings can be used in the spring summary and which readings need to be checked or left out. It also helps decide which station should be visited by the technician.

The checker creates `flags.csv`. The `report.html` file gives a short summary of the network and the technician recommendation. The original data pack is kept separate and is not included in this project.

## How to run

Python 3.10 or newer is required. Open a terminal in the project folder and install the packages:

```bash
python -m pip install -r requirements.txt
```

Run the checker by giving it the path to the extracted data pack:

```bash
python checker.py "PATH_TO_DATA_PACK"
```

The data-pack folder should contain:

- `stations.csv`
- `data/` with one CSV file for each station
- `gps/` with the NMEA files
- `maintenance_log.md`

The checker writes `flags.csv` in the current project folder. It does not change the original data files.

To run the tests:

```bash
python -m pytest -q
```

To generate the HTML report again:

```bash
python -m src.report "PATH_TO_DATA_PACK"
```

Open `report.html` in a browser. It is designed to print on one A4 page. For printing, use 100% scale and turn off the browser headers and footers.

## What the checker checks

The checker looks for missing readings, duplicate rows, timestamps that do not follow the station's logging interval, and possible clock changes. It also checks the GPS NMEA sentences, including checksums, position fixes and the difference between the GPS position and the station information sheet.

For the weather channels, it checks missing or out-of-range values, temperature spikes, long repeated readings and humidity staying around 100%. It also compares stations where that helps. The maintenance notes are used to understand changes after work such as a pressure-board swap, anemometer replacement, rain-gauge cleaning or changes around the temperature shield.

I have tried not to flag normal weather as a fault. For example, zero sunlight at night, no rain during a dry period, calm wind and lower pressure at a higher station are not treated as faults by themselves.

## Understanding the flags

Each row in `flags.csv` gives the station, channel, start and end time, issue, action and a short note. Times are in UTC and the intervals are inclusive.

- `exclude`: leave the affected reading or interval out of the climate summary.
- `correct`: apply the repair written in the note, such as a clock adjustment supported by GPS or removing an identical replayed row.
- `keep`: the reading looks unusual, but the available evidence supports keeping it.

An `all` channel flag applies to the full station row. A `metadata` flag is about GPS or station-location information and does not automatically mean the weather readings should be removed.

## Results from the supplied data

The checker produced **270 flags**: 266 exclusions, 3 corrections and 1 keep decision. After the listed repairs and exclusions, **329,110 out of 338,688 expected weather values (97.2%)** are usable according to these checks.

The main issue at Riverbend Farm (S07) is the wind-speed change after the anemometer was replaced. Its typical ratio against the peer-station median went from about 1.05 before the replacement to about 0.26 after it. I have not applied a conversion because the new sensor model and logger setting need to be checked first.

At Foothills Community Garden (S04), the temperature readings are higher than the peer stations during bright hours after the post and fence were painted. This could be a change in sensor exposure, but it could also be a real local temperature difference. I have treated this as the less certain decision and recommended checking it with a reference thermometer.

## Assumptions and limits

The checks use the station information, the ten-minute logging interval, GPS records, nearby stations and the volunteer maintenance notes. Comparing stations is useful, but it cannot prove the exact reason for every difference. The suggested GPS position also needs a physical check. No wind conversion has been applied without confirming the sensor model and logger settings.

The 97.2% figure is based on the checks in this project. It does not mean that every remaining sensor has been professionally calibrated.
