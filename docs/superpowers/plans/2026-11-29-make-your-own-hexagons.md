# Make your own: rain and snow hexagons — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A daily GitHub Action renders a Day 20-style 3D hexagon rain video and snow video for each of ECMWF's 35 Member and Co-operating States from the latest IFS 9 km run, and publishes them with a picker page where anyone downloads (or saves to Photos) their country's MP4.

**Architecture:** A small Python package `make_your_own/` in the book repo lifts the Day 20 Italy/Alps rendering into functions keyed by country and variable. `.github/workflows/make-your-own.yml` fetches `tp` and `sf` once, cropped to a Europe/Middle East box. It then renders one matrix job per country and force-pushes a single fresh commit (MP4s, posters, `manifest.json`, `index.html`) to the `gh-pages` branch of the public repo `piddy376/30dmc2026-videos`. The book gets one page that links to that picker.

**Tech Stack:** Python 3.12, ecmwf-opendata, xarray + cfgrib, h3 4.x, shapely 2, cartopy (Natural Earth 10m), matplotlib (Agg), qrcode, ffmpeg (libx264), pytest; plain HTML/JS for the picker; GitHub Actions + Pages.

**Spec:** `docs/superpowers/specs/2026-11-29-make-your-own-hexagons-design.md`

## Global Constraints

