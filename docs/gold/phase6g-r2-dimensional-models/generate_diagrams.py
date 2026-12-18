from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle


OUT = Path(__file__).resolve().parent
FACT_HEADER = "#0B4F5C"
FACT_BODY = "#DCEEF1"
DIM_HEADER = "#8FA8B8"
DIM_BODY = "#F1F4F6"
LINE = "#59636E"
TEXT = "#17202A"
WHITE = "#FFFFFF"
MUTED = "#4B5563"


def setup(figsize, title):
    fig, ax = plt.subplots(figsize=figsize)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    fig.patch.set_facecolor(WHITE)
    ax.set_facecolor(WHITE)
    ax.text(0.5, 0.976, title, ha="center", va="top",
            fontsize=15, fontweight="bold", color=TEXT)
    return fig, ax


def table(ax, x, y, w, h, title, attrs, kind="fact", title_size=8, attr_size=6):
    header_h = min(0.042, h * 0.22)
    header = FACT_HEADER if kind == "fact" else DIM_HEADER
    body = FACT_BODY if kind == "fact" else DIM_BODY
    ax.add_patch(FancyBboxPatch((x, y), w, h,
                                boxstyle="round,pad=0.003,rounding_size=0.006",
                                facecolor=body, edgecolor="#455A64", linewidth=0.9))
    ax.add_patch(Rectangle((x, y + h - header_h), w, header_h,
                           facecolor=header, edgecolor="#455A64", linewidth=0.9))
    ax.text(x + 0.011, y + h - header_h / 2, title, ha="left", va="center",
            fontsize=title_size, fontweight="bold", color=WHITE)
    ax.text(x + 0.011, y + h - header_h - 0.010, "\n".join(attrs),
            ha="left", va="top", fontsize=attr_size, family="monospace",
            color=TEXT, linespacing=1.16)


def orthogonal(ax, p1, p2, a1="", a2="", dashed=False, route="mid"):
    x1, y1 = p1
    x2, y2 = p2
    if route == "mid":
        xm = (x1 + x2) / 2
        pts = [(x1, y1), (xm, y1), (xm, y2), (x2, y2)]
    else:
        ym = (y1 + y2) / 2
        pts = [(x1, y1), (x1, ym), (x2, ym), (x2, y2)]
    xs, ys = zip(*pts)
    ax.plot(xs, ys, color=LINE, linewidth=1.1,
            linestyle="-" if not dashed else (0, (5, 4)))
    for text, px, py, ha in [(a1, x1, y1, "left"), (a2, x2, y2, "left")]:
        if text:
            ax.text(px + (0.006 if text != a2 or x2 >= x1 else -0.006),
                    py + 0.012, text, fontsize=6.2, ha=ha, va="bottom",
                    color=MUTED, bbox=dict(facecolor=WHITE, edgecolor="none", pad=0.25))


def legend(ax, y=0.025):
    ax.add_patch(FancyBboxPatch((0.025, y), 0.032, 0.018,
                                boxstyle="round,pad=0.003",
                                facecolor=FACT_HEADER, edgecolor="#455A64"))
    ax.text(0.064, y + 0.009, "Fact", fontsize=7.2, va="center")
    ax.add_patch(FancyBboxPatch((0.105, y), 0.032, 0.018,
                                boxstyle="round,pad=0.003",
                                facecolor=DIM_HEADER, edgecolor="#455A64"))
    ax.text(0.144, y + 0.009, "Dimension", fontsize=7.2, va="center")
    ax.plot([0.205, 0.235], [y + 0.009, y + 0.009], color=LINE, linewidth=1.2)
    ax.text(0.241, y + 0.009, "solid: validated logical relationship",
            fontsize=7.2, va="center")
    ax.plot([0.45, 0.48], [y + 0.009, y + 0.009], color=LINE,
            linewidth=1.2, linestyle=(0, (5, 4)))
    ax.text(0.486, y + 0.009, "dashed: conceptual relationship",
            fontsize=7.2, va="center")


def save(fig, stem):
    fig.savefig(OUT / f"{stem}.svg", bbox_inches="tight")
    fig.savefig(OUT / f"{stem}.pdf", bbox_inches="tight")
    fig.savefig(OUT / f"{stem}.png", dpi=300, bbox_inches="tight")


