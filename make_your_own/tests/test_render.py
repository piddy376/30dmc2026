import json
import subprocess
from datetime import datetime

import numpy as np
from PIL import Image

from make_your_own.fields import STEPS
from make_your_own.geometry import country_shape
from make_your_own.render import render
from make_your_own.states import STATES

RUN = datetime(2026, 11, 29, 0)


def synthetic(iso, rate):
    """Uniform rate (mm/h) on a 0.1 deg grid over the country's bounds; first 24 h only, to keep runs short."""
    w, s, e, n = country_shape(STATES[iso].admin).bounds
    lat1 = np.arange(np.floor(s * 10) / 10 - 0.3, n + 0.35, 0.1)
    lon1 = np.arange(np.floor(w * 10) / 10 - 0.3, e + 0.35, 0.1)
    steps = np.array(STEPS[:9])                                   # 0..24 h
    mm = (rate * steps[:, None, None] * np.ones((1, len(lat1), len(lon1)))).astype(np.float32)
    return steps, lat1, lon1, mm


def probe(mp4):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height", "-of", "csv=p=0", str(mp4)],
                         capture_output=True, text=True, check=True).stdout.strip()
    return tuple(int(x) for x in out.split(","))


def test_render_frame_size_tall_and_wide(tmp_path):
    for iso in ("no", "tr"):
        r = render(STATES[iso], "rain", RUN, *synthetic(iso, rate=1.0), tmp_path, fph=1)
        assert probe(r.mp4) == (1080, 1350) and r.has_precip
        with Image.open(r.poster) as im:
            assert im.size == (1080, 1350)


def test_render_dry_overlay(tmp_path):
    r = render(STATES["il"], "snow", RUN, *synthetic("il", rate=0.0), tmp_path, fph=1)
    assert not r.has_precip and probe(r.mp4) == (1080, 1350)
    assert json.loads((tmp_path / "il_snow.json").read_text())["has_precip"] is False


def test_render_small_country_uses_res6(tmp_path):
    r = render(STATES["lu"], "rain", RUN, *synthetic("lu", rate=0.5), tmp_path, fph=1)
    assert r.res == 6 and r.n_hex >= 60
    meta = json.loads((tmp_path / "lu_rain.json").read_text())
    assert meta["mp4"] == "lu_rain.mp4" and meta["poster"] == "lu_rain.png" and meta["n_hex"] == r.n_hex