- Data: ECMWF Open Data, `stream="oper"`, `type="fc"`, `resol="0p1"`, 00 UTC run; steps `list(range(0,145,3)) + list(range(150,241,6))`; `tp` = rain, `sf` = snow (metres → mm ×1000).
- Countries: exactly the 35 Natural Earth `ADMIN` names in `calendar/page_december.py:37-39`; Morocco cut with `shapely.box(-20, 15, -8.6, 27.67)` removed (`calendar/page_december.py:46`). Borders otherwise Natural Earth 10m `admin_0_countries` as shipped.
- Video: H.264 MP4, `yuv420p`, `+faststart`, exactly 1080×1350 px, 24 fps, 2 frames per forecast hour + 1 s hold at each end (~22 s), ≤ 8 MB per file.
- Look: Day 20 light theme (`BG #ffffff, INK #222222, MUT #6b6b6b, LAND #f3f5f7, COAST #111111, EDGE #ffffff`), mode "both" (height = total so far, colour = rate now, tint floor `0.10 + 0.25*norm(total)`), camera elevation 35°. Rain colormap `YlGnBu`; snow colormap `["#cfd8ec","#9fb3dd","#7a86c9","#6a56b0","#55308f","#3a145f"]`.
- On every frame: ECMWF logo `assets/ECMWF_Core_Logo_RGB.png`; QR code to `PAGE_URL = "https://piddy376.github.io/30dmc2026-videos/"` labelled "Make your own"; footer exactly `© ECMWF · Source: www.ecmwf.int · IFS 9 km open data · CC BY 4.0 · Just for fun, not an official ECMWF product`.
- Hexagon resolution: count res-5 cells whose centre is in the country; < 150 → res 6; > 2500 → res 4; else res 5. Never finer than res 6.
- Hosting: `piddy376/30dmc2026-videos` (public), Pages from `gh-pages`; one orphan commit, force-pushed daily. Force-push only ever to that branch of that repo, never to `30dmc2026`.
- Book repo: no GitHub Releases (Zenodo webhook is live). Existing `deploy.yml` untouched.
- Commits: no `Co-Authored-By` lines (Emma's hard rule). Work on branch `make-your-own`; stage files by name; read `git diff --cached` before each commit.
- Tests: `.venv/bin/python -m pytest make_your_own/tests -v` from the repo root.

## Review Focus

1. **Far-flung territories:** France, Norway, Denmark, Portugal and Spain must render the home territory only (no Greenland, Svalbard, Azores/Madeira, French Guiana, Canaries). Pinned by `test_shape_drops_far_territories` in Task 1. Note that Spain's Canaries sit more than 3° from the mainland, so they drop under the notebook's rule. Expected and accepted.
2. **Tiny countries:** Luxembourg and Montenegro must get no NaN or empty hexagons at res 6, where many hexagons contain no grid point. Pinned by `test_reduce_small_country_no_nan` in Task 1.
3. **Dry run for a country:** Israel or Morocco with zero snow must produce a valid video with the "No snow forecast for <name> in this run" overlay, and `has_precip: false` in the manifest. Pinned by `test_render_dry_overlay` in Task 3.
4. **Extreme shapes in 4:5:** tall Norway and wide Türkiye must fit the map inside the frame at exactly 1080×1350, without the columns or labels clipping. Pinned by `test_render_frame_size_tall_and_wide` in Task 3.
5. **Partial failure:** if any country's render fails, nothing is published, so yesterday's complete set stays live and the manifest never points at a missing file. Pinned by `test_manifest_refuses_missing` in Task 4, plus `needs:` gating in Task 6.

---

## File structure

```
make_your_own/
  __init__.py
  __main__.py        # CLI: fetch | render | manifest            (Task 4)
  states.py          # the 35 states: iso, admin, display name, group (Task 1)
  geometry.py        # country shape, res choice, HexIndex       (Task 1)
  fields.py          # fetch+crop, load, per-hexagon accumulations, time series (Task 2)
  render.py          # 4:5 frame, prisms, MP4 + poster            (Task 3)
  manifest.py        # collect per-render JSON into manifest.json (Task 4)
  requirements.txt   # CI deps                                    (Task 1)
  site/index.html    # picker page                                (Task 5)
  tests/
    test_geometry.py  test_fields.py  test_render.py  test_manifest.py
make_your_own.md     # book page linking to the picker           (Task 5)
myst.yml             # toc entry                                  (Task 5)
.github/workflows/make-your-own.yml                               (Task 6, schedule in Task 7)
```

---

### Task 1: States table and country geometry

**Files:**
- Create: `make_your_own/__init__.py` (empty), `make_your_own/states.py`, `make_your_own/geometry.py`, `make_your_own/requirements.txt`, `make_your_own/tests/test_geometry.py`

**Interfaces:**
- Produces:
  - `states.State` frozen dataclass `(iso: str, admin: str, name: str, group: Literal["MS","CS"])`; `states.STATES: dict[str, State]` keyed by lower-case ISO 3166-1 alpha-2 (`"lu"`, `"tr"`, `"rs"`, …), 35 entries. `admin` is the Natural Earth `ADMIN` string (e.g. `"Republic of Serbia"`, `"Turkey"`). `name` is the display name, taken from `calendar/data/dates/national_days_2027.json` `country` field (e.g. `"Serbia"`, `"Türkiye"`). `group` is from that file's `group`.
  - `geometry.country_shape(admin: str) -> shapely.geometry.base.BaseGeometry`: Natural Earth 10m record. Keep only parts whose bounds are within 3° of the largest part's bounds (the notebook rule, `day20_hexagons_italy.ipynb` cell 10). Apply the Morocco cut for `"Morocco"`. Return the `unary_union`.
  - `geometry.choose_res(shape) -> int` in `{4, 5, 6}`: the Global Constraints rule, counting res-5 cells via `h3.geo_to_cells` / `h3.polygon_to_cells` on the shape.
  - `geometry.hexagons(shape, res: int) -> list[str]`: sorted H3 cells whose centre lies in `shape.buffer(0.04)`.
  - `geometry.HexIndex(cells: list[str], lat1: np.ndarray, lon1: np.ndarray, res: int)`, with `lat1`/`lon1` as the 1-D grid axes (lon in −180..180). It has `.reduce(field: np.ndarray[lat, lon]) -> np.ndarray[n_hex]`. Each hexagon's value is the mean of grid points inside it; a hexagon with no grid point (common at res 6) takes the nearest grid point to its centre. `.cells` keeps the input order.

- [ ] **Step 1: Write `make_your_own/requirements.txt`** with `ecmwf-opendata>=0.3.35`, `cfgrib`, `xarray`, `netcdf4`, `cartopy>=0.25`, `matplotlib`, `shapely>=2`, `h3>=4`, `qrcode`, `pillow`, `numpy`, `pytest`. Run `.venv/bin/pip install qrcode pillow pytest netcdf4`. Expected: installs cleanly.

- [ ] **Step 2: Write the failing tests** in `make_your_own/tests/test_geometry.py`

```python
from make_your_own.states import STATES
from make_your_own.geometry import country_shape, choose_res, hexagons, HexIndex
import numpy as np

def test_states_table():
    assert len(STATES) == 35
    assert sum(s.group == "MS" for s in STATES.values()) == 23
    assert STATES["rs"].admin == "Republic of Serbia" and STATES["rs"].name == "Serbia"
    assert STATES["tr"].admin == "Turkey" and STATES["tr"].name == "Türkiye"

def test_every_state_has_a_shape():
    for s in STATES.values():
        assert not country_shape(s.admin).is_empty, s.admin

def test_shape_drops_far_territories():
    assert country_shape("France").bounds[0] > -6          # no French Guiana / overseas
    assert country_shape("Norway").bounds[3] < 72           # no Svalbard
    assert country_shape("Denmark").bounds[0] > -10         # no Greenland / Faroes
    assert country_shape("Portugal").bounds[0] > -10        # no Azores / Madeira
    assert country_shape("Morocco").bounds[1] >= 27.66      # Western Sahara cut

def test_choose_res():
    assert choose_res(country_shape("Luxembourg")) == 6
    assert choose_res(country_shape("Italy")) == 5

def test_reduce_small_country_no_nan():
    shape = country_shape("Luxembourg"); res = choose_res(shape); cells = hexagons(shape, res)
    lat1 = np.arange(51.0, 48.9, -0.1); lon1 = np.arange(5.0, 7.01, 0.1)
    field = np.add.outer(lat1, lon1)
    v = HexIndex(cells, lat1, lon1, res).reduce(field)
    assert len(v) == len(cells) >= 150 and np.isfinite(v).all()
```

- [ ] **Step 3: Run the tests to check they fail**

Run: `.venv/bin/python -m pytest make_your_own/tests/test_geometry.py -v`
Expected: FAIL with `ModuleNotFoundError: make_your_own.states`

- [ ] **Step 4: Implement `states.py` and `geometry.py`** to the Interfaces above. In `HexIndex`, map each grid point to a cell with `h3.latlng_to_cell`, using `np.bincount` sums and counts as in the notebook. For empty cells, use `h3.cell_to_latlng` plus the nearest index on each 1-D axis. In `test_choose_res`, if Italy lands outside 5 because the spec thresholds bite, report the counts. Don't change the thresholds.

- [ ] **Step 5: Run the tests to check they pass**

Run: `.venv/bin/python -m pytest make_your_own/tests/test_geometry.py -v`
Expected: 5 passed. Also print `choose_res` for all 35 and paste the list in the commit body. Expected: res 6 for a handful of small states, res 4 for at most the largest.

- [ ] **Step 6: Commit**

```bash
git checkout -b make-your-own
git add make_your_own/__init__.py make_your_own/states.py make_your_own/geometry.py make_your_own/requirements.txt make_your_own/tests/test_geometry.py
git diff --cached --stat && git commit -m "Make your own: 35-state table, country shapes and hexagon index"
```

---

### Task 2: Fields — fetch, crop, accumulate, time series

**Files:**
- Create: `make_your_own/fields.py`, `make_your_own/tests/test_fields.py`

**Interfaces:**
- Consumes: `HexIndex` (Task 1).
- Produces:
  - `fields.STEPS: list[int]` (the Global Constraints steps); `fields.BOX = (-26.0, 48.0, 27.0, 72.0)` (W, E, S, N; covers all 35 home territories).
  - `fields.latest_run(param: str) -> datetime`: `Client("ecmwf").latest(stream="oper", type="fc", step=240, param=param, resol="0p1")`, forced to 00 UTC. If the latest 00 run isn't complete, take the previous day's 00 UTC.
  - `fields.fetch(param: Literal["tp","sf"], run: datetime, out: Path) -> Path`: retrieve the global GRIB to a temp file, crop it to `BOX`, and write NetCDF `out/{param}_{run:%Y%m%d%H}.nc` as a variable `mm` (float32, mm, dims `step, latitude, longitude`), with lon in −180..180, ascending.
  - `fields.load(path: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]`: returns `(steps_h: int[step], lat1, lon1, mm: float32[step, lat, lon])`.
  - `fields.hex_accumulations(index: HexIndex, mm: np.ndarray) -> np.ndarray[step, hex]`: `index.reduce` per step, clipped at 0, then `np.maximum.accumulate` along steps.
  - `fields.series(acc, steps_h, fph: int = 2) -> tuple[t, rate, total]`: exactly the notebook cell 12 maths. Frame hours `t = arange(0, steps[-1]*fph+1)/fph`; rate = Δacc/Δt at block mid-points, interpolated to `t`; total = acc interpolated to `t`.

- [ ] **Step 1: Write the failing tests** in `make_your_own/tests/test_fields.py`

```python
import numpy as np
from make_your_own.fields import STEPS, hex_accumulations, series

class FakeIndex:
    def reduce(self, f): return f.ravel()[:3].copy()

def test_steps():
    assert STEPS[:3] == [0, 3, 6] and STEPS[-2:] == [234, 240] and len(STEPS) == 65

def test_accumulation_monotonic():
    mm = np.array([[[0, 1, 2]], [[1, 0.9, 2]], [[2, 3, -1]]], float)   # [step, 1, 3]
    acc = hex_accumulations(FakeIndex(), mm)
    assert (np.diff(acc, axis=0) >= 0).all() and acc.min() >= 0

def test_series_constant_rate():
    steps = np.array(STEPS); acc = np.outer(steps * 0.5, [1.0, 2.0])  # 0.5 and 1 mm/h
    t, rate, total = series(acc, steps, fph=2)
    assert len(t) == 481 and np.allclose(rate[:, 0], 0.5) and np.allclose(rate[:, 1], 1.0)
    assert np.isclose(total[-1, 1], 240.0)
```

- [ ] **Step 2: Run the tests to check they fail**

Run: `.venv/bin/python -m pytest make_your_own/tests/test_fields.py -v`
Expected: FAIL with `ImportError`

- [ ] **Step 3: Implement `fields.py`** to the Interfaces.

- [ ] **Step 4: Run the tests to check they pass**

Run: `.venv/bin/python -m pytest make_your_own/tests/test_fields.py -v`
Expected: 3 passed.

- [ ] **Step 5: Smoke-test the live fetch once**

Run: `.venv/bin/python -c "from make_your_own.fields import *; from pathlib import Path; r=latest_run('tp'); p=fetch('tp', r, Path('data/myo')); s,la,lo,mm=load(p); print(r, mm.shape, mm.max(), p.stat().st_size//2**20, 'MB')"`
Expected: a 00 UTC run; shape `(65, 451, 741)`; positive max; under ~100 MB.

- [ ] **Step 6: Commit** `make_your_own/fields.py make_your_own/tests/test_fields.py`, with the message "Make your own: fetch, crop and per-hexagon accumulation". `data/` is already gitignored, so check `git status` shows no `.nc` file.

---

### Task 3: Renderer — 4:5 frame, MP4 and poster

**Files:**
- Create: `make_your_own/render.py`, `make_your_own/tests/test_render.py`

**Interfaces:**
- Consumes: `State`, `country_shape`, `choose_res`, `hexagons`, `HexIndex` (Task 1); `hex_accumulations`, `series` (Task 2).
- Produces:
  - `render.PAGE_URL = "https://piddy376.github.io/30dmc2026-videos/"`
  - `render.RenderResult` dataclass `(iso: str, var: str, mp4: Path, poster: Path, has_precip: bool, res: int, n_hex: int)`, with `.to_json(path: Path)` writing those fields (paths as file names only).
  - `render.render(state: State, var: Literal["rain","snow"], run: datetime, steps_h, lat1, lon1, mm, out_dir: Path, fph: int = 2, fps: int = 24) -> RenderResult`. Writes `out_dir/{iso}_{var}.mp4`, `out_dir/{iso}_{var}.png` (the poster: the frame with the largest summed rate, as in the notebook) and `out_dir/{iso}_{var}.json`.

- [ ] **Step 1: Write the failing tests** in `make_your_own/tests/test_render.py`. Use synthetic `mm` on a 0.1° grid over each country's bounds and `fph=1`, to keep the runs short. Get dimensions with `ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0`.

```python
def test_render_frame_size_tall_and_wide(tmp_path):
    for iso in ("no", "tr"):
        r = render(STATES[iso], "rain", RUN, *synthetic(iso, rate=1.0), tmp_path, fph=1)
        assert probe(r.mp4) == (1080, 1350) and r.has_precip
        assert Image.open(r.poster).size == (1080, 1350)

def test_render_dry_overlay(tmp_path):
    r = render(STATES["il"], "snow", RUN, *synthetic("il", rate=0.0), tmp_path, fph=1)
    assert not r.has_precip and probe(r.mp4) == (1080, 1350)
    assert json.loads((tmp_path / "il_snow.json").read_text())["has_precip"] is False

def test_render_small_country_uses_res6(tmp_path):
    r = render(STATES["lu"], "rain", RUN, *synthetic("lu", rate=0.5), tmp_path, fph=1)
    assert r.res == 6 and r.n_hex >= 150
```

- [ ] **Step 2: Run the tests to check they fail**

Run: `.venv/bin/python -m pytest make_your_own/tests/test_render.py -v`
Expected: FAIL with `ImportError`

- [ ] **Step 3: Implement `render.py`** by lifting `day20_hexagons_italy.ipynb` cells 12–19 (MODE "both" only, THEME light) into functions. These are the changes from the notebook:
  - **Page:** `figsize=(10.8, 13.5), dpi=100`, which must give exactly 1080×1350. The map axes fill the band between the title (top 1.6 in) and the footer (bottom 1.3 in). The ground projection is fitted inside that band with equal aspect and centred (letterboxed), instead of the notebook's height-follows-map.
  - **Column height:** tallest column = `0.30 * span_km`, as in the notebook, capped so the peak column stays inside the band.
  - **Titles:** rain `"Rain over {name}, flashing and piling up"`; snow `"Snow over {name}, flashing and piling up"`. Subtitle: `"ECMWF's 9 km forecast in hexagons about {across} km across · columns grow with the total and flash while it {rains|snows}"`, with `across = {4: 45, 5: 17, 6: 6}[res]`.
  - **Labels:** colourbar title for rain is `"Rain falling now (mm per hour)"`; for snow it's `"Snow falling now (mm of water per hour)"`. City labels show `"{city}\n{total:.0f} mm"`.
  - **Cities:** chosen automatically from Natural Earth `populated_places`, matching the country's `ADM0_A3`. Take the capital (`FEATURECLA` contains "Admin-0 capital") plus the 2 largest by `POP_MAX` that lie at least `0.2 * span_km` from those already chosen and inside the shape.
  - **No precipitation:** when `total[-1].max() < 0.5` (mm), there are no columns. Draw centred text over the map, `"No {rain|snow} forecast for {name} in this run"`, at fontsize 26, bold, colour INK.
  - **Fixed elements:** QR to `PAGE_URL`, labelled `"Make your own"`. Logo, footer and clock as in Global Constraints and the notebook.
  - **Encoding:** ffmpeg `libx264 -crf 23 -preset slow -pix_fmt yuv420p -movflags +faststart`, with a 1 s hold at each end. No GIF.

- [ ] **Step 4: Run the tests to check they pass**

Run: `.venv/bin/python -m pytest make_your_own/tests/test_render.py -v`
Expected: 3 passed.

- [ ] **Step 5: Render real data for Luxembourg, Italy, Norway and Türkiye** (rain and snow) from Task 2's NetCDFs at full `fph=2`. Open the posters and check:
  - every country is whole;
  - no labels are clipped;
  - each video is ≤ 8 MB (check with `ls -l`);
  - each render takes under 6 minutes (check with `time`).

  Show Emma the four rain posters before committing.

- [ ] **Step 6: Commit** `make_your_own/render.py make_your_own/tests/test_render.py`, with the message "Make your own: 4:5 renderer for any state, rain or snow".

---

### Task 4: CLI and manifest

**Files:**
- Create: `make_your_own/__main__.py`, `make_your_own/manifest.py`, `make_your_own/tests/test_manifest.py`

**Interfaces:**
- Consumes: `fetch`, `load`, `latest_run` (Task 2); `render`, `RenderResult` (Task 3); `STATES` (Task 1).
- Produces (used by Task 6):
  - `python -m make_your_own fetch --param tp|sf --run latest|YYYYMMDDHH --out DIR`, which prints the `.nc` path. `fetch` resolves `latest` with `latest_run('tp')`. The workflow passes the same resolved run to both params, so rain and snow always come from the same run.
  - `python -m make_your_own render --iso ISO --rain NC --snow NC --out DIR`, which renders both variables for one state.
  - `python -m make_your_own manifest --dir DIR --run YYYYMMDDHH [--countries lu,it,...]` writes `DIR/manifest.json`. It exits non-zero if any expected `{iso}_{var}.json`, `.mp4` or `.png` is missing.
  - `manifest.build(dir: Path, run: datetime, isos: list[str]) -> dict` returns
    `{"run": "2026-11-29T00:00Z", "generated": "<ISO8601 UTC>", "states": [{"iso","name","group","rain": {"mp4","poster","has_precip"},"snow": {...}}]}`.
    States are sorted by `name`. It raises `FileNotFoundError` on any missing file.

- [ ] **Step 1: Write the failing tests** in `make_your_own/tests/test_manifest.py`

```python
def test_manifest_complete(tmp_path):
    fake_results(tmp_path, ["lu", "it"])          # writes json+mp4+png stubs for rain and snow
    m = build(tmp_path, RUN, ["lu", "it"])
    assert m["run"] == "2026-11-29T00:00Z" and [s["iso"] for s in m["states"]] == ["it", "lu"]
    assert m["states"][0]["snow"]["mp4"] == "it_snow.mp4"

def test_manifest_refuses_missing(tmp_path):
    fake_results(tmp_path, ["lu"]); (tmp_path / "lu_snow.mp4").unlink()
    with pytest.raises(FileNotFoundError):
        build(tmp_path, RUN, ["lu"])
```

- [ ] **Step 2: Run the tests to check they fail**

Run: `.venv/bin/python -m pytest make_your_own/tests/test_manifest.py -v`
Expected: FAIL with `ImportError`

- [ ] **Step 3: Implement `manifest.py` and `__main__.py`** (argparse subcommands) to the Interfaces.

- [ ] **Step 4: Run the full test suite**

Run: `.venv/bin/python -m pytest make_your_own/tests -v`
Expected: all passed. Then run end to end with Task 3's real renders:
`.venv/bin/python -m make_your_own manifest --dir out/myo --run <run> --countries lu,it,no,tr`
Expected: a `manifest.json` with 4 states.

- [ ] **Step 5: Commit** the two modules and the test file, with the message "Make your own: CLI and manifest".

---

### Task 5: Picker page and book page

**Files:**
- Create: `make_your_own/site/index.html`, `make_your_own.md`
- Modify: `myst.yml` (add `- file: make_your_own.md` after `day20_hexagons_alps.ipynb`)

**Interfaces:**
- Consumes: `manifest.json` schema (Task 4), served from the same origin as `index.html`.

- [ ] **Step 1: Write `make_your_own/site/index.html`.** It's a single file with inline CSS and JS, no frameworks, light theme matching the video palette, and mobile-first. It contains:
  - title "Make your own rain and snow hexagons";
  - one line on what it is;
  - a country `<select>` grouped into "Member States" and "Co-operating States" by `group`;
  - a Rain/Snow toggle;
  - the poster `<img>`;
  - "Run: 29 Nov 2026 00 UTC", taken from `manifest.run`;
  - when `has_precip` is false: "No {rain|snow} forecast for {name} in this run";
  - a **Save video** button;
  - footer: attribution line, "Just for fun, not an official ECMWF product", and links to the Day 20 notebooks.

  The button fetches the MP4 into a `File`. If `navigator.canShare?.({files:[file]})` is true, it calls `navigator.share({files:[file], title})`. Otherwise it triggers an `<a download>`. The country choice is also read from and written to `?c=it&v=snow`, so links can be shared. If the manifest fails to load, the page shows "Today's videos are not ready yet, try again later".

- [ ] **Step 2: Check it in a browser** against Task 4's local `out/myo`. Copy `index.html` into it and run `.venv/bin/python -m http.server -d out/myo 8765`. Using gstack `/browse` (not the Chrome tools), open `http://localhost:8765/?c=lu&v=snow` at a 390×844 viewport and check:
  - the poster and run date show;
  - the dry message appears when expected;
  - Save video downloads `lu_snow.mp4`.

  Take a screenshot for Emma.

- [ ] **Step 3: Write `make_your_own.md`.** It has MyST front-matter with Emma as author, the title "Make your own: rain and snow hexagons for your country", 3–4 sentences on what the videos are, a big link to `https://piddy376.github.io/30dmc2026-videos/`, the Italy poster `day20_hexagons_italy_both.png`, and the caveat line used in the notebooks. Add it to `myst.yml`.

- [ ] **Step 4: Build the book locally**

Run: `.venv/bin/jupyter-book build --html` (or `npx mystmd build --html`, whichever the repo's venv provides)
Expected: the build succeeds and `_build/html` contains a `make-your-own` page.

- [ ] **Step 5: Commit** `make_your_own/site/index.html make_your_own.md myst.yml`, with the message "Make your own: picker page and book entry".

---

### Task 6: Workflow, videos repo and dry run

**Files:**
- Create: `.github/workflows/make-your-own.yml`

**Interfaces:**
- Consumes: CLI from Task 4; `make_your_own/site/index.html` from Task 5.

- [ ] **Step 1: Create the videos repo and its deploy key.** Emma approved this repo on 2026-11-29.

```bash
gh repo create piddy376/30dmc2026-videos --public --description "Daily rain and snow hexagon videos for ECMWF Member and Co-operating States (#30DayMapChallenge 2026)"
ssh-keygen -t ed25519 -N "" -C "make-your-own deploy" -f "$SCRATCH/videos_key"
gh repo deploy-key add "$SCRATCH/videos_key.pub" -R piddy376/30dmc2026-videos --allow-write -t make-your-own
gh secret set VIDEOS_DEPLOY_KEY -R piddy376/30dmc2026 < "$SCRATCH/videos_key"
rm "$SCRATCH/videos_key" "$SCRATCH/videos_key.pub"
```

Here `$SCRATCH` is the session scratchpad. Never print the private key. Expected: `gh secret list -R piddy376/30dmc2026` shows `VIDEOS_DEPLOY_KEY`.

- [ ] **Step 2: Write `.github/workflows/make-your-own.yml`.** Triggers: `workflow_dispatch` with input `countries` (comma list of ISO codes, default `all`). Don't add a schedule yet; that's Task 7. `permissions: contents: read`. `concurrency: make-your-own`. The workflow has four jobs:
  1. **`plan`** (ubuntu-latest, Python 3.12):
     - resolve the run with `python -c "from make_your_own.fields import latest_run; print(f'{latest_run(\"tp\"):%Y%m%d%H}')"`;
     - expand `countries` into a JSON list, either all 35 `STATES` keys or the input list;
     - output `run` and `isos`.
  2. **`fetch`** (needs plan, matrix `param: [tp, sf]`):
     - install `make_your_own/requirements.txt` with pip cache;
     - run `python -m make_your_own fetch --param ${{ matrix.param }} --run ${{ needs.plan.outputs.run }} --out nc`;
     - upload artifact `nc-${{ matrix.param }}`.
  3. **`render`** (needs [plan, fetch], `matrix.iso: ${{ fromJSON(needs.plan.outputs.isos) }}`, `max-parallel: 20`, `fail-fast: true`, `timeout-minutes: 30`):
     - `sudo apt-get install -y ffmpeg`;
     - pip install;
     - cache `~/.local/share/cartopy` (Natural Earth);
     - download both nc artifacts;
     - run `python -m make_your_own render --iso ${{ matrix.iso }} --rain nc/tp_*.nc --snow nc/sf_*.nc --out out`;
     - upload artifact `out-${{ matrix.iso }}`.
  4. **`publish`** (needs [plan, render]; runs only if every render succeeded, which is the default `needs` behaviour):
     - download all `out-*` artifacts with `merge-multiple: true` into `site/`;
     - run `python -m make_your_own manifest --dir site --run ... --countries ...`;
     - copy `make_your_own/site/index.html` into `site/`, and add `.nojekyll`;
     - `git init` in `site/`, make one commit "Videos for run <run>", and run `git push --force git@github.com:piddy376/30dmc2026-videos.git HEAD:gh-pages`, with `webfactory/ssh-agent` loading `secrets.VIDEOS_DEPLOY_KEY`. The commit author is `github-actions[bot]`.

- [ ] **Step 3: Push the branch and dry-run three countries**

```bash
git add .github/workflows/make-your-own.yml && git diff --cached && git commit -m "Make your own: daily render and publish workflow (manual trigger only)"
git push -u origin make-your-own
gh workflow run make-your-own.yml --ref make-your-own -f countries=lu,it,tr
gh run watch --exit-status $(gh run list -w make-your-own.yml -L1 --json databaseId -q '.[0].databaseId')
```

Expected: all jobs green. Each render job should take under 15 minutes.

- [ ] **Step 4: Turn on Pages for the videos repo and check it**

```bash
gh api -X POST repos/piddy376/30dmc2026-videos/pages -f 'source[branch]=gh-pages' -f 'source[path]=/'
curl -sI https://piddy376.github.io/30dmc2026-videos/lu_rain.mp4 | grep -iE "^HTTP|access-control|content-type"
```

Expected: `HTTP/2 200`, `access-control-allow-origin: *`, `content-type: video/mp4`. Open the page on a phone-sized viewport with `/browse` and check Save video works.

---

### Task 7: Full run, launch gate, schedule

**Files:**
- Modify: `.github/workflows/make-your-own.yml` (add the schedule)

- [ ] **Step 1: Run the full set:** `gh workflow run make-your-own.yml --ref make-your-own -f countries=all`. Expected: 70 videos, `manifest.json` with 35 states, and the publish job green in under 45 minutes in total. Check:

```bash
curl -s https://piddy376.github.io/30dmc2026-videos/manifest.json | python3 -c "import json,sys;m=json.load(sys.stdin);print(m['run'],len(m['states']))"
```

- [ ] **Step 2: Contact sheet for Emma.** Download the 35 rain posters and tile them into a single PNG in the scratchpad. Show Emma, flagging the four comms countries (Serbia, Israel, Georgia, Morocco).

- [ ] **Step 3: Launch gate.** Stop here until Emma confirms that comms have signed off on those four outlines. Don't add the schedule before then.

- [ ] **Step 4: Add the schedule** `- cron: "30 8 * * *"` (08:30 UTC, after the 00 UTC run is complete). Add a comment noting that GitHub disables schedules after 60 days without repo activity, and how to re-enable (Actions tab → Enable workflow). Commit with the message "Make your own: run daily at 08:30 UTC".

- [ ] **Step 5: Merge.** Ask Emma before merging `make-your-own` into `main`. The merge also deploys the book page. Then confirm the book deploy run succeeds and `https://piddy376.github.io/30dmc2026/make-your-own` loads.
