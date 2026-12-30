"""Draw page 06 without Power BI, check its HTML against HTML Content Secure's published rules, and
write the DAX that checks the live model.

    python etl/average_preview.py [out.html] [quarter, such as "Q2 2025"] [risk or equal]

The figures are worked out in pandas from data/, for every quarter, then put through the same
templates the DAX measures use. etl/checks/verify_average.dax holds the finished HTML and asks the
model whether its measures return exactly that, so nothing in the check comes from DAX.
"""

from __future__ import annotations

import sys
from html import escape
from pathlib import Path

import pandas as pd

import milestone_html as mh
from average_layout import LAYOUT, load, radii
from average_templates import CSS, EQUAL, LEFT, LISTED, LOW, RISK, SHORT, SPAN, T, TOP_RATIO, WIDTH
from milestone_html import fill, rounded

ROOT = Path(__file__).resolve().parents[1]
NUMBER = {2: "Two", 3: "Three"}


def pct(x: float, places: int = 1) -> str:
    return rounded(100 * x, places) + "%"


def at(ratio: float) -> str:
    return rounded(LEFT + (ratio - LOW) / SPAN * WIDTH)


def name_of(bank: str) -> str:
    return escape(bank, quote=False).replace("'", "&#39;")


def panels(q: pd.DataFrame, layout: pd.DataFrame, trend: str) -> dict[str, dict[str, str]]:
    average, sector = q.Ratio.mean(), q.Capital.sum() / q.Risk.sum()
    assert average > sector
    drawn, off = q[q.Ratio <= TOP_RATIO], q[q.Ratio > TOP_RATIO].sort_values("Ratio")
    place = layout.set_index("LEI")
    circles = "".join(
        fill(T["bank"], big=" big" if b.SizeBandSort == 1 else "", x=at(b.Ratio), e=place["Equal Y"][b.LEI], k=place["Risk Y"][b.LEI],
             r=rounded(r, 1), tip=f"{name_of(b.Bank)}: {pct(b.Ratio)}", name=SHORT.get(b.Bank, ""))
        for b, r in zip(drawn.itertuples(), radii(drawn)))
    offs = [pct(r, 0) for r in off.Ratio]
    views = {}
    for method, view, here, other, words, otherwords in (
            (RISK, "risk", sector, average, "when every euro of risk", "counting each bank once"),
            (EQUAL, "equal", average, sector, "when every bank", "weighting by risk")):
        views[method] = fill(
            T["banks"], n=len(q), quarter=q.Label.iloc[0], big=int((q.SizeBandSort == 1).sum()), view=view, circles=circles,
            area="Area: risk-weighted assets. " if view == "risk" else "",
            other=at(other), otherratio=pct(other), otherwords=otherwords, here=at(here), shift=rounded((other - here) / SPAN * WIDTH),
            ratio=pct(here), words=words,
            off=f"{NUMBER[len(offs)]} more banks are off the scale, at {', '.join(offs[:-1])} and {offs[-1]}")
    band = q.groupby(["SizeBandSort", "SizeBand"])[["Capital", "Risk"]].sum()
    ratio = band.Capital / band.Risk
    assert ratio.iloc[0] == ratio.min()
    return {
        "Average Headline HTML": fill(
            T["headline"], title=f"The average says {pct(average)}. The sector's ratio is {pct(sector)}.",
            sub="Small banks hold more capital for the risk they carry, and a simple average gives each one the same weight as "
                f"{SHORT[q.Bank[q.Risk.idxmax()]]}."),
        "Average Banks HTML": views,
        "Average Sizes HTML": fill(
            T["sizes"], title="The largest banks run the thinnest ratios", share=pct(band.Risk.iloc[0] / band.Risk.sum(), 0),
            rows="".join(fill(T["size"], band=b, sort=s, w=rounded(100 * v / ratio.max(), 1), ratio=pct(v))
                         for (s, b), v in ratio.items())),
        "Average High HTML": fill(
            T["high"], n=NUMBER[len(off)], all=pct(average), rest=pct(drawn.Ratio.mean()), rows="".join(
                fill(T["highrow"], name=LISTED[b.Bank], w=rounded(100 * b.Ratio / off.Ratio.max(), 1), ratio=pct(b.Ratio, 0))
                for b in off[::-1].itertuples())),
        "Average Trend HTML": trend,
    }


