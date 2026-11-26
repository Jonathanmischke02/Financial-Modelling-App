"""Design tokens - the single place where colours, fonts and series names are defined.

Direction: an institutional fund factsheet / printed prospectus. Warm paper, dark ink,
hairline rules, a serif display face, tabular numerals, and one accent colour that
always means "the trend strategy".
"""

# Series names (must match the column names produced by strategy.run_backtest)
STRATEGY = "Trend strategy"
GROSS = "Trend strategy (gross)"
EQUAL_WEIGHT = "Equal weight 5 assets"
SPY = "SPY"
CHART_SERIES = [STRATEGY, EQUAL_WEIGHT, SPY]

# Surfaces and ink
PAPER = "#faf8f3"        # page background
SURFACE = "#ffffff"      # cards, table background
SIDEBAR = "#f1ede4"      # sidebar background
INK = "#17202b"          # primary text
INK_SOFT = "#5a6270"     # secondary text
INK_FAINT = "#8b919c"    # decorative / large text only (3.0:1 on PAPER)
RULE = "#e3ddd0"         # hairlines, card borders
GRID = "#ece7dc"         # chart gridlines

# Series colours. Validated as a set on PAPER for colour-vision deficiencies
# (all-pairs CVD dE >= 8, normal-vision dE >= 15, contrast >= 3:1). Do not change
# one without re-validating all three.
ACCENT = "#00896f"       # the trend strategy; also the UI accent
SERIES_COLORS = {
    STRATEGY: ACCENT,
    EQUAL_WEIGHT: "#d1491a",
    SPY: "#7c83c9",
}
ACCENT_TINT = "#e3f1ec"  # light wash of the accent for highlights
ACCENT_TEXT = "#066c5c"  # accent for small text (>= 4.5:1 on PAPER and on ACCENT_TINT)

# Meaning colours (never used for series)
POSITIVE = "#1a7f4b"
NEGATIVE = "#b3261e"

# Typography (loaded from Google Fonts by ui.theme)
FONT_DISPLAY = "'Newsreader', Georgia, 'Times New Roman', serif"
FONT_BODY = "'IBM Plex Sans', -apple-system, 'Segoe UI', sans-serif"
FONT_MONO = "'IBM Plex Mono', ui-monospace, 'SF Mono', Consolas, monospace"
