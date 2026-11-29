"""Design tokens - the single place where colours, fonts and series names are defined.

Direction: a neo-broker style app. A light canvas, white cards with soft corners, large
tabular figures and one accent. The colours are the ones of the group's prospectus and
notebook (theme 'Graphite Cobalt'), so that a chart in the app reads like the same chart
in the prospectus: cobalt is always the strategy.
"""

# Series names (the column names of R in the notebook / strategy.run_backtest)
STRATEGY = "Strategy (net)"
GROSS = "Strategy (gross)"
EQUAL_WEIGHT = "Equal-weight 20%"
SPY = "SPY"
BASELINE = "Prospectus"                   # the strategy with the prospectus inputs, for comparison

# Notebook palette (cell 'Chart style')
GRAPHITE = "#262A2F"
COBALT = "#2152C9"
COBALT_LIGHT = "#8FA9E6"
GRAPHITE_LIGHT = "#3A3F45"
GREY = "#B3BAC1"
SLATE = "#59626B"
RULE = "#E0E4E8"
CASH = "#E6E9ED"

# Surfaces and ink
CANVAS = "#F4F5F8"       # page background
SURFACE = "#FFFFFF"      # cards
INK = GRAPHITE           # primary text
INK_SOFT = SLATE         # secondary text
INK_FAINT = "#8A929B"    # tertiary text, large or decorative only
LINE = RULE              # hairlines and card borders
ACCENT = COBALT
ACCENT_SOFT = "#EAF0FD"  # light wash of the accent
ACCENT_DARK = "#173C96"

# Meaning colours (never used for series)
POSITIVE = "#0B7A55"
POSITIVE_SOFT = "#E3F6EE"
NEGATIVE = "#C13338"
NEGATIVE_SOFT = "#FDECEC"
BASELINE_COLOR = "#E08A00"   # the dashed comparison line: must not look like a series of the notebook

# Series colours, as in the notebook (COLORS)
SERIES_COLORS = {
    STRATEGY: COBALT,
    GROSS: COBALT_LIGHT,
    EQUAL_WEIGHT: GREY,
    SPY: GRAPHITE_LIGHT,
    BASELINE: BASELINE_COLOR,
}
# Asset colours, as in the notebook (ASSET_COLORS)
ASSET_COLORS = {"SPY": "#262A2F", "EFA": "#2152C9", "IEF": "#8FA9E6",
                "VNQ": "#7D8790", "DBC": "#5E8C8A", "Cash": "#E6E9ED"}

# Typography (loaded from Google Fonts by ui.theme)
FONT_BODY = "'Inter', -apple-system, 'Segoe UI', Roboto, sans-serif"
FONT_MONO = "'JetBrains Mono', ui-monospace, 'SF Mono', Consolas, monospace"

RADIUS = "18px"
SHADOW = "0 1px 2px rgba(38, 42, 47, 0.04), 0 8px 24px rgba(38, 42, 47, 0.05)"