# Figure 1
fig, ax = setup((16, 10), "Gold R2 Dimensional Model Overview")
panels = [(0.025, 0.535, "Natality"), (0.515, 0.535, "Country Health"),
          (0.025, 0.105, "Infant Mortality"), (0.515, 0.105, "TPEHG")]
for x, y, name in panels:
    ax.add_patch(FancyBboxPatch((x, y), 0.46, 0.35,
                                boxstyle="round,pad=0.008,rounding_size=0.012",
                                facecolor="#FAFBFC", edgecolor="#CBD5E1"))
    ax.text(x + 0.018, y + 0.321, name, fontsize=10.5, fontweight="bold", color=TEXT)

# Natality: 2 dimensions + 1 fact
table(ax, 0.045, 0.695, 0.19, 0.105, "dim_birth_month",
      ["PK (publication_id, birth_month_key)", "birth_year; birth_month"], "dim", 7.2, 5.7)
table(ax, 0.275, 0.695, 0.19, 0.105, "dim_mother_education",
      ["PK (publication_id, education_key)", "data_year; code; status"], "dim", 7.2, 5.7)
table(ax, 0.160, 0.560, 0.19, 0.105, "fact_birth_outcome",
      ["Grain: one birth record", "14,681,046 rows"], "fact", 7.2, 5.7)
orthogonal(ax, (0.140, 0.695), (0.210, 0.665), "1", "0..N")
orthogonal(ax, (0.370, 0.695), (0.300, 0.665), "1", "0..N")

# Country Health
table(ax, 0.535, 0.695, 0.19, 0.105, "dim_country_area",
      ["PK country_area_key"], "dim", 7.2, 5.7)
table(ax, 0.765, 0.695, 0.19, 0.105, "dim_health_indicator",
      ["PK health_indicator_key"], "dim", 7.2, 5.7)
table(ax, 0.650, 0.560, 0.19, 0.105, "fact_country_indicator",
      ["Grain: source × area × year", "232,973 rows"], "fact", 7.2, 5.7)
orthogonal(ax, (0.630, 0.695), (0.700, 0.665), "1", "0..N")
orthogonal(ax, (0.860, 0.695), (0.790, 0.665), "1", "0..N")

# Infant Mortality
table(ax, 0.045, 0.265, 0.19, 0.105, "dim_death_age_group",
      ["PK death_age_group_key"], "dim", 7.2, 5.7)
table(ax, 0.275, 0.265, 0.19, 0.105, "dim_infant_cause_group",
      ["PK infant_cause_group_key"], "dim", 7.2, 5.7)
table(ax, 0.160, 0.130, 0.19, 0.105, "fact_infant_death",
      ["Grain: linked death record", "40,115 rows"], "fact", 7.2, 5.7)
orthogonal(ax, (0.140, 0.265), (0.210, 0.235), "1", "0..N")
orthogonal(ax, (0.370, 0.265), (0.300, 0.235), "1", "0..N")

# TPEHG
table(ax, 0.535, 0.265, 0.19, 0.105, "fact_signal_record",
      ["Grain: recording", "300 rows"], "fact", 7.2, 5.7)
table(ax, 0.765, 0.265, 0.19, 0.105, "fact_signal_sample",
      ["Grain: recording × sec × channel", "63,444 frame rows"], "fact", 7.2, 5.7)
table(ax, 0.650, 0.130, 0.19, 0.105, "dim_signal_channel",
      ["PK channel_key", "12 channels"], "dim", 7.2, 5.7)
orthogonal(ax, (0.725, 0.265), (0.765, 0.317), "0..N", "1")
orthogonal(ax, (0.745, 0.130), (0.800, 0.265), "1", "0..N")
legend(ax)
save(fig, "figure-1-gold-overview")
plt.close(fig)


# Figure 2
fig, ax = setup((14, 8.5), "Natality Logical Star-like Dimensional Model")
table(ax, 0.055, 0.575, 0.30, 0.235, "dim_birth_month",
      ["PK (publication_id, birth_month_key)",
       "birth_year  INT",
       "birth_month INT",
       "birth_quarter INT",
       "Rows: 48"], "dim", 9, 7)
