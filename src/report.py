"""Rebuild the coordinator's edition for the supplied eight-station study."""
import argparse
from html import escape
from pathlib import Path

import numpy as np
import pandas as pd

from checker import analyze
from src.network import CHANNELS
from src.sensors import peer_series


def draw_timeline(days, status):
    colors = ["#d6dedc","#7a9aab","#344d63"]
    marks = "".join(f'<rect x="{i*4.5:.1f}" width="3.7" height="10" fill="{colors[v]}"><title>{d:%d %b} · {["use","repair","withhold"][v]}</title></rect>'
                    for i,(d,v) in enumerate(zip(days,status)))
    return f'<svg role="img" aria-label="Daily weather record status" viewBox="0 0 {len(days)*4.5} 10">{marks}</svg>'


def wind_chart(ratios, visit):
    daily = ratios.resample("D").median()
    x = lambda i: 28 + i*281/(len(daily)-1)
    ymax = max(2, np.ceil(daily.max()*2)/2)
    y = lambda v: 87 - 73*v/ymax
    dots = " ".join(f"{x(i):.1f},{y(v):.1f}" for i,v in enumerate(daily) if pd.notna(v))
    lines = "".join(f'<path d="M28 {y(v)}h281" stroke="#cbd2d1"/><text x="22" y="{y(v)+3:.1f}" text-anchor="end">{v:g}×</text>' for v in (0,1,ymax))
    event = x(daily.index.get_loc(visit))
    return f'''<svg viewBox="0 0 320 109" role="img" aria-label="Daily farm wind speed divided by the network median, dropping after the cup replacement">
    <rect x="{event:.1f}" y="10" width="{309-event:.1f}" height="77" fill="#e4eae8"/>{lines}
    <path d="M{event:.1f} 10v77" stroke="#526570" stroke-dasharray="3 2"/>
    <polyline points="{dots}" fill="none" stroke="#436f84" stroke-width="2.1" stroke-linejoin="round"/>
    <text x="28" y="103">{daily.index[0]:%d %b}</text><text x="{event:.1f}" y="103" text-anchor="middle">{visit:%d %b}</text>
    <text x="309" y="103" text-anchor="end">{daily.index[-1]:%d %b}</text></svg>'''


