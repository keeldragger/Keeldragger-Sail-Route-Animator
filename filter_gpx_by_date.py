#!/usr/bin/env python3
"""
Create a new GPX file from a source GPX filtered by date range.
Usage:
  python filter_gpx_by_date.py --start 3/20/2025 --end 4/15/2025 --output Leg1-MexToMarquesas.gpx
  python filter_gpx_by_date.py -s 4/19/2025 -e 4/24/2025 -o Leg2-MarquesasToRangiroa.gpx
  python filter_gpx_by_date.py -i SV_Keeldragger.gpx -s 4/19/2025 -e 4/24/2025 -o out.gpx
"""

import argparse
import xml.etree.ElementTree as ET
from pathlib import Path
from datetime import datetime

SCRIPT_DIR = Path(__file__).resolve().parent
INPUT_NAMES = ("SV_Keeldragger.gpx", "SV_Keeldragger.cpx")
GPX_NS = "http://www.topografix.com/GPX/1/1"


def parse_date(s):
    """Parse date string like 4/19/2025 or 2025-04-19 into datetime (start of day / end of day)."""
    for fmt in ("%m/%d/%Y", "%m/%d/%y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s.strip(), fmt)
        except ValueError:
            continue
    raise ValueError(f"Invalid date: {s!r}. Use M/D/YYYY or YYYY-MM-DD.")


def parse_args():
    p = argparse.ArgumentParser(description="Filter a GPX file by date range.")
    p.add_argument("-i", "--input", type=Path, default=None,
                   help="Input GPX file (default: SV_Keeldragger.gpx or .cpx in script dir)")
    p.add_argument("-o", "--output", type=Path, required=True,
                   help="Output GPX filename (e.g. Leg1-MexToMarquesas.gpx)")
    p.add_argument("-s", "--start", required=True,
                   help="Start date inclusive (e.g. 3/20/2025 or 2025-03-20)")
    p.add_argument("-e", "--end", required=True,
                   help="End date inclusive (e.g. 4/15/2025 or 2025-04-15)")
    args = p.parse_args()
    args.start_dt = parse_date(args.start).replace(hour=0, minute=0, second=0, microsecond=0)
    args.end_dt = parse_date(args.end).replace(hour=23, minute=59, second=59, microsecond=999999)
    if args.start_dt > args.end_dt:
        p.error("Start date must be before or equal to end date.")
    if args.input is not None and not args.input.is_absolute():
        args.input = SCRIPT_DIR / args.input
    if not args.output.is_absolute():
        args.output = SCRIPT_DIR / args.output
    return args


def resolve_input_path(input_opt):
    if input_opt is not None:
        if not input_opt.exists():
            raise FileNotFoundError(f"Input file not found: {input_opt}")
        return input_opt
    for name in INPUT_NAMES:
        p = SCRIPT_DIR / name
        if p.exists():
            return p
    raise FileNotFoundError(
        f"Neither SV_Keeldragger.gpx nor SV_Keeldragger.cpx found in {SCRIPT_DIR}"
    )


def parse_time(elem):
    time_elem = elem.find(f".//{{{GPX_NS}}}time")
    if time_elem is None:
        time_elem = elem.find("time")
    if time_elem is None or not time_elem.text:
        return None
    try:
        return datetime.fromisoformat(
            time_elem.text.replace("Z", "+00:00")
        )
    except ValueError:
        return None


def in_range(dt, start_dt, end_dt):
    if dt is None:
        return False
    if dt.tzinfo:
        from datetime import timezone
        start = start_dt.replace(tzinfo=timezone.utc)
        end = end_dt.replace(tzinfo=timezone.utc)
        return start <= dt <= end
    return start_dt <= dt <= end_dt


def main():
    args = parse_args()
    input_path = resolve_input_path(args.input)
    print(f"Reading: {input_path}")

    tree = ET.parse(input_path)
    root = tree.getroot()

    trk = root.find(f".//{{{GPX_NS}}}trk") or root.find(".//trk")
    if trk is None:
        raise SystemExit("No <trk> found in GPX.")
    trkseg = trk.find(f".//{{{GPX_NS}}}trkseg") or trk.find(".//trkseg")
    if trkseg is None:
        raise SystemExit("No <trkseg> found in GPX.")

    kept = []
    for pt in list(trkseg):
        tag = pt.tag.split("}")[-1] if "}" in pt.tag else pt.tag
        if tag != "trkpt":
            continue
        dt = parse_time(pt)
        if in_range(dt, args.start_dt, args.end_dt):
            kept.append(pt)

    track_name = args.output.stem  # e.g. Leg2-MarquesasToRangiroa
    print(f"Date range: {args.start_dt.date()} to {args.end_dt.date()}")
    print(f"Points in range: {len(kept)}")

    new_root = ET.Element(f"{{{GPX_NS}}}gpx", version="1.1", creator="filter_gpx_by_date")
    new_root.set("xmlns", GPX_NS)
    new_trk = ET.SubElement(new_root, f"{{{GPX_NS}}}trk")
    name_el = ET.SubElement(new_trk, f"{{{GPX_NS}}}name")
    name_el.text = track_name
    new_seg = ET.SubElement(new_trk, f"{{{GPX_NS}}}trkseg")
    for pt in kept:
        new_seg.append(pt)

    out_tree = ET.ElementTree(new_root)
    ET.indent(out_tree, space="  ")
    out_tree.write(
        str(args.output),
        encoding="utf-8",
        xml_declaration=True,
        method="xml",
    )

    print(f"Wrote: {args.output}")


if __name__ == "__main__":
    main()