table(ax, 0.645, 0.575, 0.30, 0.235, "dim_mother_education",
      ["PK (publication_id, education_key)",
       "data_year; education_code",
       "education_status; is_education_eligible",
       "label_en; label_vi",
       "Rows: 40"], "dim", 9, 7)
table(ax, 0.35, 0.245, 0.30, 0.245, "fact_birth_outcome",
      ["Grain: one NCHS birth record",
       "logical scope: publication_id + data_year + record_key",
       "JK birth_month_key",
       "JK education_key",
       "selected: gestational age/PTB; birth weight/LBW",
       "Rows: 14,681,046"], "fact", 9, 6.8)
orthogonal(ax, (0.355, 0.575), (0.430, 0.490), "1", "0..N")
orthogonal(ax, (0.645, 0.575), (0.570, 0.490), "1", "0..N")
ax.text(0.5, 0.105,
        "Natality joins are validated by Gold acceptance coverage checks; no physical FK constraints are evidenced.",
        ha="center", fontsize=8.5, color=MUTED)
save(fig, "figure-2-natality")
plt.close(fig)


# Figure 3
fig, ax = setup((14, 8.5), "Country Health Logical Star-like Dimensional Model")
table(ax, 0.055, 0.575, 0.30, 0.235, "dim_country_area",
      ["PK country_area_key",
       "area_type; area_code; area_name",
       "country_iso3; region attributes",
       "is_aggregate_area",
       "Rows: 503"], "dim", 9, 7)
table(ax, 0.645, 0.575, 0.30, 0.235, "dim_health_indicator",
      ["PK health_indicator_key",
       "source_system; source_indicator_code",
       "indicator_code/name; unit",
       "analytical_domain",
       "Rows: 26"], "dim", 9, 7)
table(ax, 0.35, 0.245, 0.30, 0.245, "fact_country_indicator",
      ["Grain: source series × source area × year",
       "PK indicator_key",
       "JK country_area_key; health_indicator_key",
       "indicator_value; status; low/high; unit",
       "Rows: 232,973"], "fact", 9, 6.8)
orthogonal(ax, (0.355, 0.575), (0.430, 0.490), "1", "0..N")
orthogonal(ax, (0.645, 0.575), (0.570, 0.490), "1", "0..N")
ax.text(0.5, 0.105,
        "The one-fact model is star-like, not a fact constellation; cardinalities are logical, not physical constraints.",
        ha="center", fontsize=8.5, color=MUTED)
save(fig, "figure-3-country-health")
plt.close(fig)


# Figure 4
fig, ax = setup((14, 8.5), "Infant Mortality Logical Star-like Dimensional Model")
table(ax, 0.055, 0.575, 0.30, 0.235, "dim_death_age_group",
      ["PK death_age_group_key",
       "death_age_group",
       "early / late neonatal; postneonatal; unknown",
       "Rows: 4"], "dim", 9, 7)
table(ax, 0.645, 0.575, 0.30, 0.235, "dim_infant_cause_group",
      ["PK infant_cause_group_key",
       "cause_recode_130",
       "label_status",
       "Rows: 120"], "dim", 9, 7)
table(ax, 0.35, 0.245, 0.30, 0.245, "fact_infant_death",
      ["Grain: one linked infant-death record",
       "PK record_key",
       "JK death_age_group_key; infant_cause_group_key",
       "observed_death_count; weighted estimate",
       "Rows: 40,115"], "fact", 9, 6.8)
orthogonal(ax, (0.355, 0.575), (0.430, 0.490), "1", "0..N")
orthogonal(ax, (0.645, 0.575), (0.570, 0.490), "1", "0..N")
ax.text(0.5, 0.105,
        "Dimension joins are validated by dbt relationship tests; no physical FK constraints are evidenced.",
        ha="center", fontsize=8.5, color=MUTED)
save(fig, "figure-4-infant-mortality")
plt.close(fig)


# Figure 5
fig, ax = setup((14, 8.5), "TPEHG Parent-child Fact Model")
table(ax, 0.055, 0.58, 0.30, 0.23, "fact_signal_record",
      ["Grain: one recording",
       "PK record_id",
       "is_preterm; gestational age",
       "Rows: 300"], "fact", 9, 7)
table(ax, 0.645, 0.58, 0.30, 0.23, "dim_signal_channel",
      ["PK channel_key",
       "signal_name; channel number/label",
       "is_filtered; sampling frequency",
       "Rows: 12"], "dim", 9, 7)
