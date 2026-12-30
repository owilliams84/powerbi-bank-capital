"""Page 06, The Average in Motion - the report half. Called from build_report.py.

Page 01's point, shown as movement by the HTML Content Secure visual from AppSource: the same banks
counted once each, then weighted by the risk they carry. Page 01 stays as it is: its table sorts and
exports, and needs no installed visual.
"""

from __future__ import annotations

from average_model import ENTITY, METHOD
from average_templates import CSS, RISK
from milestone_html import html
from milestone_pbir import MUTED, button_slicer, page, textbox

PAGE_NAME = "pgInMotion"
REF = "06 / THE AVERAGE IN MOTION"
EMPTY = "No banks reported in this quarter."

VISUALS = ["The average of banks beside the sector's ratio, in a sentence",
           "Every bank by capital ratio, in motion",
           "Sector ratio by size of bank",
           "The banks that stretch the average",
           "Both ratios over twelve quarters"]


def build(masthead, slicer) -> tuple[dict, list[dict]]:
    """masthead and slicer are build_report's own, so the page matches the others."""
    # No title or standfirst: the headline measure is both.
    v = [n for n in masthead("Motion", "", "", REF) if n["name"] not in ("vTitleMotion", "vStandMotion")]

    def panel(name, x, y, w, h, z, measure, alt, card=True):
        return html(name, x, y, w, h, z, ENTITY, measure, CSS, alt, EMPTY, card)

    v += [
        panel("vHeadMotion", 24, 72, 1200, 82, 100, "Average Headline HTML",
              "Headline: the average of the banks' capital ratios, the sector's own ratio and why they differ", card=False),
        slicer("vQuarterMotion", 1240, 70, 176, 84, 200, "Period", "Quarter", "QUARTER"),
        panel("vBanksMotion", 24, 164, 1392, 476, 300, "Average Banks HTML",
              "A circle for every bank along a line of capital ratios. The circles change from one size to the size of the risk "
              "each bank carries, and the average moves from the average of banks to the sector's ratio"),
        button_slicer("vMethodMotion", 1032, 172, 372, 44, 400, METHOD, "Method", RISK, 2),
        panel("vSizesMotion", 24, 656, 454, 196, 310, "Average Sizes HTML", "Capital ratio by size of bank"),
        panel("vHighMotion", 493, 656, 454, 196, 320, "Average High HTML",
              "The banks with the highest ratios, and the average without them"),
        panel("vTrendMotion", 962, 656, 454, 196, 330, "Average Trend HTML",
              "The average of banks and the sector ratio by quarter, for the banks present throughout"),
        textbox("vFootMotion", 18, 858, 1398, 28, 410, [[{
            "text": "Source: European Banking Authority, EU-wide transparency exercises 2023 to 2025. Every ratio is recalculated "
                    "from reported capital and risk-weighted assets.", "size": 9, "color": MUTED}]]),
    ]
    return page(PAGE_NAME, "The average in motion"), v
