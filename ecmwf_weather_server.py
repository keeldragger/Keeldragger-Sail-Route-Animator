#!/usr/bin/env python3
"""
Local server that serves ECMWF overlay images (wind, gusts, waves) for the
sail route animator. Data is fetched from the free s3://ecmwf-forecasts/ bucket
(see ECMWF_WEATHER.md).

Usage:
  pip install ecmwf-opendata xarray cfgrib numpy pillow flask
  python ecmwf_weather_server.py

Then in the animator, set Weather to Wind, Gusts, or Waves.
"""

import io
import os
import time
from pathlib import Path

from flask import Flask, send_file, Response

app = Flask(__name__)
CACHE_DIR = Path(__file__).resolve().parent / ".ecmwf_cache"
CACHE_TTL = 6 * 3600  # 6 hours

try:
    from ecmwf.opendata import Client
    HAS_ECMWF = True
except ImportError:
    HAS_ECMWF = False

try:
    import numpy as np
    from PIL import Image
    HAS_IMAGE = True
except ImportError:
    HAS_IMAGE = False

try:
    import xarray as xr
    HAS_CFGRIB = True
except ImportError:
    HAS_CFGRIB = False


def _ensure_cache():
    CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _get_latest_run():
    """Return (date_str, time_str) for latest 00z or 12z run (UTC)."""
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    date_str = now.strftime("%Y%m%d")
    hour = now.hour
    time_str = "12z" if hour >= 12 else "00z"
    return date_str, time_str


def _fetch_oper_step0():
    """Download latest oper 0h GRIB to cache. Returns path or None."""
    if not HAS_ECMWF:
        return None
    _ensure_cache()
    date_str, time_str = _get_latest_run()
    out = CACHE_DIR / f"oper_0h_{date_str}_{time_str}.grib2"
    if out.exists() and (time.time() - out.stat().st_mtime) < CACHE_TTL:
        return out
    try:
        client = Client(source="aws")
        client.retrieve(
            stream="oper",
            type="fc",
            step=0,
            param=["10u", "10v", "10fg"],
            target=str(out),
        )
        return out if out.exists() else None
    except Exception:
        return None


def _fetch_wave_step0():
    """Download latest wave 0h GRIB to cache. Returns path or None."""
    if not HAS_ECMWF:
        return None
    _ensure_cache()
    date_str, time_str = _get_latest_run()
    out = CACHE_DIR / f"wave_0h_{date_str}_{time_str}.grib2"
    if out.exists() and (time.time() - out.stat().st_mtime) < CACHE_TTL:
        return out
    try:
        client = Client(source="aws")
        client.retrieve(
            stream="wave",
            type="fc",
            step=0,
            param=["swh"],
            target=str(out),
        )
        return out if out.exists() else None
    except Exception:
        return None


def _grib_to_array(grib_path, param):
    """Read one parameter from GRIB and return (lats, lons, values)."""
    if not HAS_CFGRIB:
        return None
    try:
        # Oper file can have multiple messages; open each param or use filter_by_keys
        if param == "wind_speed":
            ds_u = xr.open_dataset(grib_path, engine="cfgrib", backend_kwargs={"filter_by_keys": {"shortName": "10u"}})
            ds_v = xr.open_dataset(grib_path, engine="cfgrib", backend_kwargs={"filter_by_keys": {"shortName": "10v"}})
            u = ds_u[list(ds_u.data_vars)[0]].values
            v = ds_v[list(ds_v.data_vars)[0]].values
            data = np.sqrt(np.asarray(u) ** 2 + np.asarray(v) ** 2)
            lats = ds_u["latitude"].values
            lons = ds_u["longitude"].values
            ds_u.close()
            ds_v.close()
        elif param == "10fg":
            ds = xr.open_dataset(grib_path, engine="cfgrib", backend_kwargs={"filter_by_keys": {"shortName": "10fg"}})
            data = ds[list(ds.data_vars)[0]].values.squeeze()
            lats = ds["latitude"].values
            lons = ds["longitude"].values
            ds.close()
        elif param == "swh":
            ds = xr.open_dataset(grib_path, engine="cfgrib")
            if "swh" in ds.variables:
                data = ds["swh"].values.squeeze()
            else:
                data = ds[list(ds.data_vars)[0]].values.squeeze()
            lats = ds["latitude"].values
            lons = ds["longitude"].values
            ds.close()
        else:
            return None
        return (lats, lons, np.asarray(data).squeeze())
    except Exception:
        return None


# Wind overlay: knots -> blue 0-8, green 8-15, yellow 15-20, red 20-25, dark red 25+
WIND_BOUNDS_KNOTS = [0, 8, 15, 20, 25, 100]
# Waves overlay: meters -> blue ≤1, green 1-2, yellow 2-3, red 3-4, dark red 4+
WAVE_BOUNDS_M = [0, 1, 2, 3, 4, 100]
BAND_COLORS = ["#2563eb", "#16a34a", "#eab308", "#dc2626", "#7f1d1d"]  # blue, green, yellow, red, dark red
MS_TO_KNOTS = 1.94384