table(ax, 0.35, 0.20, 0.30, 0.265, "fact_signal_sample",
      ["Grain: recording × second × channel frame",
       "PK sample_frame_key",
       "JK record_id; channel_key",
       "ADC/mV arrays; second_index",
       "Rows: 63,444 sample-frame rows"], "fact", 9, 6.8)
orthogonal(ax, (0.355, 0.58), (0.430, 0.465), "0..N", "1")
orthogonal(ax, (0.645, 0.58), (0.570, 0.465), "1", "0..N")
ax.text(0.5, 0.095,
        "Recording-to-frame relationship: 297 recordings have no ingested frames (0..N); no physical FK is evidenced.",
        ha="center", fontsize=8.5, color=MUTED)
save(fig, "figure-5-tpehg")
plt.close(fig)


# Figure 6
fig, ax = setup((16, 9), "Gold R2 — Domain Models")
ax.text(0.5, 0.90,
        "Four domain-specific models preserve distinct analytical grains.",
        ha="center", va="center", fontsize=18, fontweight="bold", color=TEXT)

cards = [(0.025, 0.18, 0.27, "Natality", True),
         (0.305, 0.25, 0.215, "Country Health", False),
         (0.535, 0.25, 0.215, "Infant Mortality", False),
         (0.765, 0.25, 0.21, "TPEHG", False)]
for x, y, w, name, primary in cards:
    h = 0.50 if primary else 0.43
    ax.add_patch(FancyBboxPatch((x, y), w, h,
                                boxstyle="round,pad=0.008,rounding_size=0.012",
                                facecolor="#FAFBFC", edgecolor="#CBD5E1",
                                linewidth=1.2 if primary else 0.9))
    ax.text(x + w/2, y + h - 0.055, name, ha="center", fontsize=11 if primary else 9,
            fontweight="bold", color=TEXT)

# Natality miniature
table(ax, 0.050, 0.46, 0.095, 0.105, "dim_month", ["PK"], "dim", 6.5, 5)
table(ax, 0.175, 0.46, 0.095, 0.105, "dim_education", ["PK"], "dim", 6.5, 5)
table(ax, 0.112, 0.27, 0.095, 0.105, "birth_outcome", ["Fact"], "fact", 6.5, 5)
orthogonal(ax, (0.145, 0.46), (0.160, 0.375), "1", "N")
orthogonal(ax, (0.220, 0.46), (0.180, 0.375), "1", "N")

# Other miniatures
table(ax, 0.320, 0.47, 0.075, 0.095, "dim_area", ["PK"], "dim", 6.2, 5)
table(ax, 0.425, 0.47, 0.075, 0.095, "dim_indicator", ["PK"], "dim", 6.2, 5)
table(ax, 0.372, 0.31, 0.080, 0.095, "country fact", ["Fact"], "fact", 6.2, 5)
orthogonal(ax, (0.357, 0.47), (0.412, 0.405), "1", "N")
orthogonal(ax, (0.462, 0.47), (0.430, 0.405), "1", "N")

table(ax, 0.550, 0.47, 0.075, 0.095, "dim_age", ["PK"], "dim", 6.2, 5)
table(ax, 0.655, 0.47, 0.075, 0.095, "dim_cause", ["PK"], "dim", 6.2, 5)
table(ax, 0.602, 0.31, 0.080, 0.095, "death fact", ["Fact"], "fact", 6.2, 5)
orthogonal(ax, (0.587, 0.47), (0.642, 0.405), "1", "N")
orthogonal(ax, (0.692, 0.47), (0.660, 0.405), "1", "N")

table(ax, 0.780, 0.47, 0.075, 0.095, "record fact", ["Fact"], "fact", 6.2, 5)
table(ax, 0.880, 0.47, 0.075, 0.095, "channel dim", ["PK"], "dim", 6.2, 5)
table(ax, 0.830, 0.31, 0.080, 0.095, "frame fact", ["Fact"], "fact", 6.2, 5)
orthogonal(ax, (0.817, 0.47), (0.870, 0.405), "0..N", "N")
orthogonal(ax, (0.917, 0.47), (0.885, 0.405), "1", "N")
save(fig, "figure-6-presentation-overview")
plt.close(fig)
