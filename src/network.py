"""Load the pack and reconcile logger rows before comparing sensors."""
from dataclasses import dataclass, field
from pathlib import Path
import re

import numpy as np
import pandas as pd

from .navigation import clock_segments, distance, parse

CHANNELS = ["temp_c", "rh_pct", "pressure_hpa", "wind_kmh", "wind_dir_deg", "rain_mm", "ghi_wm2"]
COLUMNS = ["station_id", "channel", "start_utc", "end_utc", "issue", "action", "note"]
FORMAT = "%Y-%m-%d %H:%M"


def runs(times, step):
    """Inclusive intervals, never crossing an absent sample."""
    times = pd.DatetimeIndex(times).unique().sort_values()
    if len(times):
        cut = np.flatnonzero(np.diff(times) != step.to_timedelta64()) + 1
        for indices in np.split(np.arange(len(times)), cut):
            yield times[indices[0]], times[indices[-1]]


@dataclass
class Station:
    sid: str
    meta: pd.Series
    step: pd.Timedelta
    data: pd.DataFrame
    fixes: list
    notes: list
    flags: list = field(default_factory=list)

    def flag(self, channel, start, end, issue, action, note):
        self.flags.append([self.sid, channel, start.strftime(FORMAT), end.strftime(FORMAT), issue, action, note])

    def mark(self, channel, timestamps, issue, action, note):
        for a, b in runs(timestamps, self.step):
            self.flag(channel, a, b, issue, action, note)


def reconcile(st):
    d, step = st.data, st.step
    labels = d.index.to_series().reset_index(drop=True)
    segments = clock_segments(st.fixes)
    offsets = np.zeros(len(d), dtype=int)
    previous, first = 0, 0
    for minutes, anchors in segments:
        if minutes == previous:
            continue
        delta = pd.Timedelta(minutes=minutes - previous)
        anchor = anchors[0].logger.floor("min")
        choices = labels[(labels.diff() == step - delta) & (labels.index >= first)
                         & (labels <= anchor) & (labels >= anchor - pd.Timedelta(hours=6))]
        if len(choices) == 1:
            first = int(choices.index[0])
        elif len(segments) == 1 and abs(labels.iloc[0]-anchor) <= pd.Timedelta(hours=2):
            first = 0
        else:
            st.flag("all", anchors[0].logger, anchors[-1].logger, "unresolved clock offset", "exclude",
                    f"Valid RMC fixes imply UTC minus logger {minutes:+d} minutes but the record boundary is ambiguous; withhold these logger labels pending alignment.")
            continue
        offsets[first:] = minutes
        previous = minutes
    d.index = pd.DatetimeIndex(labels + pd.to_timedelta(offsets, unit="min"))
    for indices in np.split(np.arange(len(d)), np.flatnonzero(np.diff(offsets)) + 1):
        i, j = indices[0], indices[-1]
        if offsets[i]:
            st.flag("all", d.index[i], d.index[j], "logger clock offset", "correct",
                    f"Add {offsets[i]:+d} minutes to logger labels from weather row {i+1} through {j+1} (1-based), as supported by dated RMC fixes.")
    replay = d.reset_index().duplicated().to_numpy()
    st.mark("all", d.index[replay], "identical replay", "correct",
            "Rows repeat the timestamp and every channel value; retain one identical copy.")
    d = d.iloc[~replay]
    conflict_mask = d.index.duplicated(keep=False)
    conflicts = d.index[conflict_mask]
    st.mark("all", conflicts, "conflicting duplicate", "exclude",
            "Different measurements share this UTC label; withhold both pending clock evidence.")
    d = d.iloc[~conflict_mask].sort_index()
    st.data = d
    if d.empty:
        return
    # Use the dominant phase of the station's declared cadence.
    phase = (d.index - d.index[0]) % step
    nominal = pd.Series(phase).mode().iloc[0]
    st.mark("all", d.index[phase != nominal], "off cadence", "exclude",
            "Timestamp falls outside the dominant phase of the declared logging interval.")
    grid = pd.date_range(d.index[0]+nominal, d.index[-1], freq=step)
    st.mark("all", grid.difference(d.index).difference(conflicts),
            "missing intervals", "exclude", "Expected logger intervals are absent; leave the gap unfilled.")


def gps_checks(st):
    good = [f for f in st.fixes if f.point]
    current = 0
    for f in st.fixes:
        if f.utc is not None:
            current = round((f.utc-f.logger).total_seconds()/60)
        if f.error:
            t = f.logger + pd.Timedelta(minutes=current)
            st.flag("metadata", t, t, f.error, "exclude",
                    f"Discard only the {f.kind} sentence with {f.error} at logger time {f.logger}; weather channels remain eligible.")
    if not good or st.data.empty:
        return
    center = tuple(np.median([f.point for f in good], axis=0))
    spread = np.percentile([distance(center, f.point) for f in good], 95)
    mismatch = distance(center, (st.meta.lat, st.meta.lon))
    if len(good) >= 12 and spread < .1 and mismatch > 1:
        st.flag("metadata", st.data.index.min(), st.data.index.max(), "install coordinates disagree", "correct",
                f"{len(good)} valid fixes cluster within {spread*1000:.0f} m (95%) of {center[0]:.5f}, {center[1]:.5f}; use that provisional position ({mismatch:.1f} km from sheet) pending field confirmation.")
    elif len(good) >= 12 and spread < .1:
        for f in good:
            if distance(center, f.point) > 1:
                t = f.utc if f.utc is not None else f.logger
                st.flag("metadata", t, t, "isolated position excursion", "exclude",
                        f"The {f.kind} position is over 1 km from the stable receiver cluster; discard this position.")


def read_pack(path):
    path = Path(path)
    meta = pd.read_csv(path/"stations.csv", dtype={"station_id": str}).set_index("station_id", verify_integrity=True)
    log = path/"maintenance_log.md"
    notes = re.findall(r"^(\d{4}-\d\d-\d\d)\s+(\S+)\s+(.+)$", log.read_text(encoding="utf-8") if log.exists() else "", re.M)
    stations = {}
    for sid, row in meta.iterrows():
        d = pd.read_csv(path/"data"/f"{sid}.csv", parse_dates=["timestamp_utc"]).set_index("timestamp_utc")
        if d.empty or not isinstance(d.index, pd.DatetimeIndex) or d.index.hasnans:
            raise ValueError(f"{sid}: empty file or invalid timestamp")
        d = d[CHANNELS].apply(pd.to_numeric, errors="coerce").replace([np.inf,-np.inf], np.nan)
        gps = path/"gps"/f"{sid}.nmea"
        fixes = [parse(line) for line in gps.read_text(encoding="ascii", errors="replace").splitlines() if line.strip()] if gps.exists() else []
        step = pd.Timedelta(minutes=float(row.logger_interval_min))
        if step <= pd.Timedelta(0):
            raise ValueError(f"{sid}: invalid cadence")
        st = Station(sid,row,step,d,fixes,[(pd.Timestamp(t),n) for t,s,n in notes if s==sid])
        if not fixes:
            st.flag("metadata", d.index.min(), d.index.max(), "no GPS log", "exclude", "No receiver sentences are available to verify time or position.")
        reconcile(st)
        gps_checks(st)
        stations[sid] = st
    return stations
