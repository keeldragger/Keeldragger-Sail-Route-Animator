# Keeldragger Sail Route Animator

A single-page web app that animates sailboat tracks on a map. Load a GPX track, optionally add waypoints, scrub or play through the route, and overlay weather (radar, wind, gusts, waves).

## Features

- **Open GPX** – Load a track from a local file or (when hosted on a web server) from a URL. Defaults to `SV_Keeldragger.gpx` in the same directory when published.
- **Waypoints** – Load a `.wpt` (DDM) or `.gpx` waypoints file; labels and coordinates show on the map.
- **Map** – OpenSeaMap (Leaflet) or Google Maps. Graticule (equator + 10° grid).
- **Playback** – Speed control (0.5×–30×), play/pause, reset, and a track slider to scrub position.
- **Position** – Current lat/lon in DDM plus UTC and Pacific (PST/PDT) date/time when the track has timestamps.
- **Weather** – Off, Radar (RainViewer), or Wind / Gusts / Waves from a local ECMWF server (optional).
- **Easter egg** – When enabled (5 clicks on the title), the boat icon switches to a “freaking out” face within 20 miles of Nuku Hiva.

## Quick start

### Local (file or localhost)

1. Open `sail-route-animator.html` in a browser (or serve the folder with any static server).
2. Click **Open GPX** and choose a GPX track file.
3. Optionally load a waypoints file (e.g. `Leg1-MexToMarquesasWaypoints.wpt`).
4. Use **Play** or the slider to animate the route.

### Published on a web server

- Place `sail-route-animator.html` and `SV_Keeldragger.gpx` in the same directory. The app will try to load `SV_Keeldragger.gpx` by default.
- Use the **GPX URL** field to load a track from any URL (subject to CORS).

## Filtering GPX by date

To build a leg from a master GPX file:

```bash
pip install -r requirements-ecmwf.txt   # optional, only for ECMWF server
python filter_gpx_by_date.py -s 3/20/2025 -e 4/15/2025 -o Leg1-MexToMarquesas.gpx
python filter_gpx_by_date.py -i SV_Keeldragger.gpx -s 4/19/2025 -e 4/24/2025 -o Leg2-MarquesasToRangiroa.gpx
```

See `filter_gpx_by_date.py --help` for options.

## Weather overlays (optional)

- **Radar** – RainViewer tiles; works without any server.
- **Wind / Gusts / Waves** – Served by a local Python script that fetches ECMWF open data and renders PNGs. See [ECMWF_WEATHER.md](ECMWF_WEATHER.md) for details.

```bash
pip install -r requirements-ecmwf.txt
python ecmwf_weather_server.py
```

Then choose Wind, Gusts, or Waves in the animator’s Weather dropdown. The server runs at `http://localhost:5050`.

## Files

| File | Description |
|------|-------------|
| `sail-route-animator.html` | Single-file animator (map, GPX, waypoints, weather, playback). |
| `filter_gpx_by_date.py` | CLI to filter a GPX by date range and write a new file. |
| `ecmwf_weather_server.py` | Optional Flask server for wind/gusts/waves overlays from ECMWF. |
| `requirements-ecmwf.txt` | Python dependencies for the weather server. |
| `ECMWF_WEATHER.md` | Notes on ECMWF S3 data and overlay usage. |
| `*.gpx`, `*.wpt` | Sample tracks and waypoints. |

## License

Use and modify as you like. ECMWF data is under CC-BY-4.0; see [ECMWF_WEATHER.md](ECMWF_WEATHER.md).