def trend_html(data: pd.DataFrame) -> str:
    g = data[data.InConstantPanel == "Yes"].groupby("Sort")
    average, sector = g.Ratio.mean(), g.Capital.sum() / g.Risk.sum()
    assert (average > sector).all(), "the gap closed"
    def line(s): return " ".join(f"{rounded(8 + 30.5 * (i - 1), 1)},{rounded(104 - 850 * (v - 0.13), 1)}" for i, v in s.items())
    ay, sy = (105 - 850 * (s.iloc[-1] - 0.13) for s in (average, sector))
    names = data.drop_duplicates("Sort").set_index("Sort").Label
    return fill(T["trend"], n=int((pd.read_csv(ROOT / "data" / "dim_bank.csv").InConstantPanel == "Yes").sum()),
                first=names.iloc[0], last=names.iloc[-1], a0=pct(average.iloc[0]), a1=pct(average.iloc[-1]), s0=pct(sector.iloc[0]),
                s1=pct(sector.iloc[-1]), avline=line(average), seline=line(sector), ay=rounded(ay), ay2=rounded(ay + 15),
                sy=rounded(sy), sy2=rounded(sy + 15))


def main() -> None:
    mh.check_css(CSS)
    data, layout = load(), pd.read_csv(LAYOUT)
    trend = trend_html(data)
    states = {q.Label.iloc[0]: panels(q, layout[layout["Quarter No"] == sort], trend) for sort, q in data.groupby("Sort")}
    last = list(states)[-1]
    rows = []
    for quarter, built in states.items():
        for name, text in built.items():
            for view in (text.values() if isinstance(text, dict) else [text]):
                mh.check(view)
            where = f"'Period'[Quarter] = \"{quarter}\""
            if not isinstance(text, dict):
                rows.append((f"{quarter}: {name}", f"CALCULATE([{name}], {where})", text))
            elif quarter in (last, "Q3 2022"):   # the circles are long, so the check takes the first quarter and the last
                rows += [(f"{quarter}: {name}, {method}", f"CALCULATE([{name}], {where}, '{'Counting Method'}'[Method] = \"{method}\")", view)
                         for method, view in text.items()]
    rows += [(f"No quarter picked: {name}", f"[{name}]", text[RISK] if isinstance(text, dict) else text)
             for name, text in states[last].items()]
    mh.check(T["empty"])
    (ROOT / "etl" / "checks" / "verify_average.dax").write_text(mh.checks_query(
        "// Page 06, The Average in Motion: run in Power BI Desktop's DAX query view, after a refresh.\n"
        f"// {len(rows)} checks. Each compares a measure with the text worked out in pandas by etl/average_preview.py,\n"
        "// which wrote this file. Every row should say True.\n", rows), encoding="utf-8", newline="\n")
    longest = max(len(t) for s in states.values() for t in s["Average Banks HTML"].values())
    print(f"HTML and stylesheet pass the visual's published rules; longest text {longest:,}; {len(rows)} checks written")
    if len(sys.argv) > 1:
        import average_page
        import build_report
        text = dict(states[sys.argv[2] if len(sys.argv) > 2 else last])
        text["Average Banks HTML"] = text["Average Banks HTML"][EQUAL if sys.argv[3:] == ["equal"] else RISK]
        Path(sys.argv[1]).write_text(mh.preview(average_page.build(build_report.masthead, build_report.slicer)[1], text), encoding="utf-8")


if __name__ == "__main__":
    main()
