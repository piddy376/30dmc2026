import pytest

from make_your_own.__main__ import main


def fails(argv, msg):
    with pytest.raises(SystemExit) as e:
        main(argv)
    assert isinstance(e.value.code, str) and msg in e.value.code


def test_unknown_country(tmp_path):
    fails(["manifest", "--dir", str(tmp_path), "--run", "2026112900", "--countries", "lu,xx"],
          "unknown country code(s): xx")


def test_two_rain_paths(tmp_path):
    fails(["render", "--iso", "lu", "--rain", "a/tp_2026112900.nc", "b/tp_2026112900.nc",
           "--snow", "sf_2026112900.nc", "--out", str(tmp_path)], "--rain matched 2 files")


def test_bad_run(tmp_path):
    fails(["manifest", "--dir", str(tmp_path), "--run", "latest"], "--run must be YYYYMMDDHH")
    fails(["fetch", "--param", "tp", "--run", "yesterday", "--out", str(tmp_path)], "'latest' or YYYYMMDDHH")


def test_countries_whitespace_and_case(tmp_path):
    # parsed fine, then fails on missing renders (not a KeyError)
    fails(["manifest", "--dir", str(tmp_path), "--run", "2026112900", "--countries", "LU, it"], "missing file")
