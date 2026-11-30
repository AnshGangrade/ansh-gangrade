"""Synthetic fixtures are redistributable and exercise the public CLI."""
from functools import reduce
from operator import xor
from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from src.navigation import parse
from src.network import CHANNELS, COLUMNS, Station, reconcile
from src.sensors import basic_checks, pressure, silent_sensors

STEP = pd.Timedelta(minutes=10)


def sentence(log, body):
    return f"{log},${body}*{reduce(xor,body.encode(),0):02X}"


def sample(times):
    d = pd.DataFrame(0., index=pd.DatetimeIndex(times,name="timestamp_utc"),columns=CHANNELS)
    d["pressure_hpa"] = 900 + np.sin(np.arange(len(d))/10)
    d["rh_pct"] = 85.
    d["temp_c"] = 5 + np.sin(np.arange(len(d)))
    return Station("OTHER",pd.Series({"lat":40.,"lon":-105.}),STEP,d,[],[])


def test_checksum_coordinates_and_gga():
    line = sentence("2030-01-01","GNRMC,120000,A,4000.000,N,10530.000,W,0,0,010130,,,A")
    assert parse(line).point == (40.,-105.5)
    assert parse(line).utc == pd.Timestamp("2030-01-01 12:00")
    assert parse(line.replace("4000","4100")).error == "checksum failure"
    assert parse(sentence("2030-01-01","GPGGA,120000,4000,N,10530,W,0,5,1,5,M,0,M,,")).error == "no position fix"
    assert parse(sentence("2030-01-01","GPRMC,120000,V,,,,,,,010130,,,N")).error == "void navigation fix"
    assert parse(sentence("2030-01-01","GPGGA,120000,4061,N,10530,W,1,5,1,5,M,0,M,,")).error


def test_reboot_changes_second_occurrence_only():
    utc = pd.date_range("2030-02-15",periods=72,freq=STEP)
    labels = utc.where(utc < utc[31], utc - pd.Timedelta(hours=2))
    st = sample(labels)
    for i in range(0,len(utc),6):
        body = f"GPRMC,{utc[i]:%H%M%S},A,4000,N,10530,W,0,0,{utc[i]:%d%m%y},,,A"
        st.fixes.append(parse(sentence(str(labels[i]),body)))
    reconcile(st)
    assert st.data.index.tolist() == utc.tolist()
    assert len(st.flags)==1 and "row 32 through 72" in st.flags[0][-1]


def test_replay_conflict_gap_and_off_grid():
    times = pd.date_range("2032-08-01",periods=15,freq=STEP)
    st = sample(times.delete(3))
    original = st.data.copy()
    conflict = original.iloc[[4]].copy()
    conflict["temp_c"] += 2
    extra = original.iloc[[7]].copy()
    extra.index += pd.Timedelta(minutes=2)
    st.data = pd.concat([original,original.iloc[[0]],conflict,extra])
    reconcile(st)
    issues = [r[4] for r in st.flags]
    assert sorted(issues)==sorted(["conflicting duplicate","identical replay","missing intervals","off cadence"])
    assert times[3] not in st.data.index and conflict.index[0] not in st.data.index


def test_station_jump_required_for_pressure_step():
    ts = pd.date_range("2028-01-01",periods=144*7,freq=STEP)
    st = sample(ts)
    peer = st.data.pressure_hpa.copy()
    peer.iloc[400:] += 6
    pressure(st,peer)
    assert not st.flags
    st.data["pressure_hpa"] = peer
    pressure(st,peer-6*(ts>=ts[400]))
    assert len(st.flags)==1 and st.flags[0][2]==ts[400].strftime("%Y-%m-%d %H:%M")


def test_flatline_spike_and_real_zeros():
    ts = pd.date_range("2028-01-01",periods=220,freq=STEP)
    st = sample(ts)
    st.data.loc[ts[10]:ts[90],"temp_c"] = -6
    st.data.loc[ts[170],"temp_c"] = 85
    st.data["rh_pct"] = 100.
    basic_checks(st)
    assert {r[4] for r in st.flags}=={"unchanging sensor","isolated temperature spike"}
    assert all(r[1]=="temp_c" for r in st.flags)


def test_cli_in_unrelated_working_directory(tmp_path):
    pack = tmp_path/"another pack"
    (pack/"data").mkdir(parents=True)
    (pack/"gps").mkdir()
    st = sample(pd.date_range("2031-05-01",periods=16,freq="15min"))
    st.data.to_csv(pack/"data/OTHER.csv")
    (pack/"stations.csv").write_text("station_id,name,lat,lon,elevation_m,installed,logger_interval_min\nOTHER,Test,40,-105,1300,2030-01-01,15\n")
    (pack/"gps/OTHER.nmea").write_text(sentence("2031-05-01","GPRMC,000000,A,4000,N,10500,W,0,0,010531,,,A"))
    script = Path(__file__).resolve().parents[1]/"checker.py"
    subprocess.run([sys.executable,str(script),str(pack)],cwd=tmp_path,check=True)
    flags = pd.read_csv(tmp_path/"flags.csv")
    assert flags.columns.tolist()==COLUMNS
    assert flags.empty
    assert not (pack/"flags.csv").exists()


@pytest.mark.parametrize("reference, expected", [(0,False), (600,True)])
def test_zero_solar_requires_daylight_evidence(reference, expected):
    times = pd.date_range("2028-04-01", periods=3*144, freq=STEP)
    stations = {sid: sample(times) for sid in ["Hill","Mesa","Farm"]}
    for sid, st in stations.items():
        st.sid = sid
        if sid != "Hill":
            st.data.loc[(times.hour>=15) & (times.hour<21),"ghi_wm2"] = reference
    silent_sensors(stations["Hill"], stations)
    flags = stations["Hill"].flags
    assert bool(flags) == expected
    assert all(row[1]=="ghi_wm2" and row[2].endswith("15:00") for row in flags)
