"""Evidence-led interval flags. Maintenance words select hypotheses, never prove them."""
import re

import numpy as np
import pandas as pd

from .network import CHANNELS, runs


def peer_series(stations, sid, channel):
    peers = [s.data[channel] for key, s in stations.items() if key != sid and not s.data.empty]
    if len(peers) < 2:
        return pd.Series(np.nan, index=stations[sid].data.index)
    matrix = pd.concat(peers, axis=1)
    return matrix.median(axis=1).where(matrix.count(axis=1) >= 2).reindex(stations[sid].data.index)


def basic_checks(st):
    d = st.data
    bounds = {"temp_c": (-90, 65), "rh_pct": (0,100), "pressure_hpa": (200,1100),
              "wind_kmh": (0,400), "wind_dir_deg": (0,360), "rain_mm": (0,np.inf), "ghi_wm2": (0,1600)}
    humid = d.rh_pct
    affected = pd.Series(False, index=d.index)
    for a,b in runs(humid.index[humid>=99], st.step):
        segment = humid.loc[a:b]
        if b-a >= pd.Timedelta(hours=6) and (segment>100).mean() >= .2:
            affected.loc[a:b] = True
            st.flag("rh_pct",a,b,"saturated humidity sensor","exclude",
                    f"Humidity stayed at {segment.min():g}–{segment.max():g}% across {len(segment)} samples including {(segment>100).sum()} above 100%; omit this episode.")
    for ch in CHANNELS:
        x = d[ch]
        st.mark(ch,x.index[x.isna()],"missing measurement","exclude","The channel has no finite numerical reading.")
        bad = ~x.between(*bounds[ch]) & x.notna()
        if ch == "rh_pct":
            bad &= ~affected
        spike = pd.Series(False, index=x.index)
        if ch == "temp_c":
            prev, nxt = x.shift(), x.shift(-1)
            adjacent = x.index.to_series().diff().eq(st.step)
            spike = ((x-prev).abs()>15) & ((x-nxt).abs()>15) & ((prev-nxt).abs()<3) & adjacent & adjacent.shift(-1,fill_value=False)
            for t in x.index[spike]:
                i = x.index.get_loc(t)
                st.flag(ch,t,t,"isolated temperature spike","exclude",
                        f"Temperature reads {x.iloc[i]:g} °C between {prev.iloc[i]:g} and {nxt.iloc[i]:g} °C one interval either side.")
        st.mark(ch,x.index[bad & ~spike],"outside measurement range","exclude",f"Value falls outside the screening range for {ch} ({bounds[ch][0]:g} to {bounds[ch][1]:g}).")
        valid = x.notna() & ~bad
        if ch == "rh_pct":
            valid &= ~affected & (x<99)
        if ch in ("ghi_wm2","rain_mm","wind_kmh"):
            valid &= x>0
        if ch == "wind_dir_deg":
            valid &= d.wind_kmh>2
        groups = (x.ne(x.shift()) | x.index.to_series().diff().ne(st.step)).cumsum()
        sizes = x.groupby(groups).transform("size")
        frozen = valid & ((sizes-1)*st.step >= pd.Timedelta(hours=12))
        for _, seg in x[frozen].groupby(groups[frozen]):
            st.flag(ch,seg.index[0],seg.index[-1],"unchanging sensor","exclude",
                    f"Exactly {seg.iloc[0]:g} repeats for {len(seg)} consecutive samples over at least 12 hours.")
    # Clear astronomical night, allowing for interval-end labels and twilight.
    idx = d.index - st.step/2
    hour = idx.hour + idx.minute/60 + st.meta.lon/15
    decl = np.radians(23.44*np.sin(2*np.pi*(idx.dayofyear-81)/365.25))
    lat = np.radians(st.meta.lat)
    sine_alt = np.sin(lat)*np.sin(decl)+np.cos(lat)*np.cos(decl)*np.cos(np.radians(15*(hour-12)))
    night = (sine_alt < np.sin(np.radians(-12))) & (d.ghi_wm2>50)
    st.mark("ghi_wm2",d.index[night],"sunlight in deep night","exclude","Irradiance exceeds 50 W/m² with the estimated solar centre below −12° after clock reconciliation.")


def pressure(st, peer):
    x = st.data.pressure_hpa
    residual = x-peer
    jump = residual.diff()
    consecutive = x.index.to_series().diff().eq(st.step)
    local_jump = x.diff()
    candidates = (jump.abs()>3) & (local_jump.abs()>3) & (jump*local_jump>0)
    for t in x.index[candidates & consecutive]:
        pre = residual.loc[t-pd.Timedelta(days=3):t-st.step].dropna()
        post = residual.loc[t:t+pd.Timedelta(days=3)].dropna()
        if min(len(pre),len(post)) < 12:
            continue
        size = jump.loc[t]
        if abs(post.median()-pre.median()-size)>1.5:
            continue
        # Only extend through days consistent with the new baseline.
        tail = residual.loc[t:]
        reversed_days = (tail.resample("D").median()-pre.median()).abs() < abs(size)*.4
        ends = reversed_days.index[reversed_days & (reversed_days.index>t)]
        end = ends[0]-st.step if len(ends) else x.index[-1]
        st.flag("pressure_hpa",t,end,"pressure baseline step","exclude",
                f"Pressure moves {x.diff().loc[t]:+.1f} hPa in one sample and the three-day peer-relative median changes {post.median()-pre.median():+.1f} hPa; withhold until reference calibration.")


