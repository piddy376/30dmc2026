"""CLI: fetch one param, render one country (rain + snow), write the manifest."""
import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

from make_your_own.fields import fetch, latest_run, load
from make_your_own.manifest import build
from make_your_own.render import render
from make_your_own.states import STATES


def run_of(path: Path) -> datetime:
    m = re.fullmatch(r"(?:tp|sf)_(\d{10})\.nc", Path(path).name)
    if not m:
        raise SystemExit(f"cannot read the run from file name {Path(path).name} (expected tp|sf_YYYYMMDDHH.nc)")
    return datetime.strptime(m.group(1), "%Y%m%d%H")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="make_your_own")
    sub = p.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch"); f.add_argument("--param", choices=["tp", "sf"], required=True)
    f.add_argument("--run", default="latest"); f.add_argument("--out", type=Path, required=True)
    r = sub.add_parser("render"); r.add_argument("--iso", required=True)
    r.add_argument("--rain", type=Path, required=True); r.add_argument("--snow", type=Path, required=True)
    r.add_argument("--out", type=Path, required=True)
    m = sub.add_parser("manifest"); m.add_argument("--dir", type=Path, required=True)
    m.add_argument("--run", required=True); m.add_argument("--countries")
    a = p.parse_args(argv)

    if a.cmd == "fetch":
        run = latest_run("tp") if a.run == "latest" else datetime.strptime(a.run, "%Y%m%d%H")
        print(fetch(a.param, run, a.out))
    elif a.cmd == "render":
        if a.iso not in STATES:
            sys.exit(f"unknown iso {a.iso!r}")
        run = run_of(a.rain)
        if run_of(a.snow) != run:
            sys.exit(f"rain and snow are from different runs: {run:%Y%m%d%H} vs {run_of(a.snow):%Y%m%d%H}")
        for var, path in (("rain", a.rain), ("snow", a.snow)):
            steps, lat1, lon1, mm = load(path)
            res = render(STATES[a.iso], var, run, steps, lat1, lon1, mm, a.out)
            print(f"{a.iso} {var}: {res.mp4}")
    else:
        run = datetime.strptime(a.run, "%Y%m%d%H")
        isos = a.countries.split(",") if a.countries else list(STATES)
        try:
            man = build(a.dir, run, isos)
        except FileNotFoundError as e:
            sys.exit(f"missing file: {e}")
        (a.dir / "manifest.json").write_text(json.dumps(man, indent=1))
        print(f"{a.dir / 'manifest.json'}: {len(man['states'])} states")
    return 0


if __name__ == "__main__":
    sys.exit(main())