def build(pack, target):
    stations, flags = analyze(pack)
    saved = pd.read_csv(target.parent/"flags.csv")
    pd.testing.assert_frame_equal(flags.reset_index(drop=True),saved,check_dtype=False)
    first = min(st.data.index.min() for st in stations.values())
    last = max(st.data.index.max() for st in stations.values())
    days = pd.date_range(first.normalize(),last.normalize(),freq="D")
    descriptions = {
        "S01":"Keep ridge pressure. The low readings fit its 2,913 m elevation.",
        "S02":"Hold pressure after the board swap. The reading stepped up 6.5 hPa.",
        "S03":"Omit four temperature spikes and 481 readings fixed at 6.5 °C.",
        "S04":"Hold bright-hour temperatures after painting. Omit rain across the blockage and its 33.4 mm release.",
        "S05":"Omit the saturated humidity spell. GPS places the site 20.5 km from its sheet location.",
        "S06":"Add six hours from the reboot boundary. Both copies of the repeated hours survive.",
        "S07":"Hold wind speed from the cup-change day. Direction remains usable.",
        "S08":"Leave the 214-slot gap empty and count the replayed 5 April just once."
    }
    rows = []
    expected = usable = recorded = 0
    for sid,st in stations.items():
        grid = pd.date_range(first,last,freq=st.step)
        mask = st.data.reindex(grid).notna()
        group = flags[flags.station_id==sid]
        repair = np.zeros(len(days),dtype=bool)
        for row in group.itertuples():
            a,b = pd.Timestamp(row.start_utc),pd.Timestamp(row.end_utc)
            if row.channel=="metadata":
                continue
            if row.action=="exclude":
                cols = CHANNELS if row.channel=="all" else [row.channel]
                mask.loc[a:b,cols] = False
            if row.action=="correct":
                repair |= (days>=a.normalize()) & (days<=b.normalize())
        loss = (~mask).resample("D").max().any(axis=1).to_numpy()
        status = np.where(loss,2,repair.astype(int))
        expected += mask.size
        usable += int(mask.sum().sum())
        recorded += len(st.data)
        rows.append(f'<tr><td><b>{sid}</b> {escape(st.meta["name"])}</td><td class="track">{draw_timeline(days,status)}</td><td>{descriptions[sid]}</td></tr>')
    st = stations["S07"]
    visit = next(d for d,n in st.notes if "anemometer" in n.lower())
    peer = peer_series(stations,"S07","wind_kmh")
    daily_ratio = (st.data.wind_kmh/peer.where(peer>=3))
    bad_cs = (flags.issue=="checksum failure").sum()
    void = (flags.issue=="void navigation fix").sum()
    body = f'''
<header><div class="mast">RIDGELINE <span>/</span> SCHOOLS WEATHER NETWORK</div><div class="folio">FIELD BULLETIN &nbsp; · &nbsp; SPRING 2025</div></header>
<main><div class="date">{first:%d %B} — {last:%d %B %Y} &nbsp; / &nbsp; UTC</div>
<h1>Which readings can we use?</h1>
<p class="deck">Use all eight stations in the spring summary. Apply the clock and replay repairs, omit the intervals marked below, and send the technician to <strong>Riverbend Farm</strong>.</p>
<section class="numbers"><div><strong>{100*usable/expected:.1f}<small>%</small></strong><span>of expected weather values usable</span></div>
<div><strong>{recorded:,}</strong><span>distinct station intervals recovered</span></div><div><strong>{int(expected/len(CHANNELS)-recorded):,}</strong><span>intervals missing at Plains Grange</span></div></section>
<div class="section"><h2>The six-week record</h2><div class="key"><i></i>Use <i class="repair"></i>Repair <i class="hold"></i>Partial or full hold</div></div>
<table><thead><tr><th>STATION</th><th><div class="axis"><span>1 MAR</span><span>22 MAR</span><span>11 APR</span></div></th><th>SPRING SUMMARY DECISION</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
<p class="caption">Each bar represents one UTC day. A hold can affect a single channel for ten minutes. Use the inclusive intervals in <b>flags.csv</b> for the exact cuts.</p>
<section class="field"><div><div class="eyebrow">RIVERBEND FARM &nbsp; / &nbsp; WIND SPEED</div><h2>The change at the cups</h2>
{wind_chart(daily_ratio,visit)}
<p class="caption">Daily farm speed relative to peers. The typical ratio fell from 1.05× before replacement to 0.26× afterward. The new cups may use a different scale.</p></div>
<div><div class="eyebrow">TECHNICIAN DISPATCH &nbsp; / &nbsp; ONE HOUR</div><h2>Check the scale first.</h2>
<p><b>0–15 min</b> Read the model plate and logger settings. Photograph the units and pulses per revolution.</p>
<p><b>15–45 min</b> Compare the cups with a reference anemometer at matching height over two ten-minute intervals. Check free rotation and wiring.</p>
<p><b>45–60 min</b> Save the settings and comparison. Change the scale only if confirmed. A model or unit check here could recover wind history. North Mesa needs a calibrated pressure reference.</p></div></section>
<footer><p><b>Accounting.</b> {usable:,} of {expected:,} expected channel readings pass these checks after repairs. Seven channels per slot, including wind direction. Missing slots count against coverage.</p>
<p><b>Receiver evidence.</b> {bad_cs} sentences failed checksum and {void} additional fixes were void. These exclusions apply only to GPS. Sources include the Ridgeline readings, install sheet and volunteer notebook.</p></footer></main>'''
    css = """
    @page{size:A4;margin:0}*{box-sizing:border-box}html{background:#e2e5e2;color:#1b3043}
    body{margin:8mm auto;background:#f9f6ed;width:210mm;min-height:297mm;padding:11mm 13mm 10mm;font:12px/1.36 'Segoe UI',Arial,sans-serif}
    header,.section,.axis,.key{display:flex;justify-content:space-between;align-items:center}
    header{border-top:4px solid #233a4b;border-bottom:1px solid #a6b2b3;padding:8px 0}
    .mast,.folio,.date,.eyebrow,th{font-size:9px;letter-spacing:1.1px;font-weight:700}.mast span{color:#7693a1;padding:0 4px}
    .folio,.date,.caption,.key,footer{color:#495d68}.date{margin-top:18px;text-transform:uppercase}
    h1,h2,.numbers strong{font-family:Georgia,'Times New Roman',serif;font-weight:normal}
    h1{font-size:43px;line-height:1.06;letter-spacing:-1.7px;margin:5px 0 8px}h2{font-size:23px;letter-spacing:-.6px;line-height:1.15;margin:0}
    .deck{font:16px/1.38 Georgia,serif;margin:0 0 15px;max-width:650px}.deck strong{font-weight:bold}
    .numbers{display:grid;grid-template-columns:1.12fr 1.05fr 1fr;border-block:1px solid #a6b2b3;padding:9px 0 10px}
    .numbers div+div{border-left:1px solid #c9d1cf;padding-left:18px}.numbers strong{display:block;font-size:32px;line-height:1.05;color:#2c5368}
    .numbers span{display:block;margin-top:3px;font-size:10px}.numbers small{font-size:20px}.section{margin:15px 0 6px}
    .key{font-size:9px;gap:4px}.key i{width:8px;height:8px;background:#d6dedc;margin-left:5px}.key .repair{background:#7a9aab}.key .hold{background:#344d63}
    table{width:100%;border-collapse:collapse;table-layout:fixed}th{text-align:left;font-size:8px;color:#526774;padding:5px 0;border-bottom:1px solid #93a4aa}
    th:first-child{width:27%}th:nth-child(2){width:25%}.axis{padding-right:14px;letter-spacing:.25px}
    td{padding:6px 0;border-bottom:1px solid #d2d8d3;font-size:12px;line-height:1.32}td:first-child{padding-right:8px;font-size:11.5px}td b{color:#477084}
    .track{padding-right:14px}.track svg{width:100%;display:block}.caption{font-size:10px;line-height:1.35;margin:6px 0 0}
    .field{display:grid;grid-template-columns:1fr 1.05fr;gap:20px;border-top:2px solid #3a5464;margin-top:14px;padding-top:10px}
    .eyebrow{color:#517487;font-size:8.4px;margin-bottom:4px}.field svg{width:100%;margin-top:5px}.field svg text{font:10px Arial,sans-serif;fill:#415968}
    .field div:nth-child(2) p{font-size:12px;margin:6px 0;line-height:1.35}.field b{color:#345d73}
    footer{margin-top:12px;border-top:1px solid #93a4aa;font-size:10.5px;line-height:1.35}footer p{margin:5px 0 0}
    @media print{html{background:white}body{margin:0;print-color-adjust:exact;-webkit-print-color-adjust:exact}}
    @media screen and (max-width:800px){body{width:100%;min-height:0;margin:0;padding:5vw}.field{grid-template-columns:1fr}.section{align-items:flex-start;gap:8px;flex-wrap:wrap}.folio{font-size:8px}.numbers div+div{padding-left:8px}h1{font-size:36px}}
    """
    target.write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Ridgeline · Spring network health</title><style>'+css+'</style><body>'+body+'</body></html>',encoding="utf-8")
    print(f"{usable:,} usable / {expected:,} expected values; {recorded:,} distinct station intervals.")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack",type=Path)
    build(parser.parse_args().pack,Path("report.html"))
