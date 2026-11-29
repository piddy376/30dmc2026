"""Render one state's rain or snow forecast as 3D hexagon columns: a 1080x1350 MP4, a poster PNG and a JSON sidecar.

Lifted from day20_hexagons_italy.ipynb (MODE "both", light theme): height = total so far, colour = rate now.
"""
import json
import shutil
import subprocess
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal

import cartopy.crs as ccrs
import h3
import matplotlib
import matplotlib.cm as mcm
import matplotlib.image as mpimg
import matplotlib.patheffects as pe
import matplotlib.ticker
import numpy as np
import qrcode
from cartopy.io import shapereader as shpreader
from matplotlib.collections import PolyCollection
from matplotlib.colors import LinearSegmentedColormap, PowerNorm
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from shapely.geometry import Point
from shapely.prepared import prep

from .fields import hex_accumulations, series
from .geometry import HexIndex, choose_res, country_shape, hexagons
from .states import State

PAGE_URL = "https://piddy376.github.io/30dmc2026-videos/"
PAGE_TEXT = "piddy376.github.io/30dmc2026-videos"   # printed beside the QR code
FOOTER = ("© ECMWF · Source: www.ecmwf.int · IFS 9 km open data · CC BY 4.0 · "
          "Just for fun, not an official ECMWF product")
BG, INK, MUT, LAND, COAST, EDGE = "#ffffff", "#222222", "#6b6b6b", "#f3f5f7", "#111111", "#ffffff"
SNOW = ["#cfd8ec", "#9fb3dd", "#7a86c9", "#6a56b0", "#55308f", "#3a145f"]
FONTS = {"font.family": "sans-serif", "font.sans-serif": ["Avenir Next", "Helvetica Neue", "Arial", "DejaVu Sans"]}
HALO = [pe.withStroke(linewidth=2.6, foreground=BG)]
LOGO_PATH = Path(__file__).resolve().parent.parent / "assets" / "ECMWF_Core_Logo_RGB.png"

W, H, DPI = 10.8, 13.5, 100          # inches -> exactly 1080 x 1350 px
TOP, BOT = 1.6, 1.3                  # title band and footer band (inches)
CLOCK = 0.75                         # strip above the footer band for the clock (inches)
LABEL_ROOM, SIDE = 0.45, 0.7         # room above the highest city line for its label; side margin (inches)
MARGIN = 0.035 * W                   # left/right text margin (inches)
EL, DRY = 35.0, 0.5                  # camera elevation (deg); below this many mm a hexagon has no column
SHRINK = 1.3                         # columns may shrink the ground's fitted scale by at most this factor
ACROSS = {4: 45, 5: 17, 6: 6}        # rough hexagon width (km) per H3 resolution
WORDS = {"rain": ("Rain", "rains", "Rain falling now (mm per hour)"),
         "snow": ("Snow", "snows", "Snow falling now (mm of water per hour)")}


@dataclass
class RenderResult:
    iso: str
    var: str
    mp4: Path
    poster: Path
    has_precip: bool
    res: int
    n_hex: int

    def to_json(self, path: Path):
        d = asdict(self); d["mp4"], d["poster"] = self.mp4.name, self.poster.name
        Path(path).write_text(json.dumps(d, indent=1))


_A3 = None


def _adm0_a3(admin):
    global _A3
    if _A3 is None:
        reader = shpreader.Reader(shpreader.natural_earth("10m", "cultural", "admin_0_countries"))
        _A3 = {r.attributes["ADMIN"]: r.attributes["ADM0_A3"] for r in reader.records()}
    return _A3[admin]


def pick_cities(admin, shape, span_km, ground):
    """Capital + the 2 largest places at least 0.2*span_km from those already chosen, all inside the shape."""
    a3, inside = _adm0_a3(admin), prep(shape.buffer(0.05))
    places = [p.attributes for p in shpreader.Reader(shpreader.natural_earth("10m", "cultural", "populated_places")).records()
              if p.attributes["ADM0_A3"] == a3 and inside.contains(Point(p.attributes["LONGITUDE"], p.attributes["LATITUDE"]))]
    places.sort(key=lambda a: -a["POP_MAX"])
    caps = sorted((a for a in places if "Admin-0 capital" in a["FEATURECLA"]),  # the capital proper before an "alt"
                  key=lambda a: a["FEATURECLA"] != "Admin-0 capital")
    places = caps[:1] + [a for a in places if a not in caps[:1]]
    chosen = []
    for a in places:
        gx, gy = ground([a["LONGITUDE"]], [a["LATITUDE"]])
        if all(np.hypot(gx[0] - cx, gy[0] - cy) >= 0.2 * span_km for _, cx, cy, _, _ in chosen):
            chosen.append((a["NAME"], gx[0], gy[0], a["LATITUDE"], a["LONGITUDE"]))
        if len(chosen) == 3:
            break
    return [(name, la, lo) for name, _, _, la, lo in chosen]


