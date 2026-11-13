"""Render steering and speed traces from an audit CSV."""
import argparse
import csv
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.csv.open() as stream:
        rows = list(csv.DictReader(stream))
    if not rows:
        parser.error("CSV is empty")
    first, last = int(rows[0]["frame"]), int(rows[-1]["frame"])
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="900" height="390" viewBox="0 0 900 390">',
           '<rect width="900" height="390" fill="white"/>']
    for panel, fields in enumerate((
        ("target_steering_rad", "previous_steering_rad"),
        ("target_speed_mps", "measured_speed_mps"),
    )):
        top = 25 + 175 * panel
        values = [float(row[field]) for row in rows for field in fields]
        lo, hi = min(values), max(values)
        svg.append(f'<rect x="65" y="{top+25}" width="810" height="120" fill="#f1f5f9"/>')
        for i, (field, color) in enumerate(zip(fields, ("#1746a2", "#b54a00"))):
            svg.append(f'<text x="{65+270*i}" y="{top+13}" fill="{color}">{field}</text>')
            segments = [[]]
            previous = first - 1
            for row in rows:
                frame = int(row["frame"])
                if frame > previous + 1 and segments[-1]:
                    segments.append([])
                x = 65 + 810 * (frame-first) / max(1, last-first)
                y = top + 145 - 120 * (float(row[field])-lo) / (hi-lo or 1)
                segments[-1].append(f"{x:.2f},{y:.2f}")
                previous = frame
            for points in segments:
                svg.append(f'<polyline points="{" ".join(points)}" fill="none" stroke="{color}" stroke-width="1"/>')
        svg.append(f'<text x="8" y="{top+32}">{hi:.2f}</text><text x="8" y="{top+145}">{lo:.2f}</text>')
    svg.append(f'<text x="65" y="375">Frame index {first}–{last}. Breaks indicate omitted frames.</text></svg>')
    args.output.write_text("\n".join(svg))


if __name__ == "__main__":
    main()
