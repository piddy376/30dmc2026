import json
from datetime import datetime

import pytest

from make_your_own.manifest import build
from make_your_own.states import STATES

RUN = datetime(2026, 11, 29, 0)


def fake_results(d, isos):
    for iso in isos:
        for var in ("rain", "snow"):
            (d / f"{iso}_{var}.mp4").write_bytes(b"x")
            (d / f"{iso}_{var}.png").write_bytes(b"x")
            (d / f"{iso}_{var}.json").write_text(json.dumps(
                {"iso": iso, "var": var, "mp4": f"{iso}_{var}.mp4", "poster": f"{iso}_{var}.png",
                 "has_precip": var == "rain", "res": 5, "n_hex": 10}))


def test_manifest_complete(tmp_path):
    fake_results(tmp_path, ["lu", "it"])
    m = build(tmp_path, RUN, ["lu", "it"])
    assert m["run"] == "2026-11-29T00:00Z" and [s["iso"] for s in m["states"]] == ["it", "lu"]
    assert m["states"][0]["snow"]["mp4"] == "it_snow.mp4"
    assert m["states"][0]["rain"] == {"mp4": "it_rain.mp4", "poster": "it_rain.png", "has_precip": True}
    assert m["states"][0]["name"] == STATES["it"].name and m["generated"].endswith("Z")


def test_manifest_refuses_missing(tmp_path):
    fake_results(tmp_path, ["lu"]); (tmp_path / "lu_snow.mp4").unlink()
    with pytest.raises(FileNotFoundError):
        build(tmp_path, RUN, ["lu"])
