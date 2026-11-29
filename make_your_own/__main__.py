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


def _parse_run(s: str, allow_latest: bool = False):
    if allow_latest and s == "latest":
        return None
    try:
        if len(s) != 10:
            raise ValueError
        return datetime.strptime(s, "%Y%m%d%H")
    except ValueError:
        sys.exit("--run must be " + ("'latest' or " if allow_latest else "") + "YYYYMMDDHH")


def _countries(s: str) -> list[str]:
    isos = [c.strip().lower() for c in s.split(",") if c.strip()]
    bad = [c for c in isos if c not in STATES]
    if bad:
        sys.exit(f"unknown country code(s): {', '.join(bad)}")
    return isos


def _one(flag: str, paths: list[Path]) -> Path:
    if len(paths) != 1:
        sys.exit(f"{flag} matched {len(paths)} files: {', '.join(map(str, paths))}; expected exactly one")
    return paths[0]


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="make_your_own")
    sub = p.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch"); f.add_argument("--param", choices=["tp", "sf"], required=True)
    f.add_argument("--run", default="latest"); f.add_argument("--out", type=Path, required=True)
    r = sub.add_parser("render"); r.add_argument("--iso", required=True)
    r.add_argument("--rain", type=Path, nargs="+", required=True)
    r.add_argument("--snow", type=Path, nargs="+", required=True)
    r.add_argument("--out", type=Path, required=True)
    m = sub.add_parser("manifest"); m.add_argument("--dir", type=Path, required=True)
    m.add_argument("--run", required=True); m.add_argument("--countries")
    a = p.parse_args(argv)

    if a.cmd == "fetch":
        run = _parse_run(a.run, allow_latest=True) or latest_run("tp")
        print(fetch(a.param, run, a.out))
    elif a.cmd == "render":
        if a.iso not in STATES:
            sys.exit(f"unknown iso {a.iso!r}")
        rain, snow = _one("--rain", a.rain), _one("--snow", a.snow)
        run = run_of(rain)
        if run_of(snow) != run:
            sys.exit(f"rain and snow are from different runs: {run:%Y%m%d%H} vs {run_of(snow):%Y%m%d%H}")
        for var, path in (("rain", rain), ("snow", snow)):
            steps, lat1, lon1, mm = load(path)
            res = render(STATES[a.iso], var, run, steps, lat1, lon1, mm, a.out)
            print(f"{a.iso} {var}: {res.mp4}")
    else:
        run = _parse_run(a.run)
        isos = _countries(a.countries) if a.countries else list(STATES)
        try:
            man = build(a.dir, run, isos)
        except FileNotFoundError as e:
            sys.exit(f"missing file: {e}")
        (a.dir / "manifest.json").write_text(json.dumps(man, indent=1))
        print(f"{a.dir / 'manifest.json'}: {len(man['states'])} states")
    return 0


if __name__ == "__main__":
    sys.exit(main())
