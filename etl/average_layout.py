"""Where each circle sits on page 06, for every quarter, in both pictures.

    python etl/average_layout.py        # writes etl/average_layout.csv

A circle's left-right position is its bank's ratio, so the only freedom is up and down. Largest
first, each goes as close to the middle line as it can without touching one already placed. That
needs each circle to know about the others, which DAX is bad at, so it is worked out here and
etl/average_model.py stores it in the model as the hidden table Bubble Layout. The table holds
positions and nothing else: every ratio and size on the page is measured from the data.
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

import pandas as pd

from average_templates import LARGE, LEAST, LEFT, LOW, SMALL, SPAN, TOP_RATIO, WIDTH

ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "etl" / "average_layout.csv"
CET1, TREA = 2520102, 2520138


def load() -> pd.DataFrame:
    """One row per bank and quarter that reported both figures: capital, risk and the ratio."""
    f = pd.concat(pd.read_csv(p) for p in sorted((ROOT / "data").glob("fact_prudential_*.csv")))
    q = (f[f.ItemKey.isin([CET1, TREA])].pivot_table(index=["Period", "LEI"], columns="ItemKey", values="Amount", aggfunc="sum")
         .rename(columns={CET1: "Capital", TREA: "Risk"}).dropna().reset_index())
    q["Ratio"] = q.Capital / q.Risk
    q = q.merge(pd.read_csv(ROOT / "data" / "dim_bank.csv"), on="LEI").merge(
        pd.read_csv(ROOT / "data" / "dim_period.csv")[["Period", "Label", "Sort"]], on="Period")
    return q.sort_values(["Sort", "Risk"], ascending=[True, False], ignore_index=True)


def radii(drawn: pd.DataFrame) -> list[float]:
    return [max(LEAST, LARGE * math.sqrt(w / drawn.Risk.max())) for w in drawn.Risk]


def pack(xs: list[float], rs: list[float]) -> list[int]:
    placed: list[tuple[float, float, float]] = []
    ys = [0] * len(xs)
    for i in sorted(range(len(xs)), key=lambda i: (-rs[i], i)):
        options = [0.0]
        for px, py, pr in placed:
            reach, dx = pr + rs[i] + 1, abs(px - xs[i])
            if dx < reach:
                rise = math.sqrt(reach * reach - dx * dx)
                options += [py + rise, py - rise]
        y = next(y for y in sorted(options, key=lambda y: (abs(y), y))
                 if all((px - xs[i]) ** 2 + (py - y) ** 2 >= (pr + rs[i] + 0.9) ** 2 for px, py, pr in placed))
        placed.append((xs[i], y, rs[i]))
        ys[i] = round(y)
    return ys


def main() -> None:
    rows = []
    for sort, g in load().groupby("Sort"):
        d = g[g.Ratio <= TOP_RATIO]
        xs = [LEFT + (r - LOW) / SPAN * WIDTH for r in d.Ratio]
        rs = radii(d)
        equal, risk = pack(xs, [SMALL] * len(d)), pack(xs, rs)
        print(f"  {g.Label.iloc[0]}: {len(d)} circles, equal {min(equal)} to {max(equal)}, "
              f"risk {min(y - r for y, r in zip(risk, rs)):.0f} to {max(y + r for y, r in zip(risk, rs)):.0f}")
        rows += zip(d.LEI, [sort] * len(d), equal, risk)
    with LAYOUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["LEI", "Quarter No", "Equal Y", "Risk Y"])
        w.writerows(rows)
    print(f"{len(rows)} positions written")


if __name__ == "__main__":
    main()
