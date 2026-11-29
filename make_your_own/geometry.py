"""Country shapes (Natural Earth 10m), H3 resolution choice and grid-to-hexagon reduction."""
import h3
import numpy as np
import shapely
from cartopy.io import shapereader as shpreader
from shapely.geometry import Point
from shapely.ops import unary_union
from shapely.prepared import prep

_RECORDS = None


def _records():
    global _RECORDS
    if _RECORDS is None:
        reader = shpreader.Reader(shpreader.natural_earth("10m", "cultural", "admin_0_countries"))
        _RECORDS = {r.attributes["ADMIN"]: r.geometry for r in reader.records()}
    return _RECORDS


def country_shape(admin: str):
    """Natural Earth shape with far-flung islands dropped (parts within 3 deg of the largest part)."""
    geom = _records()[admin]
    parts = list(geom.geoms) if hasattr(geom, "geoms") else [geom]
    kept = [max(parts, key=lambda g: g.area)]
    rest = [g for g in parts if g is not kept[0]]
    grew = True
    while grew:  # iterative: keep parts within 3 deg of the union of parts kept so far
        grew = False
        mw, ms, me, mn = unary_union(kept).bounds
        for g in list(rest):
            if (g.bounds[0] <= me + 3 and g.bounds[2] >= mw - 3
                    and g.bounds[1] <= mn + 3 and g.bounds[3] >= ms - 3):
                kept.append(g); rest.remove(g); grew = True
    parts = kept
    shape = unary_union(parts)
    if admin == "Morocco":  # Natural Earth's Morocco includes Western Sahara: cut at 27.67 N
        shape = shape.difference(shapely.box(-20, 15, -8.6, 27.67))
    return shape


def _cells_in(shape, res: int) -> list[str]:
    cells = set()
    for p in (shape.geoms if hasattr(shape, "geoms") else [shape]):
        cells.update(h3.geo_to_cells(p, res))
    return sorted(cells)


def choose_res(shape) -> int:
    """res 6 if < 150 res-5 cells, res 4 if > 2500, else res 5 (never finer than 6)."""
    n = len(_cells_in(shape, 5))
    return 6 if n < 150 else 4 if n > 2500 else 5


def hexagons(shape, res: int) -> list[str]:
    """Sorted H3 cells whose centre lies in shape.buffer(0.04)."""
    buf = shape.buffer(0.04)
    g = prep(buf)
    cand = set()
    for p in (buf.geoms if hasattr(buf, "geoms") else [buf]):  # superset of cells, then filter by centre
        cand.update(h3.geo_to_cells(p.buffer(0.3), res))
    return sorted(c for c in cand if g.contains(Point(h3.cell_to_latlng(c)[::-1])))


class HexIndex:
    """Reduce a [lat, lon] field to one value per hexagon (mean of grid points; nearest point if none)."""

    def __init__(self, cells, lat1, lon1, res):
        self.cells = list(cells)
        self.lat1, self.lon1 = np.asarray(lat1), np.asarray(lon1)
        idx = {c: i for i, c in enumerate(self.cells)}
        lon, lat = np.meshgrid(self.lon1, self.lat1)
        pt_cell = [h3.latlng_to_cell(float(a), float(o), res) for a, o in zip(lat.ravel(), lon.ravel())]
        which = np.array([idx.get(c, -1) for c in pt_cell])
        self._keep = which >= 0
        self._which = which[self._keep]
        self._count = np.bincount(self._which, minlength=len(self.cells))
        self._nearest = {}
        for i in np.flatnonzero(self._count == 0):
            la, lo = h3.cell_to_latlng(self.cells[i])
            self._nearest[i] = (int(np.abs(self.lat1 - la).argmin()), int(np.abs(self.lon1 - lo).argmin()))

    def reduce(self, field):
        field = np.asarray(field, dtype=float)
        flat = field.ravel()
        n = len(self.cells)
        out = np.bincount(self._which, flat[self._keep], n) / np.maximum(self._count, 1)
        for i, (r, c) in self._nearest.items():
            out[i] = field[r, c]
        return out
