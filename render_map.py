"""Draw the Norfolk County District Court map from the two projected layers."""

from matplotlib import patheffects, rc_context
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.lines import Line2D


PAPER = "#faf9f5"
INK = "#192f36"
MUTED = "#465a60"
MUNICIPAL_EDGE = "#52636a"
COLORS = {
    "Brookline": "#c69fcf",
    "Dedham": "#85c4b1",
    "Milford": "#e5b955",
    "Quincy": "#8ebcde",
    "Stoughton": "#e79b8b",
    "Wrentham": "#b9c88f",
}


def _anchor(geom):
    """Keep label leaders on the mainland portion of an island municipality."""
    mainland = max(geom.geoms, key=lambda p: p.area) if geom.geom_type == "MultiPolygon" else geom
    center = mainland.centroid
    return center if mainland.contains(center) else mainland.representative_point()


def _leader(ax, point, vertices):
    coords = [(point.x, point.y), *vertices]
    x, y = zip(*coords)
    ax.plot(x, y, color=INK, linewidth=0.85, zorder=5, solid_capstyle="round")
    ax.plot(point.x, point.y, "o", color=INK, markeredgecolor=PAPER,
            markeredgewidth=0.9, markersize=4.4, zorder=6)


def _court_label(ax, x, y, name, detail, align="center"):
    title = ax.annotate(name, (x, y), xytext=(0, 3), textcoords="offset points",
                        ha=align, va="bottom", color=INK, size=15, weight="bold",
                        linespacing=1.15, zorder=7)
    sub = ax.annotate(detail, (x, y), xytext=(0, -1.5), textcoords="offset points",
                      ha=align, va="top", color=INK, size=9.8, linespacing=1.35,
                      zorder=7)
    # Match the label halo to its fill so internal boundaries do not cross the text.
    halo = COLORS[name] if align == "center" and name in COLORS else PAPER
    for text in (title, sub):
        text.set_path_effects([patheffects.withStroke(linewidth=2.8, foreground=halo)])


def render_map(towns, areas, output_path):
    """Save a PNG. Both GeoDataFrames must use Massachusetts Mainland metres."""
    if any(frame.crs is None or frame.crs.to_epsg() != 26986 for frame in (towns, areas)):
        raise ValueError("Map input must use EPSG:26986 (Massachusetts Mainland, metres)")

    town_index = towns.set_index(towns["town"].str.casefold())
    court_index = areas.set_index(areas["court_name"].str.removesuffix(" District Court"))
    if set(court_index.index) != set(COLORS):
        raise ValueError("The map requires all six expected District Court records.")

    with rc_context({"font.family": "DejaVu Sans", "path.simplify": False}):
        fig = Figure(figsize=(13.2, 8.8), facecolor=PAPER)
        FigureCanvasAgg(fig)
        ax = fig.add_axes([0.04, 0.119, 0.92, 0.695], facecolor=PAPER)

        fills = [COLORS[name.removesuffix(" District Court")] for name in towns["court_name"]]
        towns.plot(ax=ax, color=fills, edgecolor="none", zorder=1, aspect="equal")
        towns.boundary.plot(ax=ax, color=MUNICIPAL_EDGE, linewidth=0.47, zorder=2)
        areas.boundary.plot(ax=ax, color=INK, linewidth=0.93, zorder=3)
        xmin, ymin, xmax, ymax = towns.total_bounds
        ax.set_xlim(xmin - 11200, xmax + 11200)
        ax.set_ylim(ymin - 2200, ymax + 2500)
        ax.set_aspect("equal", adjustable="box")
        ax.set_axis_off()

        fig.text(0.055, 0.938, "NORFOLK COUNTY, MASSACHUSETTS", color=MUTED, size=11,
                 weight="bold")
        fig.text(0.052, 0.877, "District Court service areas", family="DejaVu Serif",
                 size=33, color=INK)
        fig.text(0.055, 0.84,
                 f"Six courts serve the county’s {len(towns)} cities and towns.",
                 size=13, color=MUTED)

        # These anchors keep labels in broad interior areas, away from coastal islands.
        interiors = {
            "Dedham": ("westwood", -2500, 1200),
            "Quincy": ("braintree", -550, 550),
            "Stoughton": ("stoughton", -2600, 400),
            "Wrentham": ("norfolk", 0, -1500),
        }
        for court, (town, dx, dy) in interiors.items():
            point = _anchor(town_index.loc[town].geometry)
            count = int(court_index.loc[court, "mun_count"])
            _court_label(ax, point.x + dx, point.y + dy, court, f"{count} municipalities")

        # A leader ties each detached component to the relevant court.
        brookline = _anchor(town_index.loc["brookline"].geometry)
        bx, by = brookline.x - 4900, brookline.y + 2300
        _leader(ax, brookline, [(bx + 950, by), (bx + 260, by)])
        _court_label(ax, bx, by, "Brookline", "1 municipality", align="right")

        cohasset = _anchor(town_index.loc["cohasset"].geometry)
        cx, cy = cohasset.x - 600, cohasset.y - 6000
        _leader(ax, cohasset, [(cx, cy + 1600)])
        _court_label(ax, cx, cy, "Cohasset", "Quincy District Court")

        bellingham = _anchor(town_index.loc["bellingham"].geometry)
        mx, my = xmin - 9000, bellingham.y + 13700
        _leader(ax, bellingham, [(mx + 3600, bellingham.y + 4800), (mx + 3600, my - 3200)])
        _court_label(ax, mx, my, "Milford", "Bellingham is Milford’s only\n"
                    "Norfolk County municipality.", align="left")

        # Draw the scale in the data CRS so its endpoints are exactly five miles apart.
        sx, sy = xmax - 10100, ymin + 550
        half = 4023.36
        ax.plot([sx, sx + half], [sy, sy], color=INK, linewidth=2.5,
                solid_capstyle="butt", zorder=4)
        ax.plot([sx + half, sx + 2 * half], [sy, sy], color="#9ca8a7",
                linewidth=2.5, solid_capstyle="butt", zorder=4)
        for x, label in ((sx, "0"), (sx + 2 * half, "5 mi")):
            ax.annotate(label, (x, sy), xytext=(0, 5), textcoords="offset points",
                        ha="center", size=9.5, color=MUTED)

        fig.add_artist(Line2D([0.055, 0.945], [0.103, 0.103], color="#c5cbc7",
                              linewidth=0.7, transform=fig.transFigure))
        key_y = 0.076
        for x, width, color, label in (
            (0.055, 1.4, INK, "Court service area"),
            (0.253, 0.5, MUNICIPAL_EDGE, "Municipal boundary"),
        ):
            fig.add_artist(Line2D([x, x + 0.024], [key_y, key_y], color=color,
                                  linewidth=width, transform=fig.transFigure))
            fig.text(x + 0.031, key_y, label, va="center", color=MUTED, size=10)
        fig.text(0.055, 0.037,
                 "Derived from MassGIS municipal boundaries and Massachusetts Trial Court service lists.",
                 color=MUTED, size=9.7)
        if "verif_date" in areas.columns:
            date = str(areas["verif_date"].iloc[0]).split(" ")[0]
            fig.text(0.945, 0.037, f"Assignments verified {date}", ha="right",
                     color=MUTED, size=9.7)

        fig.savefig(output_path, dpi=200, facecolor=PAPER, metadata={
            "Title": "District Court service areas in Norfolk County, Massachusetts",
            "Description": ("Six courts serve 28 municipalities. Brookline has its own court. "
                            "Quincy serves detached Cohasset. Milford serves Bellingham."),
        })
        fig.clear()
