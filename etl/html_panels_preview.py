"""Draw the HTML panels on pages 01 and 04 without Power BI, check them against HTML Content
Secure's published rules, and write the DAX that checks the live model.

    python etl/html_panels_preview.py [capital.html profitability.html] [state, such as "Germany"]

The figures are worked out in pandas from data/, for every quarter, year and country, then put
through the templates the measures use. etl/checks/verify_html_panels.dax asks the model whether
its measures return exactly that text, so nothing in the check comes from DAX.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

import milestone_html as mh
import milestone_kpi as kpi
from html_panels import CARDS, CARDS_MEASURE, LABEL_AT, LINE, PLOT, T, YTD_CSS, YTD_MEASURE
from milestone_html import fill
from milestone_kpi import BASE, TOP, rounded

ROOT = Path(__file__).resolve().parents[1]
ITEMS = {2520102: "CET1", 2520101: "Own", 2520138: "Risk", 2520901: "T1", 2520903: "Exposure"}
PROFIT = 2520335


def load():
    f = pd.concat(pd.read_csv(p) for p in sorted((ROOT / "data").glob("fact_prudential_*.csv")))
    periods, banks = pd.read_csv(ROOT / "data" / "dim_period.csv"), pd.read_csv(ROOT / "data" / "dim_bank.csv")
    f = f.merge(periods[["Period", "Label", "Year", "Quarter", "Sort"]]).merge(banks[["LEI", "Country", "SizeBand"]])
    return f, periods.set_index("Sort").Label.to_dict(), sorted(banks.Country.unique())


def bn(v: float) -> str:
    a = abs(v)
    return ("-" if round(v, 9) < 0 else "") + "€" + (
        f"{int(rounded(a)):,}bn" if a >= 9.95 else f"{rounded(a, 1)}bn" if a >= .9995 else f"{rounded(1000 * a)}m")


def cards(f: pd.DataFrame, q: int, label: str) -> str:
    wide = f[f.ItemKey.isin(ITEMS)].pivot_table(index=["Sort", "LEI"], columns="ItemKey", values="Amount", aggfunc="sum").rename(columns=ITEMS)
    figures, banks = {}, {}
    for s in range(1, 13):
        d = wide.loc[s] if s in wide.index.get_level_values(0) else wide.iloc[:0]
        each = (d.CET1 / d.Risk).dropna()
        def ratio(a, b):
            return d[a].sum() / d[b].sum() if d[a].notna().any() and d[b].sum() else None
        figures[s] = [ratio("CET1", "Risk"), each.mean() if len(each) else None, each.median() if len(each) else None,
                      ratio("Own", "Risk"), ratio("T1", "Exposure"), d.CET1.sum() / 1000 if d.CET1.notna().any() else None]
        banks[s] = int(d.CET1.notna().sum())
    pair, out = q > 4, []
    for i, (name, _, places) in enumerate(CARDS):
        show = bn if places is None else lambda v: rounded(100 * v, places) + "%"
        v, b = figures[q][i], figures[q - 4][i] if pair else None
        lines = {end: [(s, figures[s][i]) for s in range(max(1, end - 3), end + 1) if figures[s][i] is not None] for end in (q, q - 4)}
        high = max([y for points in lines.values() for _, y in points], default=0)
        line = {end: " ".join(f"{rounded(4 + (LINE - 8) / 3 * (s - end + 3), 1)},{rounded(BASE - (BASE - TOP) * y / high, 1)}"
                              for s, y in points) for end, points in lines.items()}
        tone = "same"
        if not pair:
            change = "<span>No year before to compare</span>"
        elif v is None:
            change = "<span>No bank reports it</span>"
        elif b is None:
            change = "<span>Not reported a year before</span>"
        else:
            p = places or 1
            move = 100 * (v - b) / b if places is None else float(rounded(100 * v, p)) - float(rounded(100 * b, p))
            if float(rounded(abs(move), p)) == 0:
                change = f"No change <span>from {show(b)}</span>"
            else:
                tone = "good" if move > 0 else "bad"
                change = f"{'▲' if move > 0 else '▼'} {rounded(abs(move), p)}{'%' if places is None else ' points'} <span>from {show(b)}</span>"
        out.append(fill(kpi.T["card"], w=LINE, name=name, value="None" if v is None else show(v), tone=tone, change=change,
                        now=line[q], before=line[q - 4]))
    key = (f"At {label}" + (", against the same quarter a year before. " if pair else ". The data has no earlier year to compare with. ")
           + "Orange: " + (f"the four quarters to {label}." if q > 3 else "the quarters so far.")
           + (" Grey: the quarters a year before." if pair else "") + f" Banks reporting: {banks[q]}"
           + (f", from {banks[q - 4]}" if pair else "") + ".")
    return fill(kpi.T["panel"], cards="".join(out), key=key)


def ytd(f: pd.DataFrame, years: list[int]) -> str:
    whole = [y for y in years if y < 2025]
    if not whole:
        return fill(T["plain"], title=f"No complete year for {max(years)}", why="The data stops before that year ends, so there is no full-year profit to compare with the quarters.")
    y = max(whole)
    p = f[(f.ItemKey == PROFIT) & (f.Year == y)]
    full, quarters = p[p.QuartersInYTD == 4], p.groupby("Quarter").Amount.sum() / 1000
    if full.empty:
        return fill(T["plain"], title=f"No full-year profit for {y}", why="No bank here reports four quarters for that year.")
    full, total = full.Amount.sum() / 1000, quarters.sum()
    if len(quarters) < 2:
        return fill(T["plain"], title=f"{y} profit was {bn(full)}", why="Only one figure is reported for that year here, so there are no quarters to add up.")
    if quarters.min() <= 0 or full <= 0:
        return fill(T["plain"], title=f"{y} profit was {bn(full)}", why=f"Some of the figures are losses, so they cannot be drawn as a pile. Added up they give {bn(total)}, which is wrong: each quarter already includes the ones before it.")
    tall, ratio, under, blocks = max(total, full), total / full, 0, ""
    for q, v in quarters.items():
        name, h = "Q1" if q == 1 else f"Q1 to Q{q}", PLOT * v / tall
        blocks += fill(T["block"], b=rounded(PLOT * under / tall, 1), h=rounded(h, 1), i=q - 1, name=name, value=bn(v),
                       label=f"{name}: {bn(v)}" if float(rounded(h, 1)) >= LABEL_AT else "")
        under += v
    h = PLOT * full / tall
    title = f"Add up the quarters and {y} profit comes out " + (
        f"{rounded(ratio, 1)} times too big" if round(ratio, 9) >= 1.25 else f"at {bn(total)}, not {bn(full)}")
    gap = bn(quarters.get(4, 0)) != bn(full)
    return fill(T["ytd"], title=title, gap=" Some banks have a different year end, so Q4 and the full year differ." if gap else "",
                blocks=blocks, sum=bn(total), all={2: "both", 3: "all three", 4: "all four"}[len(quarters)], h=rounded(h, 1),
                year=bn(full), label=f"Full year: {bn(full)}" if float(rounded(h, 1)) >= LABEL_AT else "")


def main() -> None:
    f, quarters, countries = load()
    mh.check_css(kpi.CSS), mh.check_css(YTD_CSS)
    rows, shown = [], {}

    def add(label, measure, where, text):
        mh.check(text)
        shown[label, measure] = text
        rows.append((f"{label}: {measure}", f"CALCULATE([{measure}]{', ' + where if where else ''})", text))

    add("Nothing picked", CARDS_MEASURE, "", cards(f, 12, quarters[12]))
    for s, label in quarters.items():
        add(label, CARDS_MEASURE, f"'Period'[Quarter] = \"{label}\"", cards(f, s, label))
    add("Nothing picked", YTD_MEASURE, "", ytd(f, [2022, 2023, 2024, 2025]))
    for y in (2022, 2023, 2024, 2025):
        add(str(y), YTD_MEASURE, f"'Period'[Year] = {y}", ytd(f, [y]))
    for c in countries:
        d, where = f[f.Country == c], f"'Bank'[Country] = \"{c}\""
        add(c, CARDS_MEASURE, where, cards(d, 12, quarters[12]))
        add(c, YTD_MEASURE, where, ytd(d, [2022, 2023, 2024, 2025]))
        add(f"{c}, 2023", YTD_MEASURE, f"{where}, 'Period'[Year] = 2023", ytd(d, [2023]))
    for b in sorted(f.SizeBand.unique()):
        add(b, CARDS_MEASURE, f"'Bank'[Size Band] = \"{b}\"", cards(f[f.SizeBand == b], 12, quarters[12]))
    (ROOT / "etl" / "checks" / "verify_html_panels.dax").write_text(mh.checks_query(
        "// Pages 01 and 04, the HTML panels: run in Power BI Desktop's DAX query view, after a refresh.\n"
        f"// {len(rows)} checks. Each compares a measure with the text worked out in pandas by etl/html_panels_preview.py,\n"
        "// which wrote this file. Every row should say True.\n", rows), encoding="utf-8", newline="\n")
    print(f"HTML and stylesheets pass the visual's published rules; {len(rows)} checks written")
    if len(sys.argv) > 2:
        import build_report
        state = sys.argv[3] if len(sys.argv) > 3 else "Nothing picked"
        text = {n: t for (s, n), t in shown.items() if s == state}
        for path, page in zip(sys.argv[1:3], (build_report.page_capital, build_report.page_profit)):
            Path(path).write_text(mh.preview(page()[1], text), encoding="utf-8")


if __name__ == "__main__":
    main()
