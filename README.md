[Your full name]  
[Your email]  
[Your three-minute video link]  
Run: `python checker.py "PATH_TO_DATA_PACK"`

# Ridgeline Schools Weather Network

[Open the offline field bulletin](report.html) for the spring summary and technician dispatch. [flags.csv](flags.csv) contains the inclusive incident intervals. The input folder should contain `stations.csv`, `data/`, `gps/` and the volunteer notebook. Paths with spaces work.

## Reproduce

Use Python 3.10+ and install dependencies once with `python -m pip install -r requirements.txt`. From the repository root:

```console
python checker.py "PATH_TO_DATA_PACK"
python -m pytest -q
python -m src.report "PATH_TO_DATA_PACK"
```

The first command works for other packs of this format and writes `flags.csv` in the current working directory. It leaves the originals intact. The third command rebuilds the supplied network’s editorial report and checks the saved ledger against a fresh analysis. Open `report.html` locally or print at A4, 100%, with browser headers and footers off.

## Reading the ledger

Times use UTC and include both endpoints. Channel exclusions affect only that measurement. An `all` gap means there is no station row to use. A `metadata` exclusion rejects the named GPS sentence or position only. `keep` identifies an unusual reading supported by independent evidence.

Apply clock corrections in original file order **before** indexing or deduplicating. The clock flag gives the 1-based data-row range and signed offset, and its endpoints are restored UTC. Identical replays collapse to one copy. Conflicting duplicates require review. Coordinate corrections are provisional GPS-derived positions. Weather values receive no inferred calibration factors.

## What the checker measures

| Evidence | Decision |
| --- | --- |
| Logger interval and file order | Reconcile stable dated RMC offsets against a matching logger discontinuity. Check missing slots and off-grid samples on the declared cadence and distinguish identical copies from conflicting values. |
| Receiver integrity | XOR the NMEA payload, inspect RMC status and GGA fix quality, decode signed degrees/minutes, then compare the trusted position cluster with the install sheet. A provisional location requires ≥12 fixes, a 95th-percentile spread below 100 m and a discrepancy above 1 km. |
| Channel integrity | Check finite values and broad physical bounds. Detect isolated temperature jumps with immediate recovery, prolonged supersaturation, and exact repeats for ≥12 h on normally varying channels. Ordinary dry buckets, calm winds, saturation and dark solar zeros receive separate treatment. A ≥36 h silent/saturated spell needs corroboration from peers. |
| Pressure and wind | Require an abrupt local pressure step and a lasting peer-relative change. Compare wind-speed ratios across an anemometer service date when at least two other stations report and the peer median is ≥3 km/h. Direction accepts both 0° and 360°. |
| Rain, sun and exposure | Look for a regional wet spell during a dry gauge run followed by an isolated burst near documented cleaning. Compare bright (>500 W/m²) and dark (<5 W/m²) temperature differences across documented exposure work. Check solar output against approximate solar altitude after clock repairs. |
| Terrain | Keep low pressure at an elevated station when a hydrostatic estimate and a correlated lower site support it. These are station pressures. |

## Evidence and limits

- **Timing.** South Hills has 36 repeated clock labels after the battery reboot. Adding 360 minutes to 2,639 post-reboot station rows restores the ten-minute sequence. Plains Grange replayed 144 identical rows. Its separate 214-slot gap overlaps the SIM outage. The weather file resumes on 18 March UTC.
- **Sensors.** North Mesa’s uncalibrated board moves +6.5 hPa in ten minutes. Its GPS also accounts for 30 of the network’s 55 failed checksums. Valley Library has four isolated temperature spikes and 481 consecutive 6.5 °C values despite routine checks. Eastside has 451 humidity readings above 100% in a 505-reading episode. Its GPS cluster lies 20.5 km from the install sheet.
- **Field evidence.** On 29 March the garden recorded zero rain while the seven-peer daily median was 18.4 mm. The three intervals near funnel cleaning total 33.4 mm. Blockage onset is uncertain, so the exclusion begins on the first corroborated wet day. The post-paint bright-hour temperature decision is provisional. The ridge’s snow and panel-cleaning notes alone do not justify excluding solar data.
- **Boundaries.** Riverbend’s replacement hour and scale are unverified. The speed quarantine covers the service day as a precaution. Gaps are inferred between observed station endpoints. The report uses the common six-week study window for coverage. Regional peers cannot precisely reconstruct a local storm, a temperature bias or a calibration offset. Thresholds assume nearby, fixed mountain-front stations and the pack’s stated units.
- **Reconciliation.** Of 338,688 expected weather values (8 × 42 × 144 × 7), 1,498 are absent and 8,080 observed channel values are withheld. The remaining 329,110 are eligible under these rules. GPS-only flags do not reduce weather coverage.

## Submission

Complete the first three README lines and write [DECISIONS.md](DECISIONS.md) in your own words. Include the complete AI chat exports in [ai_logs](ai_logs/README.md). Record three minutes with your voice showing raw evidence for your strongest and least-certain flags. Publish the required files to a public repository named `firstname-lastname` and submit your contact details and repository URL using the form in the assignment. Only commits before your invitation’s 48-hour deadline count. The root allowlist excludes the data pack, assignment PDF and scratch output.
