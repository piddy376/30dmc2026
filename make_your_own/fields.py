"""Fetch ECMWF Open Data IFS 0.1 deg precipitation, crop to the states box, and build per-hexagon series."""
import os
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import Literal

import numpy as np
import xarray as xr
from ecmwf.opendata import Client

STEPS = list(range(0, 145, 3)) + list(range(150, 241, 6))
BOX = (-26.0, 48.0, 27.0, 72.0)  # W, E, S, N; covers all 35 home territories


def _with_retry(call, what: str, tries: int = 3, wait: float = 60.0):
    """Run call(), retried (3 tries, 60 s back-off) because the Open Data CDN occasionally drops a request."""
    for attempt in range(1, tries + 1):
        try:
            return call()
        except Exception as exc:
            if attempt == tries:
                raise
            print(f"{what} failed ({exc!r}), retry {attempt}/{tries - 1} in {wait:.0f} s", flush=True)
            time.sleep(wait)


def latest_run(param: str) -> datetime:
    """Most recent complete 00 UTC run (the latest run with step 240, forced to 00 UTC)."""
    latest = _with_retry(
        lambda: Client("ecmwf").latest(stream="oper", type="fc", step=240, param=param, resol="0p1"), "latest")
    # latest() only returns runs whose step 240 exists, so the 00 UTC of that day is always complete
    return latest.replace(hour=0, minute=0, second=0, microsecond=0)


def _retrieve_with_retry(tries: int = 3, wait: float = 60.0, **request):
    """Open Data retrieve, retried because the CDN occasionally drops a long download."""
    return _with_retry(lambda: Client("ecmwf").retrieve(**request), "retrieve", tries, wait)


def fetch(param: Literal["tp", "sf"], run: datetime, out: Path) -> Path:
    """Retrieve the global GRIB, crop to BOX, write NetCDF variable `mm` [step, lat, lon] (lon -180..180 ascending)."""
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    target = out / f"{param}_{run:%Y%m%d%H}.nc"
    w, e, s, n = BOX
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        grib = os.path.join(tmp, f"{param}.grib2")
        _retrieve_with_retry(date=run.strftime("%Y%m%d"), time=run.hour, step=STEPS, stream="oper",
                             type="fc", levtype="sfc", param=param, resol="0p1", target=grib)
        ds = xr.open_dataset(grib, engine="cfgrib", backend_kwargs={"indexpath": ""})
        da = ds[param]
        steps = (da.step.values / np.timedelta64(1, "h")).astype(int)
        lon = ((da.longitude.values + 180) % 360) - 180
        da = da.assign_coords(step=steps, longitude=lon).sortby("longitude").sortby("latitude")
        da = da.sel(longitude=slice(w - 1e-3, e + 1e-3), latitude=slice(s - 1e-3, n + 1e-3))  # tolerance for float coords
        mm = xr.Dataset({"mm": (da * 1000).astype("float32").reset_coords(drop=True)})
        mm["mm"].attrs = {"units": "mm"}
        mm = mm.assign_coords(step=("step", steps))
        mm.load()
        ds.close()
        mm.to_netcdf(target)
    return target


def load(path: Path):
    """Return (steps_h int[step], lat1, lon1, mm float32[step, lat, lon])."""
    with xr.open_dataset(path) as ds:
        mm = ds["mm"].transpose("step", "latitude", "longitude")
        return (mm.step.values.astype(int), mm.latitude.values, mm.longitude.values,
                mm.values.astype(np.float32))


def hex_accumulations(index, mm: np.ndarray) -> np.ndarray:
    """Per-hexagon accumulation [step, hex]: reduced, clipped at 0, forced monotonic."""
    acc = np.stack([index.reduce(f) for f in mm])
    return np.maximum.accumulate(np.clip(acc, 0, None), axis=0)


def series(acc, steps_h, fph: int = 2):
    """Frame hours t, rate (mm/h) and total (mm) per frame and hexagon, interpolated from the step blocks."""
    steps = np.asarray(steps_h)
    t = np.arange(0, steps[-1] * fph + 1) / fph
    mid = (steps[1:] + steps[:-1]) / 2
    rate_blk = np.diff(acc, axis=0) / np.diff(steps)[:, None]
    rate = np.stack([np.interp(t, mid, rate_blk[:, i]) for i in range(acc.shape[1])], axis=1)
    total = np.stack([np.interp(t, steps, acc[:, i]) for i in range(acc.shape[1])], axis=1)
    return t, rate, total
