# Decisions for the spring summary

**Candidate worksheet.** The brief asks for these answers in your own words. Use the evidence below, replace the prompts with your decisions, and keep the finished document within 1½ pages.

### 1 · The visit

The report recommends Riverbend Farm (S07). Wind speed fell from 1.05 to 0.26 times the peer median across the cup replacement. Those figures are medians of daily ratios for the preceding 14 days and the subsequent complete days. The replacement is still in service. A units or pulse-setting check could establish whether historical speeds are recoverable.

First 15 minutes: identify the sensor and photograph the logger configuration. Next 30: check free rotation, wiring, and two ten-minute comparisons with a reference at cup height. Last 15: record the result and any verified change. North Mesa (S02), the runner-up, has a pressure offset that can be isolated at a precise sample, but recovering absolute pressure requires a calibrated reference. **Candidate:** state your own priority and trade-off.

### 2 · The least certain flag

Candidate for discussion: S04’s “possible sun exposure bias.” After the shield post and fence were painted, the median temperature difference from peers rose 1.8 °C in bright conditions and fell 0.2 °C in darkness. The pattern fits extra heating of the shield. Local warming, changing spring weather and differences in site exposure also fit some of the evidence. The 500 W/m² cutoff selects high-risk readings. It does not identify an exact onset of bias. A co-located aspirated reference thermometer through one clear day would distinguish shield heating from genuinely warmer air. **Candidate:** decide whether you would keep or withhold these intervals and explain why.

### 3 · Where AI was wrong

The first checker run emitted the S04 flag “pressure baseline step” with the note fragment “Pressure moves -0.1 hPa in one sample”. The peer comparison had moved while S04 itself was nearly steady. The same mistake affected S05 and S06. Requiring a step in the station’s own pressure removed all three flags, and a synthetic regression test now covers this case. **Candidate:** review the original session, describe what you actually verified and quote only an exchange you can defend.

### 4 · Next year

**Candidate:** choose what to change, drop and keep under human review. Options to weigh include grouping 500 stations into climate- and elevation-matched peer sets, keeping versioned calibration and logger histories, paging on persistent failures, and collecting isolated GPS rejections in a daily count. Consider which evidence would justify automatically deduplicating a replay and who should approve a new wind conversion factor.

### 5 · By hand

**Candidate only.** Without code or AI, work out the approximate UTC time of highest sun at S04 on 20 March 2025. Write your starting information, arithmetic, result and one practical use in interpreting this station’s measurements.
