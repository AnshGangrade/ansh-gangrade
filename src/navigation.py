"""Read receiver evidence in acquisition order, independently of logger time."""
from dataclasses import dataclass
from datetime import datetime
from functools import reduce
from math import asin, cos, radians, sin, sqrt
from operator import xor

import pandas as pd


@dataclass
class Fix:
    logger: pd.Timestamp
    kind: str
    utc: pd.Timestamp | None = None
    point: tuple | None = None
    error: str = ""


def coordinate(value, hemisphere, latitude):
    degrees, minutes = divmod(float(value), 100)
    limit, positive, negative = (90, "N", "S") if latitude else (180, "E", "W")
    decimal = degrees + minutes / 60
    if hemisphere not in (positive, negative) or not (0 <= decimal <= limit and 0 <= minutes < 60):
        raise ValueError("invalid coordinate")
    return decimal if hemisphere == positive else -decimal


def distance(a, b):
    lat, lon = map(radians, a)
    other_lat, other_lon = map(radians, b)
    h = sin((other_lat-lat)/2)**2 + cos(lat)*cos(other_lat)*sin((other_lon-lon)/2)**2
    return 12742 * asin(sqrt(min(1, h)))


def parse(line):
    timestamp, sentence = line.strip().split(",", 1)
    fix = Fix(pd.Timestamp(timestamp), sentence[1:6])
    try:
        body, checksum = sentence[1:].rsplit("*", 1)
        if not sentence.startswith("$") or len(checksum) != 2 or reduce(xor, body.encode("ascii"), 0) != int(checksum, 16):
            fix.error = "checksum failure"
            return fix
        fields = body.split(",")
        if fix.kind.endswith("RMC"):
            if fields[2] != "A":
                fix.error = "void navigation fix"
                return fix
            start = 3
            utc = datetime.strptime(fields[9] + fields[1].split(".")[0], "%d%m%y%H%M%S")
            fix.utc = pd.Timestamp(utc)
        elif fix.kind.endswith("GGA"):
            if int(fields[6]) <= 0:
                fix.error = "no position fix"
                return fix
            start = 2
        else:
            fix.error = "unsupported sentence"
            return fix
        fix.point = (coordinate(*fields[start:start+2], True), coordinate(*fields[start+2:start+4], False))
    except (IndexError, ValueError, UnicodeError):
        fix.error = "malformed navigation fields"
        fix.utc = None
    return fix


def clock_segments(fixes):
    """Group successive trusted RMC anchors by rounded UTC-minus-logger minutes."""
    groups = []
    for fix in fixes:
        if fix.utc is None or fix.error:
            continue
        seconds = (fix.utc - fix.logger).total_seconds()
        offset = round(seconds / 60)
        if abs(seconds - 60 * offset) > 5:
            continue
        if not groups or groups[-1][0] != offset:
            groups.append((offset, []))
        groups[-1][1].append(fix)
    return [(offset, anchors) for offset, anchors in groups if len(anchors) >= 3]
