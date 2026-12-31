"""The headline cards at the top of an opening page: value, change on the year before, and the
shape of the year, drawn by HTML Content Secure (see milestone_html.py). One design, every report.

Each card shows the twelve months to the last month in view, so a part-year is never compared with
a whole one. The change needs the full twelve months before that; without them the card says so.

cards_dax() writes the measure. cards_html() completes the same templates in Python from figures
worked out in pandas, for the preview and for the verify file.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from milestone_html import BASE_CSS, STILL, dax, fill
from milestone_html import fmt as plain_fmt

VERSION = "1.0.0"
HEIGHT = 172
TOP, BASE = 6, 44   # the sparkline's drawing area; zero is at BASE

CSS = BASE_CSS + """
.kpis { display: flex; gap: 18px; }
.kpi { flex: 1; min-width: 0; border-top: 3px solid #000000; padding-top: 6px; }
.kn { font-size: 13px; line-height: 1.3; color: #636366; white-space: nowrap; }
.kv { font-size: 28px; line-height: 1.2; font-weight: 600; color: #000000; }
.good, .bad, .same { font-size: 13px; line-height: 1.35; font-weight: 600; white-space: nowrap; }
.good { color: #1E7A4C; } .bad { color: #B3261E; } .same { color: #3A3A3C; }
.kpi p span { font-weight: 400; color: #636366; }
.sp { position: relative; margin-top: 4px; height: 48px; overflow: hidden; }
.veil { position: absolute; left: 0; top: 0; width: 100%; height: 100%; background: #FFFFFF; transform: translateX(100%); animation: wipe 1.4s ease-out backwards; }
@keyframes wipe { from { transform: translateX(0); } }
polyline { fill: none; } .py { stroke: #C7C7CC; stroke-width: 2; } .cy { stroke: #FF6A00; stroke-width: 2.5; }
.panel .key { margin: 0; font-size: 12px; }
""" + STILL

T = {
    "panel": "<div class='panel'><div class='kpis'>{cards}</div><p class='note key'>{key}</p></div>",
    "card": "<div class='kpi'><p class='kn'>{name}</p><p class='kv'>{value}</p><p class='{tone}'>{change}</p>"
            "<div class='sp'><svg width='{w}' height='48' viewBox='0 0 {w} 48'>"
            "<polyline class='py' points='{before}'></polyline><polyline class='cy' points='{now}'></polyline></svg>"
            "<div class='veil'></div></div></div>",
}


# A small count over a small count lands on exact halves, where the last bit of a float decides which
# way each engine rounds. Both sides settle the figure to nine decimals first, then round halves up.
def fmt(e: str, pattern: str = "0") -> str:
    return plain_fmt(e if "y" in pattern else f"ROUND({e}, 9)", pattern)


def rounded(x: float, places: int = 0) -> str:
    n = Decimal(str(round(float(x), 9))).quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP)
    return str(abs(n) if n == 0 else n)


def card(name: str, measure: str, kind: str, good: str = "up", at: bool = False) -> dict:
    """kind: count, money, cents, share (one decimal), rate (two decimals), number (one decimal).
    good: which way is good news - up, down, or none for a figure that is neither.
    at: a figure read at the end of the period, such as headcount, rather than over it."""
    assert kind in {"count", "money", "cents", "share", "rate", "number"} and good in {"up", "down", "none"}
    return dict(name=name, measure=measure, kind=kind, good=good, at=at)


def line_width(cards: list[dict], panel: int = 1392) -> int:
    return int((panel - 36 - 18 * (len(cards) - 1)) / len(cards)) - 2


def _show(v: str, kind: str, money: str) -> str:
    return {
        "count": fmt(v, "#,0"),
        "money": f'IF({v} >= 999500, "{money}" & {fmt(f"{v} / 1000000", "0.00")} & "m", '
                 f'IF({v} >= 9999.5, "{money}" & {fmt(f"{v} / 1000", "0")} & "k", "{money}" & {fmt(v, "#,0")}))',
        "cents": f'"{money}" & {fmt(v, "#,0.00")}',
        "share": f'{fmt(f"100 * {v}", "0.0")} & "%"',
        "rate": f'{fmt(f"100 * {v}", "0.00")} & "%"',
        "number": fmt(v, "0.0"),
    }[kind]


def show(v: float, kind: str, money: str) -> str:
    def comma(x, places=0):
        whole, _, part = rounded(x, places).partition(".")
        return f"{int(whole):,}" + ("." + part if part else "")
    if kind == "money":
        return money + (rounded(v / 1e6, 2) + "m" if v >= 999500 else rounded(v / 1e3) + "k" if v >= 9999.5 else comma(v))
    return {"count": lambda: comma(v), "cents": lambda: money + comma(v, 2), "share": lambda: rounded(100 * v, 1) + "%",
            "rate": lambda: rounded(100 * v, 2) + "%", "number": lambda: rounded(v, 1)}[kind]()


GAP = {"share": (100, 1), "rate": (100, 2), "number": (1, 1)}   # shown as a difference, not a percentage


def cards_dax(cards: list[dict], as_at: str, money: str = "$") -> str:
    """The measure. as_at is DAX for the last day in view."""
    w = line_width(cards)
    before, now = "'Date'[Date] >= EDATE(_from, -12), 'Date'[Date] < _from", "'Date'[Date] >= _from, 'Date'[Date] < _to"
    out = [f"""
VAR _asAt = {as_at}
VAR _to = EOMONTH(_asAt, 0) + 1
VAR _from = EDATE(_to, -12)
VAR _first = CALCULATE(MIN('Date'[Month Start]), REMOVEFILTERS('Date'))
VAR _short = _from < _first
VAR _pair = EDATE(_from, -12) >= _first
VAR _span =
    IF(_short, {fmt('_first', 'mmm yyyy')} & " to " & {fmt('_asAt', 'mmm yyyy')},
        IF(MONTH(_from) = 1, {fmt('_from', 'yyyy')}, "12 months to " & {fmt('_asAt', 'mmm yyyy')}))
VAR _earlier = IF(MONTH(_from) = 1, {fmt('_from - 1', 'yyyy')}, "the 12 months before")
VAR _key =
    "Orange: " & IF(_short || MONTH(_from) = 1, _span, "the " & _span) & ", by month. "
        & IF(_pair, "Grey: " & _earlier & ".", "No full year before it in the data to compare with.")"""]
    columns = ",\n            ".join(f'"@{i}", [{c["measure"]}]' for i, c in enumerate(cards, 1))
    for table, window, start in (("_now", now, "_from"), ("_before", before, "EDATE(_from, -12)")):
        out.append(f"""
VAR {table} =
    CALCULATETABLE(
        ADDCOLUMNS(
            VALUES('Date'[Month Start]),
            "@x", {fmt(f"4 + {w - 8} / 11 * DATEDIFF({start}, 'Date'[Month Start], MONTH)", "0.0")},
            {columns}
        ),
        REMOVEFILTERS('Date'),
        {window}
    )""")
    shown = []
    for i, c in enumerate(cards, 1):
        zero = " + 0" if c["kind"] in ("count", "money") else ""
        tone = {"up": ('"good"', '"bad"'), "down": ('"bad"', '"good"'), "none": ('"same"', '"same"')}[c["good"]]
        if c["kind"] in GAP:
            scale, places = GAP[c["kind"]]
            points = ' & " points"' if scale == 100 else ""
            move = f"ROUND({scale} * _v{i}, {places}) - ROUND({scale} * _b{i}, {places})"
            size = f'{fmt(f"ABS(_m{i})", "0." + "0" * places)}{points}'
        else:
            places = 1
            move = f"DIVIDE(100 * (_v{i} - _b{i}), _b{i})"
            size = f'IF(ABS(_m{i}) > 999, "over 999", {fmt(f"ABS(_m{i})", "0.0")}) & "%"'
        name = f'"{c["name"]}, {"end of " if c["at"] else ""}" & ' + (fmt("_asAt", "mmm yyyy") if c["at"] else "_span")
        def points_of(table):
            return (f"CONCATENATEX(FILTER({table}, NOT ISBLANK([@{i}]{zero})), [@x] & \",\" & "
                    f"{fmt(f'{BASE} - {BASE - TOP} * DIVIDE([@{i}], _h{i}, 0)', '0.0')}, \" \", 'Date'[Month Start], ASC)")
        out.append(f"""
VAR _v{i} = CALCULATE([{c['measure']}], REMOVEFILTERS('Date'), {now}){zero}
VAR _b{i} = IF(_pair, CALCULATE([{c['measure']}], REMOVEFILTERS('Date'), {before}))
VAR _h{i} = MAX(MAXX(_now, [@{i}]), IF(_pair, MAXX(_before, [@{i}])))
VAR _m{i} = {move}
VAR _t{i} =
    IF(ISBLANK(_v{i}) || ISBLANK(_b{i}) || _b{i} = 0 || ROUND(ABS(_m{i}), {places}) = 0, "same", IF(_m{i} > 0, {tone[0]}, {tone[1]}))
VAR _c{i} =
    SWITCH(
        TRUE(),
        NOT _pair, "<span>No year before to compare</span>",
        ISBLANK(_v{i}), "<span>Nothing recorded to measure</span>",
        ISBLANK(_b{i}) || _b{i} = 0, "<span>None the year before</span>",
        ROUND(ABS(_m{i}), {places}) = 0, "No change <span>from " & {_show(f'_b{i}', c['kind'], money)} & "</span>",
        IF(_m{i} > 0, "▲ ", "▼ ") & {size} & " <span>from " & {_show(f'_b{i}', c['kind'], money)} & "</span>"
    )""")
        shown.append(dax(T["card"].replace("{w}", str(w)), name=name,
                         value=f'IF(ISBLANK(_v{i}), "None", {_show(f"_v{i}", c["kind"], money)})',
                         tone=f"_t{i}", change=f"_c{i}", now=points_of("_now"),
                         before=f'IF(_pair, {points_of("_before")}, "")'))
    out.append("\nVAR _cards =\n    " + "\n    & ".join(shown))
    out.append(f"\nRETURN\n    IF(NOT ISBLANK(_asAt), {dax(T['panel'], cards='_cards', key='_key')})")
    return "".join(out)


def cards_html(cards: list[dict], as_at, first, value, money: str = "$") -> str:
    """The same text from pandas. as_at and first are Timestamps (last day in view, first month in
    the data); value(measure, start, end) is a figure over start <= date < end, or None."""
    import pandas as pd
    w, month, year = line_width(cards), pd.DateOffset(months=1), pd.DateOffset(years=1)
    to = as_at.to_period("M").to_timestamp() + month
    start = to - year
    short, pair, calendar = start < first, start - year >= first, start.month == 1
    span = (f"{first:%b %Y} to {as_at:%b %Y}" if short else f"{start:%Y}" if calendar else f"12 months to {as_at:%b %Y}")
    key = (f"Orange: {'' if short or calendar else 'the '}{span}, by month. "
           + (f"Grey: {start.year - 1 if calendar else 'the 12 months before'}." if pair
              else "No full year before it in the data to compare with."))

    def get(c, a, b):
        v = value(c["measure"], a, b)
        v = None if v is None or v != v else v
        return (v or 0) if c["kind"] in ("count", "money") else v

    out = []
    for c in cards:
        v, b = get(c, start, to), get(c, start - year, start) if pair else None
        months = {s: [(i, get(c, s + i * month, s + (i + 1) * month)) for i in range(12) if s + i * month >= first]
                  for s in ([start, start - year] if pair else [start])}
        high = max([y for m in months.values() for _, y in m if y is not None], default=0)
        line = {s: " ".join(f"{rounded(4 + (w - 8) / 11 * i, 1)},{rounded(BASE - (BASE - TOP) * (y / high if high else 0), 1)}"
                            for i, y in m if y is not None) for s, m in months.items()}
        tone, places = "same", GAP.get(c["kind"], (0, 1))[1]
        if not pair:
            change = "<span>No year before to compare</span>"
        elif v is None:
            change = "<span>Nothing recorded to measure</span>"
        elif not b:
            change = "<span>None the year before</span>"
        else:
            if c["kind"] in GAP:
                scale, _ = GAP[c["kind"]]
                move = float(rounded(scale * v, places)) - float(rounded(scale * b, places))
                size = rounded(abs(move), places) + (" points" if scale == 100 else "")
            else:
                move = 100 * (v - b) / b
                size = ("over 999" if abs(move) > 999 else rounded(abs(move), 1)) + "%"
            if float(rounded(abs(move), places)) == 0:
                change = f"No change <span>from {show(b, c['kind'], money)}</span>"
            else:
                change = f"{'▲' if move > 0 else '▼'} {size} <span>from {show(b, c['kind'], money)}</span>"
                tone = "same" if c["good"] == "none" else "good" if (move > 0) == (c["good"] == "up") else "bad"
        out.append(fill(T["card"], w=w, name=f"{c['name']}, " + (f"end of {as_at:%b %Y}" if c["at"] else span),
                        value="None" if v is None else show(v, c["kind"], money), tone=tone, change=change,
                        now=line[start], before=line.get(start - year, "")))
    return fill(T["panel"], cards="".join(out), key=key)


def titled(visuals: list[dict], names: dict[str, str]) -> list[dict]:
    """For the How to use page, which reads each chart's title: the HTML panels in names, written
    as charts with that title, because their real titles are inside the HTML."""
    return [{"name": v["name"], "position": v["position"], "visual": {"visualType": "columnChart", "visualContainerObjects": {
        "title": [{"properties": {"text": {"expr": {"Literal": {"Value": f"'{names[v['name']]}'"}}}}}]}}}
            if v["name"] in names else v for v in visuals]