def silent_sensors(st, stations):
    """Night, calm air and saturation are ordinary unless other evidence disagrees."""
    settings = (("ghi_wm2", 0, 300), ("wind_kmh", 0, 5), ("rh_pct", 100, 60))
    for channel, constant, threshold in settings:
        x = st.data[channel]
        for a,b in runs(x.index[x==constant],st.step):
            if b-a < pd.Timedelta(hours=36):
                continue
            peer = peer_series(stations,st.sid,channel).loc[a:b]
            evidence = peer < threshold if channel=="rh_pct" else peer > threshold
            if evidence.sum()*st.step < pd.Timedelta(hours=8):
                continue
            if channel=="ghi_wm2":
                st.mark(channel,peer.index[evidence],"silent daylight sensor","exclude",
                        "Solar output stayed at zero for over 36 hours while peers exceeded 300 W/m² for at least eight hours; omit those bright intervals.")
            else:
                st.flag(channel,a,b,"peer-contradicted flatline","exclude",
                        f"Exactly {constant} persisted for over 36 hours with at least eight hours of contrasting peer readings (median threshold {threshold}).")


def service_checks(st, stations):
    d = st.data
    for day, note in st.notes:
        if re.search(r"anemometer|wind sensor",note,re.I):
            ref = peer_series(stations,st.sid,"wind_kmh")
            ratio = (d.wind_kmh/ref).where(ref>=3)
            pre = ratio.loc[:day-st.step].resample("D").median().dropna().tail(14)
            post = ratio.loc[day+pd.Timedelta(days=1):].resample("D").median().dropna()
            if len(pre)>=4 and len(post)>=4 and ((post<pre.median()*.55).mean()>.85 or (post>pre.median()*1.8).mean()>.85):
                start = max(day,d.index[0])
                st.flag("wind_kmh",start,d.index[-1],"wind scale change","exclude",
                        f"Daily station/peer speed ratios shift from median {pre.median():.2f} to {post.median():.2f} across the anemometer visit; quarantine from the service day (hour uncertain) until scale verification.")
        if re.search(r"paint|shield|exposure",note,re.I):
            ref = peer_series(stations,st.sid,"temp_c")
            residual = d.temp_c-ref
            bright, dark = d.ghi_wm2>500, d.ghi_wm2<5
            pre = residual.index<day
            post = residual.index>=day+pd.Timedelta(days=1)
            def change(mask):
                before, after = residual[mask & pre].dropna(), residual[mask & post].dropna()
                if min(len(before),len(after))<50:
                    return np.nan
                return after.median()-before.median()
            light, night = change(bright),change(dark)
            if light>1.5 and light-night>1.2:
                st.mark("temp_c",d.index[bright & (d.index>=day)],"possible sun exposure bias","exclude",
                        f"After the exposure work, the bright-hour peer difference rises {light:.1f} °C versus {night:+.1f} °C in darkness; withhold readings above 500 W/m² pending a shield comparison.")
        if re.search(r"funnel|rain gauge|bucket",note,re.I):
            x = d.rain_mm
            history = x.loc[:day-pd.Timedelta(days=1)]
            threshold = max(2, 5*history.quantile(.999)) if len(history) else 2
            wet = x.loc[day:day+pd.Timedelta(days=1)-st.step]
            bursts = wet[wet>threshold]
            ref = peer_series(stations,st.sid,"rain_mm")
            for a,b in runs(bursts.index,st.step):
                amount = x.loc[a:b].sum()
                if amount<5 or ref.loc[a:b].sum(min_count=1)>=amount/4 or ref.loc[a:b].isna().all():
                    continue
                prior = x.loc[:a-st.step]
                tips = prior.index[prior>0]
                dry_start = tips[-1]+st.step if len(tips) else x.index[0]
                # First independently wet day bounds demonstrable undercatch.
                peers = [s.data.rain_mm.resample("D").sum(min_count=1) for s in stations.values() if s.sid!=st.sid]
                if not peers:
                    continue
                daily = pd.concat(peers,axis=1).median(axis=1)
                evidence = daily.loc[dry_start.ceil("D"):a.floor("D")-pd.Timedelta(days=1)]
                wet_days = evidence.index[evidence>=2]
                if len(wet_days) and a-dry_start>=pd.Timedelta(days=1):
                    st.flag("rain_mm",wet_days[0],b,"blocked gauge and release","exclude",
                            f"Gauge stayed dry through a regional wet spell then recorded {amount:.1f} mm near the logged funnel cleaning; omit affected totals without reallocating tips.")


def terrain_keep(st, stations):
    """Retain high-site station pressure if a hydrostatic estimate and dynamics agree."""
    others = [s for s in stations.values() if s.sid!=st.sid and not s.data.empty]
    if not others:
        return
    near = min(others,key=lambda s:abs(s.meta.elevation_m-st.meta.elevation_m))
    dz = st.meta.elevation_m-near.meta.elevation_m
    if dz<800:
        return
    x = st.data.pressure_hpa
    ref = near.data.pressure_hpa.reindex(x.index)
    expected = ref*np.exp(-dz/8200)
    if (x-expected).abs().median()<12 and x.corr(ref)>.85:
        st.flag("pressure_hpa",x.index[0],x.index[-1],"high elevation pressure","keep",
                f"At {st.meta.elevation_m:g} m the median station pressure is {x.median():.1f} hPa and tracks {near.sid} (r={x.corr(ref):.2f}) after allowing for elevation.")


def inspect(stations):
    for st in stations.values():
        if st.data.empty:
            continue
        basic_checks(st)
        silent_sensors(st,stations)
        pressure(st,peer_series(stations,st.sid,"pressure_hpa"))
        service_checks(st,stations)
        terrain_keep(st,stations)
