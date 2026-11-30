"""Shared figure style: thin marks, recessive axes, text in neutral inks, fixed colours."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e6e6e6"
BLUE = "#257de0"
BLUE_LIGHT = "#93bff2"
ORANGE = "#f47230"
AQUA = "#00b894"
CONTEXT_GRAY = "#c8c8c8"      # lines shown for context only
CATEGORICAL = [BLUE, ORANGE, AQUA]


def style_axis(ax):
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)
    for side in ["left", "bottom"]:
        ax.spines[side].set_color(TEXT_2)
    ax.tick_params(colors=TEXT_2, labelsize=9)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def new_figure(width=9, height=5):
    fig, ax = plt.subplots(figsize=(width, height), dpi=150)
    style_axis(ax)
    return fig, ax


def finish(fig, ax, title, subtitle, xlabel, ylabel, path, source=None):
    ax.set_xlabel(xlabel, color=TEXT_2, fontsize=9)
    ax.set_ylabel(ylabel, color=TEXT_2, fontsize=9)
    fig.text(0.01, 0.97, title, fontsize=13, color=TEXT, weight="bold", va="top")
    fig.text(0.01, 0.91, subtitle, fontsize=9.5, color=TEXT_2, va="top")
    fig.text(0.01, 0.01, source or "Data: Energy-Charts.info (Fraunhofer ISE), Bundesnetzagentur | SMARD.de",
             fontsize=7, color=TEXT_2)
    fig.tight_layout(rect=(0, 0.03, 1, 0.86))
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)
