"""Generate an interval-level weather quality ledger from a Ridgeline-format pack."""
import argparse
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd

from src.network import COLUMNS, read_pack
from src.sensors import inspect


def analyze(pack):
    stations = read_pack(pack)
    inspect(stations)
    flags = pd.DataFrame([row for st in stations.values() for row in st.flags], columns=COLUMNS)
    return stations, flags.drop_duplicates().sort_values(["station_id","start_utc","channel","issue"], kind="stable")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", type=Path)
    args = parser.parse_args()
    stations, flags = analyze(args.pack)
    target = Path.cwd()/"flags.csv"
    with NamedTemporaryFile(mode="w", encoding="utf-8", newline="", dir=target.parent,
                            delete=False, suffix=".tmp") as out:
        flags.to_csv(out,index=False)
    Path(out.name).replace(target)
    print(f"{len(stations)} stations checked; {len(flags)} flags written to {target}")


if __name__ == "__main__":
    main()
