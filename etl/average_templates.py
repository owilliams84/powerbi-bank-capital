"""The HTML and CSS behind page 06, The Average in Motion. See etl/milestone_html.py for how it is used.

Every bank is a circle on a line of capital ratios. The page draws two pictures of the same banks,
"equal" (every circle the same size) and "risk" (area in proportion to risk-weighted assets), and
whichever is chosen starts from the other one. A bank never moves sideways: its ratio is its ratio.

Each circle carries three numbers: e and k, its height in the two pictures (px from the middle line,
from etl/average_layout.py), and r, its radius in the risk picture.
"""

from __future__ import annotations

from milestone_html import BASE_CSS, STILL, rounded

LEFT, WIDTH, LOW, SPAN = 60, 1240, 0.10, 0.35     # the axis: 10% at 60px, 45% at 1300px
TOP_RATIO = 0.45                                  # banks above this are listed, not drawn
MIDDLE, SMALL, LARGE, LEAST = 268, 7, 28, 2       # px: middle line, equal radius, largest, smallest
RISK, EQUAL = "Weight by risk", "Count each bank once"

# Names short enough to sit inside their circles, and for the banks listed below the chart.
SHORT = {
    "BNP Paribas": "BNP Paribas",
    "Groupe Crédit Agricole": "Crédit Agricole",
    "Banco Bilbao Vizcaya Argentaria, S.A.": "BBVA",
    "ING Groep N.V.": "ING",
}
LISTED = {
    "Kommuninvest - Grupp": "Kommuninvest",
    "Kuntarahoitus Oyj": "MuniFin",
    "THE BANK OF NEW YORK MELLON": "BNY Mellon Europe",
}

_MOVE = "1.5s cubic-bezier(.4,0,.2,1) 1.6s backwards"
CSS = BASE_CSS + f"""
.b {{ position: absolute; display: flex; align-items: center; justify-content: center; text-align: center; overflow: hidden; border-radius: 50%; background: #8E8E93; color: #FFFFFF; font-size: 11px; line-height: 1.1; font-weight: 600; font-style: normal; }}
.big {{ background: #000000; }}
.risk .b {{ width: calc(var(--r) * 2px); height: calc(var(--r) * 2px); margin: calc(var(--r) * -1px); top: calc({MIDDLE}px + var(--k) * 1px); animation: weigh {_MOVE}; }}
.equal .b {{ width: {2 * SMALL}px; height: {2 * SMALL}px; margin: -{SMALL}px; top: calc({MIDDLE}px + var(--e) * 1px); font-size: 0; animation: level {_MOVE}; }}
@keyframes weigh {{ from {{ transform: translateY(calc((var(--e) - var(--k)) * 1px)) scale(calc({SMALL} / var(--r))); }} }}
@keyframes level {{ from {{ transform: translateY(calc((var(--k) - var(--e)) * 1px)) scale(calc(var(--r) / {SMALL})); }} }}
@keyframes slide {{ from {{ transform: translateX(calc(var(--d) * 1px)); }} }}
@keyframes show {{ from {{ opacity: 0; }} }}
.base {{ position: absolute; left: 18px; right: 18px; top: 428px; height: 1px; background: #C7C7CC; }}
.tick {{ position: absolute; top: 434px; width: 60px; margin-left: -30px; text-align: center; font-size: 13px; color: #636366; }}
.was {{ position: absolute; top: 118px; height: 310px; border-left: 2px dashed #8E8E93; padding-left: 8px; white-space: nowrap; font-size: 13px; line-height: 16px; color: #636366; }}
.was span {{ position: relative; top: -4px; }}
.now {{ position: absolute; top: 74px; height: 354px; width: 3px; background: #FF6A00; animation: slide {_MOVE}; }}
.now div {{ position: absolute; left: 12px; top: 0; display: flex; gap: 8px; white-space: nowrap; font-size: 13px; line-height: 16px; animation: show .4s 1.6s backwards; }}
.now b {{ font-size: 28px; line-height: 32px; font-weight: 600; color: #000000; }}
.off {{ position: absolute; right: 18px; top: 372px; width: 230px; font-size: 13px; line-height: 1.4; text-align: right; color: #636366; }}
.size .row div {{ width: 130px; }} .size .row b {{ width: 56px; }} .size .row i {{ background: #8E8E93; }} .size .row .s1 {{ background: #000000; }}
.high .row div {{ width: 140px; }} .high .row b {{ width: 52px; }} .high .row i {{ background: #FF6A00; }}
svg {{ display: block; }} polyline {{ fill: none; stroke-width: 2.5; }} text {{ font-size: 12px; fill: #636366; }}
.av {{ stroke: #FF6A00; }} .se {{ stroke: #000000; }} .avn {{ font-size: 13px; font-weight: 600; fill: #8A2E08; }} .sen {{ font-size: 13px; font-weight: 600; fill: #000000; }}
""" + STILL

TICKS = "".join(f"<div class='tick' style='left:{rounded(LEFT + (t / 100 - LOW) / SPAN * WIDTH)}px'>{t}%</div>"
                for t in range(10, 50, 5))

T = {
    "headline": "<h1>{title}</h1><p class='sub'>{sub}</p>",
    "banks": ("<div class='panel'><h2>{n} banks by capital ratio</h2><p class='note'>CET1 capital as a share of "
              "risk-weighted assets, {quarter}. Black: the {big} banks with over €500bn of assets. {area}"
              "Hover for names.</p></div><div class='{view}'><div class='base'></div>" + TICKS + "{circles}</div>"
              "<div class='was' style='left:{other}px'><span>{otherratio} {otherwords}</span></div>"
              "<div class='now' style='left:{here}px;--d:{shift}'><div><b>{ratio}</b><span>{words}<br>counts the same</span></div></div>"
              "<p class='off'>{off}</p>"),
    "bank": "<i class='b{big}' style='left:{x}px;--e:{e};--k:{k};--r:{r}' title='{tip}'>{name}</i>",
    "sizes": ("<div class='panel size'><h2>{title}</h2><p class='note'>Ratio by assets. The top group holds {share} "
              "of the risk.</p>{rows}</div>"),
    "size": "<div class='row'><div>{band}</div><span><i class='s{sort}' style='width:{w}%'></i></span><b>{ratio}</b></div>",
    "high": ("<div class='panel high'><h2>{n} banks stretch the average</h2><p class='note'>Leave them out and it drops "
             "from {all} to {rest}</p>{rows}</div>"),
    "highrow": "<div class='row'><div>{name}</div><span><i style='width:{w}%'></i></span><b>{ratio}</b></div>",
    "trend": ("<div class='panel'><h2>The gap has never closed</h2><p class='note'>{n} banks present throughout, {first} to "
              "{last}</p><svg width='420' height='112' viewBox='0 0 420 112' role='img' aria-label='Average of banks {a0} to "
              "{a1}, sector {s0} to {s1}'><polyline class='av' points='{avline}'></polyline><polyline class='se' "
              "points='{seline}'></polyline><text class='avn' x='352' y='{ay}'>{a1}</text><text x='352' y='{ay2}'>average</text>"
              "<text class='sen' x='352' y='{sy}'>{s1}</text><text x='352' y='{sy2}'>sector</text></svg></div>"),
    "empty": "<div class='panel'><p class='note'>No banks reported in this quarter.</p></div>",
}