def _wind_to_png(lats, lons, data_m_s):
    """Render wind (m/s) as PNG with knot-based color bands."""
    if not HAS_IMAGE or data_m_s is None:
        return None
    data = np.asarray(data_m_s).squeeze() * MS_TO_KNOTS  # m/s -> knots
    data = np.nan_to_num(data, nan=0)
    if lats[0] < lats[-1]:
        data = np.flipud(data)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.colors import BoundaryNorm, ListedColormap
        cmap = ListedColormap(BAND_COLORS)
        norm = BoundaryNorm(WIND_BOUNDS_KNOTS, cmap.N, clip=True)
        fig, ax = plt.subplots(figsize=(7.2, 3.6), dpi=100)
        ax.imshow(data, extent=[-180, 180, -90, 90], aspect="auto", cmap=cmap, norm=norm)
        ax.axis("off")
        fig.patch.set_facecolor("none")
        ax.patch.set_facecolor("none")
        buf = io.BytesIO()
        plt.savefig(buf, format="png", bbox_inches="tight", pad_inches=0, facecolor="none")
        plt.close(fig)
        buf.seek(0)
        return buf.read()
    except Exception:
        return None


def _waves_to_png(lats, lons, data_m):
    """Render wave height (m) as PNG with meter-based color bands."""
    if not HAS_IMAGE or data_m is None:
        return None
    data = np.asarray(data_m).squeeze()
    data = np.nan_to_num(data, nan=0)
    if lats[0] < lats[-1]:
        data = np.flipud(data)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.colors import BoundaryNorm, ListedColormap
        cmap = ListedColormap(BAND_COLORS)
        norm = BoundaryNorm(WAVE_BOUNDS_M, cmap.N, clip=True)
        fig, ax = plt.subplots(figsize=(7.2, 3.6), dpi=100)
        ax.imshow(data, extent=[-180, 180, -90, 90], aspect="auto", cmap=cmap, norm=norm)
        ax.axis("off")
        fig.patch.set_facecolor("none")
        ax.patch.set_facecolor("none")
        buf = io.BytesIO()
        plt.savefig(buf, format="png", bbox_inches="tight", pad_inches=0, facecolor="none")
        plt.close(fig)
        buf.seek(0)
        return buf.read()
    except Exception:
        return None


def _array_to_png(lats, lons, data, vmin=None, vmax=None, cmap_name="viridis"):
    """Render 2D array to PNG. Returns bytes."""
    if not HAS_IMAGE or data is None:
        return None
    if vmin is None:
        vmin = float(np.nanmin(data)) if data.size else 0
    if vmax is None:
        vmax = float(np.nanmax(data)) if data.size else 1
    if vmax <= vmin:
        vmax = vmin + 1
    if lats[0] < lats[-1]:
        data = np.flipud(data)
    norm = (data - vmin) / (vmax - vmin)
    norm = np.clip(np.nan_to_num(norm, nan=0), 0, 1)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(7.2, 3.6), dpi=100)
        ax.imshow(norm, extent=[-180, 180, -90, 90], aspect="auto", cmap=cmap_name, vmin=0, vmax=1)
        ax.axis("off")
        fig.patch.set_facecolor("none")
        ax.patch.set_facecolor("none")
        buf = io.BytesIO()
        plt.savefig(buf, format="png", bbox_inches="tight", pad_inches=0, facecolor="none")
        plt.close(fig)
        buf.seek(0)
        return buf.read()
    except Exception:
        return None


def _serve_layer(layer_name):
    if layer_name == "wind":
        path = _fetch_oper_step0()
        if not path:
            return None
        out = _grib_to_array(path, "wind_speed")
        if not out:
            return None
        lats, lons, data = out
        return _wind_to_png(lats, lons, data)
    if layer_name == "gusts":
        path = _fetch_oper_step0()
        if not path:
            return None
        out = _grib_to_array(path, "10fg")
        if not out:
            return None
        lats, lons, data = out
        return _array_to_png(lats, lons, data, vmin=0, vmax=40)
    if layer_name == "waves":
        path = _fetch_wave_step0()
        if not path:
            return None
        out = _grib_to_array(path, "swh")
        if not out:
            return None
        lats, lons, data = out
        return _waves_to_png(lats, lons, data)
    return None


@app.route("/<layer>.png")
def layer_png(layer):
    if layer not in ("wind", "gusts", "waves"):
        return "Invalid layer", 404
    if not HAS_ECMWF:
        return "Install ecmwf-opendata", 503
    if not HAS_CFGRIB:
        return "Install xarray and cfgrib (and eccodes)", 503
    if not HAS_IMAGE:
        return "Install numpy and pillow", 503
    data = _serve_layer(layer)
    if data is None:
        return "Could not generate overlay", 503
    return Response(data, mimetype="image/png", headers={"Access-Control-Allow-Origin": "*"})


@app.after_request
def cors(resp):
    resp.headers["Access-Control-Allow-Origin"] = "*"
    return resp


if __name__ == "__main__":
    print("ECMWF weather overlay server: http://localhost:5050")
    print("Layers: /wind.png, /gusts.png, /waves.png")
    app.run(host="0.0.0.0", port=5050, threaded=True)
