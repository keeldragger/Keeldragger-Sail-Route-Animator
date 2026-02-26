# ECMWF weather overlay (wind, gusts, waves)

## Does the S3 bucket provide current and free weather?

**Yes.** The **Amazon S3 bucket `s3://ecmwf-forecasts/`** (and its HTTP endpoint) provides **current** and **free** ECMWF forecast data. No AWS account is required; access is anonymous (e.g. `aws s3 ls --no-sign-request s3://ecmwf-forecasts/`). Data is released about 1 hour after the real-time dissemination schedule and is under CC-BY-4.0.

- **Registry:** [Registry of Open Data on AWS – ECMWF real-time forecasts](https://registry.opendata.aws/ecmwf-forecasts/)
- **HTTP base (examples):** `https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/`
- **Path pattern:** `YYYYMMDD/HHz/ifs/0p25/<stream>/YYYYMMDDHH0000-<step>h-<stream>-<type>.grib2`

## What’s available for wind, gusts, and waves?

| Layer    | Stream (00/12z) | Stream (06/18z) | GRIB parameters      |
|----------|------------------|------------------|------------------------|
| **Wind** (10 m) | `oper`           | `scda`           | 10u, 10v (→ speed)    |
| **Wind gusts**  | `oper`           | `scda`           | 10fg                   |
| **Waves**       | `wave`           | `scwv`           | swh (significant height) |

- **Wind:** 10 m U/V in atmospheric `oper` or `scda` GRIB2.
- **Wind gusts:** 10 m gust (`10fg`) in the same atmospheric files.
- **Waves:** Significant wave height and related fields in `wave` or `scwv` GRIB2.

All three are available in the open dataset; the animator can toggle between **Wind**, **Wind gusts**, and **Waves** when the ECMWF weather server is running.

## Using the ECMWF overlays in the animator

1. **Install dependencies** (requires [eccodes](https://confluence.ecmwf.int/display/ECC/ecCodes+installation) for cfgrib):
   ```bash
   pip install -r requirements-ecmwf.txt
   # If using conda: conda install -c conda-forge eccodes cfgrib
   ```
2. **Run the weather server:**
   ```bash
   python ecmwf_weather_server.py
   ```
   Server runs at `http://localhost:5050` and serves `/wind.png`, `/gusts.png`, `/waves.png`.
3. In the animator, use the **Weather** dropdown: **Off** | **Radar** (RainViewer) | **Wind** | **Gusts** | **Waves**.
4. Choose **Wind**, **Gusts**, or **Waves** to load the ECMWF overlay from the local server. If the server is not running, the image will not load; use **Radar** or **Off** instead.
