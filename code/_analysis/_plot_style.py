"""
FCC Week 2026 — shared plot style for analysis notebooks.

Usage (first imports cell of each notebook):
    import _plot_style
    _plot_style.setup()
"""
import matplotlib.pyplot as plt
import matplotlib as mpl

# ── Colors (aligned with beamer accent / accent2 theme) ──────────────────────
CRANBERRY = '#e64173'   # warm red  — primary accent
TEAL      = '#107895'   # teal blue — secondary accent
ZINC      = '#66748e'   # slate     — tertiary
KELLY     = '#4caf50'   # green
ALICE     = '#4db6e4'   # light blue
PURPLE    = '#7b52ab'   # purple
GRAY      = '#aaaaaa'   # neutral gray

PALETTE = [CRANBERRY, TEAL, ZINC, KELLY, ALICE, PURPLE, GRAY]

# ── Figure sizes: calibrated for a 60–65 % column in a 16:9 beamer slide ─────
FIG_HALF   = (6.5, 4.0)    # single panel — half slide
FIG_TALL   = (6.5, 5.0)    # taller single panel (tune footprint etc.)
FIG_SQUARE = (5.0, 4.5)    # square / phase-space
FIG_WIDE   = (10.0, 4.0)   # 1×2 panels
FIG_GRID22 = (10.0, 6.5)   # 2×2 grid
FIG_GRID13 = (10.0, 3.5)   # 1×3 row

DPI_SCREEN = 100
DPI_SAVE   = 300


def setup():
    """Apply global rcParams for presentation-quality plots."""
    plt.rcParams.update({
        'font.family':       'sans-serif',
        'font.size':         14,
        'axes.labelsize':    16,
        'axes.titlesize':    13,
        'legend.fontsize':   12,
        'xtick.labelsize':   14,
        'ytick.labelsize':   14,
        'xtick.direction':   'in',
        'ytick.direction':   'in',
        'xtick.major.size':  5,
        'ytick.major.size':  5,
        'xtick.minor.size':  3,
        'ytick.minor.size':  3,
        'axes.spines.right': False,
        'axes.spines.top':   False,
        'axes.prop_cycle':   mpl.cycler('color', PALETTE),
        'figure.dpi':        DPI_SCREEN,
        'savefig.dpi':       DPI_SAVE,
        'savefig.bbox':      'tight',
        'lines.linewidth':   1.5,
    })


def style_ax(ax):
    """Ensure spine/tick style on a given axes (safe to call redundantly)."""
    ax.spines['right'].set_visible(False)
    ax.spines['top'].set_visible(False)
    ax.tick_params(axis='x', which='both', direction='in', labelsize=14)
    ax.tick_params(axis='y', which='both', direction='in', labelsize=14)


def save(path, **kwargs):
    """Convenience wrapper: save at DPI_SAVE with tight layout."""
    plt.savefig(path, dpi=DPI_SAVE, bbox_inches='tight', **kwargs)
