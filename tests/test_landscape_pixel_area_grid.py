"""Landscape metrics must measure the pixel area on the grid the histogram counts.

Without ``crs``, ``ee.Image.pixelArea()`` is reduced on a lat/long grid (790 m² per "30 m" pixel at
28°N, 580 m² at 50°N) while NLCD and the AAFC inventory count true 900 m² Albers pixels: the USA and
Canada pages' landscape areas came out 1.14× and 1.55× low (found 2026-11-16). Same rule as
tests/test_canada_pixel_area_grid.py. No network: ``ee`` is replaced by a recorder.
"""

import sys
import types

from naturametrics.services import landscape_metrics as lm


def test_area_is_reduced_on_the_land_cover_images_grid(monkeypatch):
    calls = []

    class Img:
        def reduceRegions(self, **kw):
            calls.append(kw)
            return "reduced"

    ee = types.ModuleType("ee")
    ee.Image = types.SimpleNamespace(pixelArea=lambda: Img())
    ee.Reducer = types.SimpleNamespace(mean=lambda: "mean")
    monkeypatch.setitem(sys.modules, "ee", ee)

    class Counted:
        def select(self, i):
            assert i == 0
            return types.SimpleNamespace(projection=lambda: "ALBERS_30M")

    assert lm._pixel_area_reduce(Counted(), "fc") == "reduced"
    assert calls[-1]["crs"] == "ALBERS_30M"
    assert calls[-1]["scale"] == lm.EE_DEFAULT_SCALE_M and calls[-1]["collection"] == "fc"
