from make_your_own.states import STATES
from make_your_own.geometry import country_shape, choose_res, hexagons, HexIndex
import h3
import numpy as np
from shapely.geometry import Point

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
    assert country_shape("Spain").bounds[1] > 34            # no Canaries

def test_shape_keeps_near_islands():
    assert country_shape("Denmark").contains(Point(14.9, 55.1))   # Bornholm
    assert country_shape("Italy").contains(Point(12.6, 35.5))     # Lampedusa

def test_shape_morocco_cut():
    assert country_shape("Morocco").bounds[1] >= 27.66      # Western Sahara cut

def test_choose_res():
    assert choose_res(country_shape("Luxembourg")) == 6
    assert choose_res(country_shape("Italy")) == 5

def test_reduce_small_country_no_nan():
    shape = country_shape("Luxembourg"); res = choose_res(shape); cells = hexagons(shape, res)
    lat1 = np.arange(51.0, 48.9, -0.1); lon1 = np.arange(5.0, 7.01, 0.1)
    field = np.add.outer(lat1, lon1)
    v = HexIndex(cells, lat1, lon1, res).reduce(field)
    assert len(v) == len(cells) >= 60 and np.isfinite(v).all()
    for c, x in zip(cells, v):
        la, lo = h3.cell_to_latlng(c)
        assert abs(x - (la + lo)) <= 0.15, c