def _fit_text(fig, txt, max_w_in, min_size=10):
    """Shrink a text's font until it fits max_w_in inches (layout never depends on one font's metrics)."""
    r = fig.canvas.get_renderer()
    while txt.get_window_extent(r).width > max_w_in * DPI and txt.get_fontsize() > min_size:
        txt.set_fontsize(txt.get_fontsize() - 0.5)


def render(state: State, var: Literal["rain", "snow"], run: datetime, steps_h, lat1, lon1, mm,
           out_dir: Path, fph: int = 2, fps: int = 24) -> RenderResult:
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{state.iso}_{var}"
    shape = country_shape(state.admin); res = choose_res(shape); cells = hexagons(shape, res)
    parts = list(shape.geoms) if hasattr(shape, "geoms") else [shape]

    # crop the grid to the shape before indexing (the full box is ~300k points)
    w, s, e, n = shape.bounds; lat1, lon1 = np.asarray(lat1), np.asarray(lon1)
    mla = (lat1 >= s - 0.3) & (lat1 <= n + 0.3); mlo = (lon1 >= w - 0.3) & (lon1 <= e + 0.3)
    index = HexIndex(cells, lat1[mla], lon1[mlo], res)
    acc = hex_accumulations(index, np.asarray(mm)[:, mla][:, :, mlo])
    t, rate, total = series(acc, steps_h, fph)
    has_precip = bool(total[-1].max() >= DRY)

    VMAX = max(20.0, float(np.percentile(total[-1], 99.5))); norm = PowerNorm(0.6, vmin=0, vmax=VMAX, clip=True)
    cnorm = PowerNorm(0.5, vmin=0, vmax=max(2.0, float(np.percentile(rate.max(axis=0), 99))), clip=True)
    cmap = matplotlib.colormaps["YlGnBu"] if var == "rain" else LinearSegmentedColormap.from_list("snow", SNOW)
    noun, verb, label = WORDS[var]

    cen = shape.centroid
    laea = ccrs.LambertAzimuthalEqualArea(central_longitude=cen.x, central_latitude=cen.y)
    sin_el, cos_el = np.sin(np.radians(EL)), np.cos(np.radians(EL))

    def ground(lons, lats):
        p = laea.transform_points(ccrs.PlateCarree(), np.asarray(lons, float), np.asarray(lats, float))
        return p[:, 0] / 1000.0, p[:, 1] / 1000.0                   # km, camera looks north

    def screen(gx, gy, z=0.0):
        return np.column_stack([gx, gy * sin_el + z * cos_el])

    HEX = [ground([p[1] for p in b], [p[0] for p in b]) for b in map(h3.cell_to_boundary, cells)]
    order = np.argsort([-gy.mean() for _, gy in HEX])               # far columns first (painter's order)
    allx = np.concatenate([g[0] for g in HEX]); ally = np.concatenate([g[1] for g in HEX])
    span_km = max(np.ptp(allx), np.ptp(ally))
    idx = {c: i for i, c in enumerate(cells)}
    CITY = []
    for name, la, lo in pick_cities(state.admin, shape, span_km, ground):
        near = [idx[k] for k in h3.grid_disk(h3.latlng_to_cell(la, lo, res), 1) if k in idx]
        if near: CITY.append((name, *ground([lo], [la]), near))

    # ---- layout: fit the scene (ground + tallest columns + city lines) into the map band, letterboxed
    outline = [screen(*ground(*g.exterior.coords.xy)) for g in parts]
    pts = np.vstack(outline + [screen(gx, gy) for gx, gy in HEX])
    x0, x1 = pts[:, 0].min(), pts[:, 0].max(); y0, by1 = pts[:, 1].min(), pts[:, 1].max()
    band_lo, band_hi = BOT + CLOCK, H - TOP - LABEL_ROOM
    bw, bh = W - 2 * SIDE, band_hi - band_lo
    s_ground = min(bw / (x1 - x0), bh / (by1 - y0))
    peak_v = np.minimum(total.max(axis=0), VMAX * 1.15) if has_precip else np.zeros(len(cells))
    lift = 0.05 * span_km

    def top_of_scene(km):
        tops = [by1] + [gy.max() * sin_el + p * km * cos_el for (_, gy), p in zip(HEX, peak_v)]
        tops += [gy[0] * sin_el + peak_v[near].max() * km * cos_el + lift for _, _, gy, near in CITY]
        return max(tops)

    KM = 0.30 * span_km / VMAX                                      # tallest column = 30% of the country's span
    while (y1 := top_of_scene(KM)) - y0 > SHRINK * bh / s_ground and KM > 1e-6:
        KM *= 0.9                                                   # cap: the peak column stays in the band
    sc = min(bw / (x1 - x0), bh / (y1 - y0))                        # inches per km
    xc, yc, yc_in = (x0 + x1) / 2, (y0 + y1) / 2, (band_lo + band_hi) / 2

    # ---- the static stage
    with matplotlib.rc_context(FONTS):
        fig = Figure(figsize=(W, H), dpi=DPI, facecolor=BG); FigureCanvasAgg(fig)
        ax = fig.add_axes([0, 0, 1, 1]); ax.set_facecolor(BG); ax.axis("off")
        ax.set_xlim(xc - W / 2 / sc, xc + W / 2 / sc); ax.set_ylim(yc - yc_in / sc, yc + (H - yc_in) / sc)
        for xy in outline:
            ax.fill(*xy.T, facecolor=LAND, edgecolor=COAST, linewidth=1.3, zorder=1)
        fy = lambda inch_from_top: 1 - inch_from_top / H
        logo_w, logo_h = 1.75, 0.50
        lx = fig.add_axes([1 - (MARGIN + logo_w) / W, fy(0.25 + logo_h), logo_w / W, logo_h / H])
        lx.imshow(mpimg.imread(LOGO_PATH)); lx.axis("off")
        title = fig.text(MARGIN / W, fy(0.28), f"{noun} over {state.name}, flashing and piling up",
                         fontsize=28, fontweight="bold", color=INK, va="top")
        _fit_text(fig, title, W - 2 * MARGIN - logo_w - 0.25, 18)
        subt = fig.text(MARGIN / W, fy(1.00), f"ECMWF's 9 km forecast in hexagons about {ACROSS[res]} km across · "
                        f"columns grow with the total and flash while it {verb}", fontsize=13, color=MUT, va="top")
        _fit_text(fig, subt, W - 2 * MARGIN)
        clock = fig.text(MARGIN / W, (BOT + 0.30) / H, "", fontsize=22, fontweight="bold", color=INK, va="bottom")
        sub = fig.text(MARGIN / W, (BOT + 0.25) / H, "", fontsize=11, color=MUT, va="top")
        if not has_precip:
            dry = ax.text(xc, (y0 + by1) / 2, f"No {var} forecast for {state.name} in this run", ha="center",
                          va="center", fontsize=26, fontweight="bold", color=INK, zorder=7,
                          path_effects=[pe.withStroke(linewidth=8, foreground=BG)])
            _fit_text(fig, dry, W - 2 * MARGIN, 16)
        qr = qrcode.QRCode(border=1, box_size=10, error_correction=qrcode.constants.ERROR_CORRECT_M)
        qr.add_data(PAGE_URL); qr.make(fit=True)
        q = 0.80
        qx = fig.add_axes([1 - (MARGIN + q) / W, 0.12 / H, q / W, q / H]); qx.axis("off")
        qx.imshow(np.array(qr.make_image(fill_color="#0b1d33", back_color="white").convert("RGB")), interpolation="nearest")
        tx = 1 - (MARGIN + q + 0.12) / W
        fig.text(tx, (0.12 + q * 0.68) / H, "Make your own:", fontsize=12, fontweight="bold", color=INK, ha="right", va="center")
        fig.text(tx, (0.12 + q * 0.30) / H, PAGE_TEXT, fontsize=12, color=INK, ha="right", va="center", gid="page-url")
        cax = fig.add_axes([MARGIN / W, 0.62 / H, 0.30, 0.13 / H])
        cb = fig.colorbar(mcm.ScalarMappable(norm=cnorm, cmap=cmap), cax=cax, orientation="horizontal", extend="max")
        cb.set_ticks([x for x in matplotlib.ticker.MaxNLocator(5).tick_values(0, cnorm.vmax) if x <= cnorm.vmax * 0.92])
        cb.ax.set_title(label, color=INK, fontsize=10, loc="left", pad=5); cb.outline.set_visible(False)
        cb.ax.tick_params(colors=MUT, labelsize=9)
        foot = fig.text(MARGIN / W, 0.10 / H, FOOTER, fontsize=8.5, color=MUT, va="bottom")
        _fit_text(fig, foot, W - 2 * MARGIN - q - 1.6, 6)

        def colour(c, h):
            return np.array(cmap(max(cnorm(c), 0.10 + 0.25 * norm(h)))[:3])

        def prisms(v, cv):
            polys, cols = [], []
            for i in order:
                if v[i] < DRY: continue                             # dry: leave the ground showing
                gx, gy = HEX[i]; z = min(v[i], VMAX * 1.15) * KM; rgb = colour(cv[i], v[i])
                cx, cy = gx.mean(), gy.mean(); m = len(gx)
                if z > 0.05:
                    for a in range(m):
                        b = (a + 1) % m
                        nx, ny = (gx[a] + gx[b]) / 2 - cx, (gy[a] + gy[b]) / 2 - cy
                        if ny >= 0: continue                        # faces away from the camera
                        polys.append(np.vstack([screen(gx[[a, b]], gy[[a, b]]), screen(gx[[b, a]], gy[[b, a]], z)]))
                        cols.append(tuple(rgb * (0.62 + 0.22 * (nx / np.hypot(nx, ny) + 1) / 2)))
                polys.append(screen(gx, gy, z)); cols.append(tuple(rgb))
            return polys, cols

        dyn = []

        def draw(k):
            for a in dyn: a.remove()
            dyn.clear(); v = total[k] if has_precip else np.zeros(len(cells))
            polys, cols = prisms(v, rate[k])
            if polys:
                dyn.append(ax.add_collection(PolyCollection(polys, facecolors=cols, edgecolors=EDGE,
                                                            linewidths=0.15, zorder=2)))
            for name, gx, gy, near in (CITY if has_precip else []):    # dry: the overlay says it all
                top = screen(gx, gy, min(v[near].max(), VMAX * 1.15) * KM)[0]
                dyn.append(ax.plot([top[0]] * 2, [top[1], top[1] + lift], color=INK, lw=0.8, zorder=5)[0])
                dyn.append(ax.text(top[0], top[1] + lift, f"{name}\n{total[k, near].mean():.0f} mm", ha="center",
                                   va="bottom", fontsize=11, fontweight="bold", color=INK, zorder=6, linespacing=1.1,
                                   path_effects=HALO))
            vt = run + timedelta(hours=float(t[k]))
            clock.set_text(f"{vt:%a %-d %b · %H:%M} UTC")
            sub.set_text(f"Run {run:%-d %b %Y %H} UTC · +{t[k]:g} h · labels: total so far")

        mp4, poster = out_dir / f"{stem}.mp4", out_dir / f"{stem}.png"
        draw(int(np.argmax((rate * (total >= DRY)).sum(axis=1))))   # poster: the busiest frame with columns up
        fig.savefig(poster, facecolor=BG)

        wpx, hpx = fig.canvas.get_width_height()
        assert (wpx, hpx) == (1080, 1350), (wpx, hpx)
        ff = shutil.which("ffmpeg"); assert ff, "ffmpeg not found"
        proc = subprocess.Popen([ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{wpx}x{hpx}",
                                 "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "23", "-preset", "slow",
                                 "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(mp4)], stdin=subprocess.PIPE)
        seq = [0] * fps + list(range(len(t))) + [len(t) - 1] * fps   # 1 s hold at each end
        for j, k in enumerate(seq):
            if j == 0 or k != seq[j - 1]:
                draw(k); fig.canvas.draw()
            proc.stdin.write(bytes(fig.canvas.buffer_rgba()))
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError(f"ffmpeg failed for {mp4}")

    result = RenderResult(state.iso, var, mp4, poster, has_precip, res, len(cells))
    result.to_json(out_dir / f"{stem}.json")
    return result
