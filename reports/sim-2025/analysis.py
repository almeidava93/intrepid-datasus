"""SIM 2025: data-quality checks and example questions, with figures.

Reproduce (after `datasus fetch -D sim -s all -f 2024 -t 2025`):

    uv run --with matplotlib python reports/sim-2025/analysis.py [--data-dir DIR]

Writes figures/*.png and tables/*.csv next to this file. Every number in
README.md comes from these tables.
"""

from __future__ import annotations

import argparse
import csv
import textwrap
import os
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

from intrepid_datasus.query import connect  # noqa: E402
from intrepid_datasus.store import Store  # noqa: E402

HERE = Path(__file__).parent
FIG = HERE / "figures"
TAB = HERE / "tables"

# Reference palette (light mode): categorical slots 1-5 in fixed order, text inks, surface.
BLUE, ORANGE, AQUA, YELLOW, MAGENTA = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"
GRAY = "#b4b4b4"
TEXT, TEXT2, GRID, SURFACE = "#191919", "#666666", "#e6e6e6", "#ffffff"

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "font.size": 10, "font.family": "DejaVu Sans",
    "axes.edgecolor": GRID, "axes.labelcolor": TEXT2, "axes.titlecolor": TEXT,
    "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.titlepad": 12,
    "xtick.color": TEXT2, "ytick.color": TEXT2, "xtick.labelcolor": TEXT2, "ytick.labelcolor": TEXT2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "legend.frameon": False, "legend.labelcolor": TEXT,
})

thousands = FuncFormatter(lambda v, _: f"{v:,.0f}")
pct = FuncFormatter(lambda v, _: f"{v:.0f}%")

# ICD-10 ranges compared on the first 3 characters (pitfall 3 in docs/databases/sim/data-notes.md).
C3 = "LEFT(CAUSABAS, 3)"
EXTERNAL = f"({C3} BETWEEN 'V01' AND 'Y98')"
# Unspecific or intermediate underlying causes: a short, documented selection, not the full GBD
# garbage-code list. R chapter (ill-defined) is counted apart.
UNSPECIFIC = (f"({C3} IN ('I46','I50','J96','C76','C80','C97','X59') OR CAUSABAS IN ('A419','A41') "
              f"OR {C3} BETWEEN 'Y10' AND 'Y34')")


def save_csv(name: str, cols: list[str], rows: list[tuple]) -> None:
    TAB.mkdir(parents=True, exist_ok=True)
    with open(TAB / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(rows)


def q(con, name: str, sql: str) -> list[tuple]:
    rel = con.sql(sql)
    rows = rel.fetchall()
    save_csv(name, rel.columns, rows)
    return rows


def finish(fig, name: str, note: str | None = None) -> None:
    if note:  # below everything drawn so far (axis labels, legends), so it never overlaps them
        fig.canvas.draw()
        bb = fig.get_tightbbox(fig.canvas.get_renderer())
        w, h = fig.get_size_inches()
        fig.text(bb.x0 / w, (bb.y0 - 0.08) / h, note, fontsize=8, color=TEXT2, ha="left", va="top")
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{name}.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


SOURCE = "Source: DATASUS SIM, DO files by state of residence (CID10/DORES)."


def hbar(ax, labels, values, color=BLUE, fmt="{:.1f}%", highlight=None):
    """Horizontal bars, largest on top, value labels at the bar ends."""
    y = range(len(labels))[::-1]
    colors = [ORANGE if highlight and lab in highlight else color for lab in labels]
    ax.barh(list(y), values, color=colors, height=0.7, edgecolor=SURFACE, linewidth=1)
    ax.set_yticks(list(y), labels)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="y", visible=False)
    vmax = max(values) if values else 1
    for yy, v in zip(y, values):
        ax.text(v + vmax * 0.01, yy, fmt.format(v), va="center", fontsize=8, color=TEXT)
    ax.set_xlim(0, vmax * 1.15)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=os.environ.get("DATASUS_DATA_DIR", "data"))
    con = connect(Store(Path(ap.parse_args().data_dir)))

    # ---------------------------------------------------------------- completeness of the year
    rows = q(con, "rows_by_year", """
        SELECT ano, count(*) deaths, count(DISTINCT uf) states, min(data_obito) first_death,
               max(data_obito) last_death
        FROM sim_do WHERE ano IN (2024, 2025) GROUP BY 1 ORDER BY 1""")
    print(rows)

    rows = q(con, "deaths_by_month", """
        SELECT month(data_obito) m, count(*) FILTER (ano = 2024) y2024, count(*) FILTER (ano = 2025) y2025,
               count(*) FILTER (ano = 2024 AND LEFT(CAUSABAS,3) IN ('A90','A91','A97')) dengue2024,
               count(*) FILTER (ano = 2025 AND LEFT(CAUSABAS,3) IN ('A90','A91','A97')) dengue2025
        FROM sim_do WHERE ano IN (2024, 2025) GROUP BY 1 ORDER BY 1""")
    months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    fig, ax = plt.subplots(figsize=(8, 4))
    for col, year, color in ((1, 2024, GRAY), (2, 2025, BLUE)):
        vals = [r[col] for r in rows]
        ax.plot(months, vals, color=color, linewidth=2, marker="o", markersize=4)
        ax.text(11.25, vals[-1], str(year), color=TEXT, va="center", fontsize=9, fontweight="bold")
    ax.set_ylim(100_000, 150_000)
    ax.yaxis.set_major_formatter(thousands)
    ax.grid(axis="x", visible=False)
    ax.set_title("Deaths by month of death, 2024 and 2025")
    dengue_mam = sum(r[3] for r in rows if r[0] in (3, 4, 5))
    ax.annotate(f"2024: dengue epidemic\n({dengue_mam:,} dengue deaths Mar-May)", xy=(3, rows[3][1]), xytext=(1.6, 103_000),
                fontsize=8, color=TEXT2, arrowprops=dict(arrowstyle="-", color=TEXT2, lw=0.8))
    finish(fig, "01_deaths_by_month", SOURCE)

    # ---------------------------------------------------------------- ICD-10 update in 2025
    rows = q(con, "icd_update_codes", f"""
        SELECT {C3} c3, ano, CAUSABAS, count(*) n FROM sim_do
        WHERE ano IN (2024, 2025) AND {C3} IN ('A09','A90','A91','A97','C80','I48','K35','L89','R57')
        GROUP BY ALL ORDER BY c3, ano, CAUSABAS""")
    # cid10 (SIGTAP) predates the update; cid10_sim (DATASUS's SIM tables) has it.
    q(con, "cid10_unmatched", """
        SELECT d.ano, count(*) deaths,
               count(*) FILTER (c.codigo IS NULL) not_in_cid10,
               round(100.0 * count(*) FILTER (c.codigo IS NULL) / count(*), 2) pct_not_in_cid10,
               count(*) FILTER (s.codigo IS NULL) not_in_cid10_sim
        FROM sim_do d LEFT JOIN cid10 c ON c.codigo = d.CAUSABAS LEFT JOIN cid10_sim s ON s.codigo = d.CAUSABAS
        WHERE ano IN (2024, 2025) GROUP BY 1 ORDER BY 1""")
    q(con, "cid10_unmatched_top", """
        SELECT d.CAUSABAS, s.nome, s.atualizacao, count(*) n
        FROM sim_do d LEFT JOIN cid10 c ON c.codigo = d.CAUSABAS LEFT JOIN cid10_sim s ON s.codigo = d.CAUSABAS
        WHERE ano = 2025 AND c.codigo IS NULL GROUP BY ALL ORDER BY n DESC LIMIT 20""")
    q(con, "deaths_by_code_status", """
        WITH t AS (SELECT d.ano, coalesce(s.atualizacao, 'unchanged') status, count(*) deaths
                   FROM sim_do d JOIN cid10_sim s ON s.codigo = d.CAUSABAS
                   WHERE ano IN (2024, 2025) GROUP BY 1, 2)
        SELECT *, round(100.0 * deaths / sum(deaths) OVER (PARTITION BY ano), 2) pct FROM t ORDER BY 1, 2""")

    groups = [("A09", "A09 diarrhoea/\ngastroenteritis"), ("C80", "C80 cancer,\nunknown site"),
              ("I48", "I48 atrial\nfibrillation"), ("L89", "L89 pressure\nulcer"), ("DEN", "Dengue\nA90, A91 / A97")]
    def bucket(c3, code):
        if c3 in ("A90", "A91", "A97"):
            return "DEN", "new" if c3 == "A97" else "old"
        return c3, "old" if len(code) == 3 else "new"
    agg: dict[tuple[str, int, str], int] = {}
    for c3, ano, code, n in rows:
        g, kind = bucket(c3, code)
        agg[(g, ano, kind)] = agg.get((g, ano, kind), 0) + n
    fig, ax = plt.subplots(figsize=(8.5, 4))
    xs = range(len(groups))
    w = 0.38
    for i, (g, _) in enumerate(groups):
        for j, ano in enumerate((2024, 2025)):
            old = agg.get((g, ano, "old"), 0)
            new = agg.get((g, ano, "new"), 0)
            x = i + (j - 0.5) * w
            ax.bar(x, old, w * 0.92, color=GRAY, edgecolor=SURFACE, linewidth=1)
            ax.bar(x, new, w * 0.92, bottom=old, color=BLUE, edgecolor=SURFACE, linewidth=1)
            ax.text(x, old + new + 80, str(ano), ha="center", fontsize=8, color=TEXT2)
    ax.set_xticks(list(xs), [lab for _, lab in groups], fontsize=8)
    ax.grid(axis="x", visible=False)
    ax.yaxis.set_major_formatter(thousands)
    ax.bar(0, 0, color=GRAY, label="pre-2019 code (3 characters, or A90/A91)")
    ax.bar(0, 0, color=BLUE, label="code new in the ICD-10 2019 update")
    ax.set_ylim(0, 7_600)
    ax.legend(loc="upper left", bbox_to_anchor=(0, 1.0), ncol=2, fontsize=8)
    ax.set_title("2025 switched to the ICD-10 2019 update: same diseases, new codes", pad=8)
    finish(fig, "02_icd_update", SOURCE + " Bars: underlying-cause deaths in 2024 (left) and 2025 (right).")

    # ---------------------------------------------------------------- unknown values among applicable records
    fields = [
        # label, condition the field applies to, unknown expression
        ("Race/colour (RACACOR)", "TRUE", "RACACOR IS NULL"),
        ("Marital status (ESTCIV), 15+", "idade_anos >= 15", "ESTCIV IS NULL OR ESTCIV = '9'"),
        ("Schooling (ESC2010), 15+", "idade_anos >= 15", "ESC2010 IS NULL OR ESC2010 = '9'"),
        ("Occupation (OCUP), 15+", "idade_anos >= 15", "OCUP IS NULL"),
        ("Time of death (HORAOBITO)", "TRUE", "HORAOBITO IS NULL"),
        ("Medical care received (ASSISTMED)", "TRUE", "ASSISTMED IS NULL OR ASSISTMED = '9'"),
        ("Autopsy (NECROPSIA)", "TRUE", "NECROPSIA IS NULL OR NECROPSIA = '9'"),
        ("Health facility (CODESTAB), hospital deaths", "LOCOCOR = '1'", "CODESTAB IS NULL"),
        ("Kind of violence (CIRCOBITO), external causes", EXTERNAL, "CIRCOBITO IS NULL OR CIRCOBITO = '9'"),
        ("Work accident (ACIDTRAB), external causes", EXTERNAL, "ACIDTRAB IS NULL OR ACIDTRAB = '9'"),
        ("Pregnancy status (TPMORTEOCO), women 10-49", "sexo_mf = 'F' AND idade_anos BETWEEN 10 AND 49",
         "TPMORTEOCO IS NULL OR TPMORTEOCO = '9'"),
        ("Birth weight (PESO), infants", "idade_anos = 0", "PESO IS NULL"),
        ("Gestational age (GESTACAO), infants", "idade_anos = 0", "GESTACAO IS NULL OR GESTACAO = '9'"),
        ("Mother's age (IDADEMAE), infants", "idade_anos = 0", "IDADEMAE IS NULL"),
    ]
    sql = " UNION ALL ".join(
        f"SELECT {i} i, '{lab.replace(chr(39), chr(39) * 2)}' field, ano, count(*) applicable, "
        f"round(100.0 * count(*) FILTER ({unk}) / count(*), 1) pct_unknown "
        f"FROM sim_do WHERE ano IN (2024, 2025) AND ({cond}) GROUP BY ano"
        for i, (lab, cond, unk) in enumerate(fields))
    rows = q(con, "unknown_values", f"SELECT * FROM ({sql}) ORDER BY i, ano")
    r25 = sorted([r for r in rows if r[2] == 2025], key=lambda r: -r[4])
    fig, ax = plt.subplots(figsize=(8, 5.2))
    hbar(ax, [r[1] for r in r25], [r[4] for r in r25])
    ax.xaxis.set_major_formatter(pct)
    ax.set_title("Share of 2025 deaths with the field blank or 'ignored'")
    finish(fig, "03_unknown_values", SOURCE + " Each field counted only on the records it applies to.")

    # ---------------------------------------------------------------- cause specificity by state
    rows = q(con, "cause_quality_by_state", f"""
        SELECT uf, count(*) deaths,
               round(100.0 * count(*) FILTER (LEFT(CAUSABAS,1) = 'R') / count(*), 1) pct_ill_defined,
               round(100.0 * count(*) FILTER ({UNSPECIFIC} AND LEFT(CAUSABAS,1) <> 'R') / count(*), 1) pct_unspecific
        FROM sim_do WHERE ano = 2025 GROUP BY 1 ORDER BY pct_ill_defined + pct_unspecific DESC, uf""")
    nat = q(con, "cause_quality_national", f"""
        SELECT ano, round(100.0 * count(*) FILTER (LEFT(CAUSABAS,1) = 'R') / count(*), 1) pct_ill_defined,
               round(100.0 * count(*) FILTER ({UNSPECIFIC} AND LEFT(CAUSABAS,1) <> 'R') / count(*), 1) pct_unspecific,
               count(*) FILTER (LEFT(CAUSABAS,3) = 'R99') r99
        FROM sim_do WHERE ano IN (2024, 2025) GROUP BY 1 ORDER BY 1""")
    fig, ax = plt.subplots(figsize=(8, 6.5))
    y = list(range(len(rows)))[::-1]
    ill = [r[2] for r in rows]
    uns = [r[3] for r in rows]
    ax.barh(y, ill, color=ORANGE, height=0.72, edgecolor=SURFACE, linewidth=1, label="Ill-defined (R00-R99)")
    ax.barh(y, uns, left=ill, color=BLUE, height=0.72, edgecolor=SURFACE, linewidth=1,
            label="Other unspecific codes (selection)")
    for yy, a, b in zip(y, ill, uns):
        ax.text(a + b + 0.2, yy, f"{a + b:.1f}%", va="center", fontsize=8, color=TEXT)
    ax.set_yticks(y, [r[0] for r in rows])
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="y", visible=False)
    ax.xaxis.set_major_formatter(pct)
    ax.legend(loc="lower right", fontsize=8)
    ax.set_title("Deaths with an ill-defined or unspecific underlying cause, 2025")
    finish(fig, "04_cause_quality_by_state", SOURCE + " Unspecific: I46, I50, J96, A41.9, C76, C80, C97, X59, "
           "Y10-Y34.")

    # ---------------------------------------------------------------- violent deaths of undetermined intent
    rows = q(con, "undetermined_intent_by_state", f"""
        SELECT uf, count(*) FILTER ({EXTERNAL}) external,
               count(*) FILTER ({C3} BETWEEN 'Y10' AND 'Y34') undetermined,
               round(100.0 * count(*) FILTER ({C3} BETWEEN 'Y10' AND 'Y34') / count(*) FILTER ({EXTERNAL}), 1) pct
        FROM sim_do WHERE ano = 2025 GROUP BY 1 ORDER BY pct DESC, uf""")
    q(con, "undetermined_intent_national", f"""
        SELECT ano, count(*) FILTER ({EXTERNAL}) external,
               count(*) FILTER ({C3} BETWEEN 'Y10' AND 'Y34') undetermined,
               count(*) FILTER ({C3} BETWEEN 'X85' AND 'Y09') homicides,
               round(100.0 * count(*) FILTER ({C3} BETWEEN 'Y10' AND 'Y34') / count(*) FILTER ({EXTERNAL}), 1) pct
        FROM sim_do WHERE ano IN (2024, 2025) GROUP BY 1 ORDER BY 1""")
    fig, ax = plt.subplots(figsize=(8, 6.5))
    hbar(ax, [r[0] for r in rows], [r[3] for r in rows])
    ax.xaxis.set_major_formatter(pct)
    ax.set_title("External-cause deaths whose intent is undetermined (Y10-Y34), 2025")
    finish(fig, "05_undetermined_intent_by_state", SOURCE + " Share of all external-cause deaths (V01-Y98) "
           "of residents of each state.")

    # ---------------------------------------------------------------- age exaggeration
    rows = q(con, "deaths_100_plus", """
        SELECT idade_anos age, count(*) deaths,
               count(*) FILTER (data_nasc IS NOT NULL AND date_diff('year', data_nasc, data_obito) >= 100) with_birth_date
        FROM sim_do WHERE ano = 2025 AND idade_anos >= 100 GROUP BY 1 ORDER BY 1""")
    fig, ax = plt.subplots(figsize=(8, 3.8))
    ages = [r[0] for r in rows]
    ax.bar(ages, [r[1] for r in rows], color=[ORANGE if a >= 110 else BLUE for a in ages], width=0.8,
           edgecolor=SURFACE, linewidth=1)
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(thousands)
    ax.grid(axis="x", visible=False)
    n110 = sum(r[1] for r in rows if r[0] >= 110)
    ax.text(110, max(r[1] for r in rows) / 2.5, f"{n110} deaths recorded at 110 or older",
            color=TEXT, fontsize=9)
    ax.set_xlabel("Age at death (years)")
    ax.set_title("Deaths at 100 or older, 2025 (log scale)")
    finish(fig, "06_age_100_plus", SOURCE)

    # ---------------------------------------------------------------- time-of-death heaping
    rows = q(con, "minute_of_death", """
        SELECT TRY_CAST(RIGHT(HORAOBITO, 2) AS INTEGER) minute_of_hour, count(*) deaths
        FROM sim_do WHERE ano = 2025 AND length(HORAOBITO) = 4 GROUP BY 1 HAVING minute_of_hour BETWEEN 0 AND 59 ORDER BY 1""")
    total = sum(r[1] for r in rows)
    fig, ax = plt.subplots(figsize=(8, 3.6))
    mins = [r[0] for r in rows]
    shares = [100 * r[1] / total for r in rows]
    ax.bar(mins, shares, color=[ORANGE if m % 5 == 0 else BLUE for m in mins], width=0.8,
           edgecolor=SURFACE, linewidth=0.6)
    ax.axhline(100 / 60, color=TEXT2, lw=1, ls="--")
    ax.text(59.5, 12.5, "dashed line: 1.7% each minute,\nexpected without rounding", ha="right", fontsize=8,
            color=TEXT2)
    ax.set_xticks([0, 10, 15, 20, 30, 40, 45, 50, 59])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.grid(axis="x", visible=False)
    ax.set_xlabel("Minute of the recorded time of death")
    ax.set_title("Recorded times of death bunch on round minutes, 2025")
    finish(fig, "07_minute_of_death", SOURCE)

    # ---------------------------------------------------------------- timeliness
    rows = q(con, "registration_delay_by_state", """
        SELECT uf, median(date_diff('day', data_obito, TRY_STRPTIME(DTCADASTRO, '%d%m%Y')::DATE)) median_days,
               quantile_cont(date_diff('day', data_obito, TRY_STRPTIME(DTCADASTRO, '%d%m%Y')::DATE), 0.9) p90_days
        FROM sim_do WHERE ano = 2025 GROUP BY 1 ORDER BY median_days DESC, uf""")
    q(con, "registration_delay_national", """
        SELECT ano, quantile_cont(date_diff('day', data_obito, TRY_STRPTIME(DTCADASTRO, '%d%m%Y')::DATE), [0.5, 0.9]) dtcadastro,
               quantile_cont(date_diff('day', data_obito, TRY_STRPTIME(DTRECEBIM, '%d%m%Y')::DATE), [0.5, 0.9]) dtrecebim,
               round(100.0 * count(*) FILTER (date_diff('day', data_obito, TRY_STRPTIME(DTCADASTRO, '%d%m%Y')::DATE) > 60) / count(*), 1) pct_over_60
        FROM sim_do WHERE ano IN (2024, 2025) GROUP BY 1 ORDER BY 1""")
    fig, ax = plt.subplots(figsize=(8, 6.5))
    hbar(ax, [r[0] for r in rows], [r[1] for r in rows], fmt="{:.0f} d")
    ax.set_xlabel("Median days from death to entry in SIM (DTCADASTRO)")
    ax.set_title("How long until a death enters the system? 2025")
    finish(fig, "08_registration_delay", SOURCE)

    # ---------------------------------------------------------------- example questions
    rows = q(con, "leading_causes_2025", """
        WITH t AS (SELECT LEFT(CAUSABAS, 3) c3, count(*) n FROM sim_do WHERE ano = 2025 GROUP BY 1)
        SELECT t.c3, coalesce(c.nome, '?') nome, n, round(100.0 * n / sum(n) OVER (), 1) pct
        FROM t LEFT JOIN cid10_sim c ON c.codigo = t.c3 ORDER BY n DESC LIMIT 15""")
    fig, ax = plt.subplots(figsize=(8, 7))
    labels = ["\n".join(textwrap.wrap(f"{r[0]} {r[1]}", 52)) for r in rows]
    hbar(ax, labels, [r[2] for r in rows], fmt="{:,.0f}", highlight=[lab for lab in labels if lab.startswith("R")])
    ax.xaxis.set_major_formatter(thousands)
    ax.set_title("Leading underlying causes of death, 2025 (ICD-10 3-character)")
    finish(fig, "09_leading_causes", SOURCE + " Orange: ill-defined (R chapter).")

    rows = q(con, "deaths_by_age_sex_2025", """
        SELECT least(idade_anos // 5 * 5, 90) age_group, count(*) FILTER (sexo_mf = 'M') men,
               count(*) FILTER (sexo_mf = 'F') women
        FROM sim_do WHERE ano = 2025 AND idade_anos IS NOT NULL GROUP BY 1 ORDER BY 1""")
    fig, ax = plt.subplots(figsize=(8, 5))
    y = [r[0] for r in rows]
    ax.barh(y, [-r[1] for r in rows], height=4.2, color=BLUE, edgecolor=SURFACE, linewidth=1)
    ax.barh(y, [r[2] for r in rows], height=4.2, color=ORANGE, edgecolor=SURFACE, linewidth=1)
    ax.set_yticks(y, [f"{a}-{a + 4}" if a < 90 else "90+" for a in y], fontsize=8)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="y", visible=False)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{abs(v):,.0f}"))
    top = max(max(r[1], r[2]) for r in rows)
    ax.set_xlim(-top * 1.1, top * 1.1)
    ax.set_ylim(-3, 97)
    ax.text(-top * 0.02, 95, "Men", color=TEXT, fontweight="bold", ha="right")
    ax.text(top * 0.02, 95, "Women", color=TEXT, fontweight="bold", ha="left")
    ax.set_title("Deaths by age and sex, 2025")
    finish(fig, "10_age_sex", SOURCE)

    rows = q(con, "violence_by_race_2025", f"""
        WITH t AS (
            SELECT CASE RACACOR WHEN '1' THEN 'White' WHEN '2' THEN 'Black' WHEN '4' THEN 'Brown (parda)'
                                WHEN '3' THEN 'Asian' WHEN '5' THEN 'Indigenous' ELSE 'Not informed' END race,
                   CASE WHEN {C3} BETWEEN 'X85' AND 'Y09' THEN 'homicide'
                        WHEN {C3} BETWEEN 'X60' AND 'X84' THEN 'suicide'
                        WHEN {C3} BETWEEN 'V01' AND 'V89' THEN 'transport' ELSE 'other' END kind
            FROM sim_do WHERE ano = 2025)
        SELECT race, count(*) all_deaths, count(*) FILTER (kind = 'homicide') homicides,
               count(*) FILTER (kind = 'suicide') suicides, count(*) FILTER (kind = 'transport') transport
        FROM t GROUP BY 1 ORDER BY all_deaths DESC""")
    cats = ["all_deaths", "homicides", "suicides", "transport"]
    names = ["All deaths", "Homicides", "Suicides", "Transport"]
    order = ["White", "Brown (parda)", "Black", "Other / not informed"]
    colors = [BLUE, ORANGE, AQUA, GRAY]
    shares = {}
    for k, cat in enumerate(cats, start=1):
        tot = sum(r[k] for r in rows)
        d = {r[0]: r[k] for r in rows}
        shares[cat] = [100 * d.get("White", 0) / tot, 100 * d.get("Brown (parda)", 0) / tot,
                       100 * d.get("Black", 0) / tot,
                       100 * sum(v for n, v in d.items() if n not in ("White", "Brown (parda)", "Black")) / tot]
    fig, ax = plt.subplots(figsize=(8, 3.6))
    for i, cat in enumerate(cats):
        left = 0
        for j, s in enumerate(shares[cat]):
            ax.barh(len(cats) - 1 - i, s, left=left, color=colors[j], height=0.62, edgecolor=SURFACE, linewidth=2,
                    label=order[j] if i == 0 else None)
            if s >= 6:
                ax.text(left + s / 2, len(cats) - 1 - i, f"{s:.0f}%", ha="center", va="center", fontsize=8,
                        color=SURFACE if j in (0, 1) else TEXT)
            left += s
    ax.set_yticks(range(len(cats))[::-1], names)
    ax.tick_params(axis="y", length=0)
    ax.grid(False)
    ax.set_xlim(0, 100)
    ax.xaxis.set_major_formatter(pct)
    ax.legend(ncol=4, loc="upper left", bbox_to_anchor=(0, -0.12), fontsize=8)
    ax.set_title("Race/colour of the deceased, by kind of death, 2025")
    finish(fig, "11_violence_by_race", SOURCE)

    rows = q(con, "place_of_death_by_age_2025", """
        SELECT CASE WHEN idade_anos < 1 THEN 'Under 1' WHEN idade_anos < 15 THEN '1-14' WHEN idade_anos < 40 THEN '15-39'
                    WHEN idade_anos < 60 THEN '40-59' WHEN idade_anos < 80 THEN '60-79' ELSE '80+' END age_group,
               min(idade_anos) a,
               count(*) FILTER (LOCOCOR = '1') hospital, count(*) FILTER (LOCOCOR = '2') other_facility,
               count(*) FILTER (LOCOCOR = '3') home, count(*) FILTER (LOCOCOR = '4') public_road,
               count(*) FILTER (LOCOCOR NOT IN ('1','2','3','4')) other
        FROM sim_do WHERE ano = 2025 AND idade_anos IS NOT NULL GROUP BY 1 ORDER BY a""")
    places = ["Hospital", "Other health facility", "Home", "Public road", "Other / ignored"]
    pcolors = [BLUE, AQUA, ORANGE, MAGENTA, GRAY]
    fig, ax = plt.subplots(figsize=(8, 3.8))
    for i, r in enumerate(rows):
        tot = sum(r[2:])
        left = 0
        for j, v in enumerate(r[2:]):
            s = 100 * v / tot
            ax.barh(len(rows) - 1 - i, s, left=left, color=pcolors[j], height=0.62, edgecolor=SURFACE, linewidth=2,
                    label=places[j] if i == 0 else None)
            if s >= 7:
                ax.text(left + s / 2, len(rows) - 1 - i, f"{s:.0f}%", ha="center", va="center", fontsize=8,
                        color=SURFACE if j == 0 else TEXT)
            left += s
    ax.set_yticks(range(len(rows))[::-1], [r[0] for r in rows])
    ax.tick_params(axis="y", length=0)
    ax.grid(False)
    ax.set_xlim(0, 100)
    ax.xaxis.set_major_formatter(pct)
    ax.legend(ncol=5, loc="upper left", bbox_to_anchor=(0, -0.12), fontsize=8)
    ax.set_title("Where people died, by age, 2025")
    finish(fig, "12_place_of_death", SOURCE)

    q(con, "infant_and_maternal", """
        SELECT ano,
               count(*) FILTER (idade_anos = 0) infant,
               count(*) FILTER (idade_anos = 0 AND (LEFT(IDADE,1) IN ('0','1') OR (LEFT(IDADE,1) = '2' AND IDADE <= '206'))) early_neonatal,
               count(*) FILTER (idade_anos = 0 AND LEFT(IDADE,1) = '2' AND IDADE BETWEEN '207' AND '227') late_neonatal,
               count(*) FILTER (idade_anos = 0 AND NOT (LEFT(IDADE,1) IN ('0','1') OR (LEFT(IDADE,1) = '2' AND IDADE <= '227'))) post_neonatal,
               count(*) FILTER (sexo_mf = 'F' AND (LEFT(CAUSABAS,3) BETWEEN 'O00' AND 'O95' OR LEFT(CAUSABAS,3) IN ('O98','O99'))) maternal,
               count(*) FILTER (LEFT(CAUSABAS,3) IN ('O96','O97')) late_maternal
        FROM sim_do WHERE ano IN (2024, 2025) GROUP BY 1 ORDER BY 1""")
    q(con, "plausibility_checks", """
        SELECT ano, count(*) deaths,
               count(*) FILTER (idade_anos IS NULL) age_unknown,
               count(*) FILTER (sexo_mf IS NULL) sex_unknown,
               count(*) FILTER (data_nasc > data_obito) born_after_death,
               count(*) FILTER (TRY_STRPTIME(DTATESTADO, '%d%m%Y') < data_obito) certified_before_death,
               count(*) FILTER (LEFT(CAUSABAS,1) = 'O' AND sexo_mf = 'M') pregnancy_cause_men,
               count(*) FILTER (LEFT(CAUSABAS,1) = 'O' AND (idade_anos < 10 OR idade_anos > 59)) pregnancy_cause_age,
               count(*) FILTER (LEFT(CAUSABAS,3) IN ('C53','C54','C55','C56') AND sexo_mf = 'M') female_cancer_men,
               count(*) FILTER (LEFT(CAUSABAS,3) IN ('C61','C62') AND sexo_mf = 'F') male_cancer_women,
               count(*) FILTER (LEFT(CAUSABAS,1) = 'P' AND idade_anos >= 1) perinatal_cause_1y_plus,
               count(*) FILTER (RIGHT(CODMUNRES, 4) = '0000') residence_municipality_unknown,
               count(*) FILTER (idade_anos >= 110) age_110_plus,
               count(*) - count(DISTINCT (uf, DTOBITO, HORAOBITO, DTNASC, SEXO, RACACOR, CODMUNRES, CODMUNOCOR, LOCOCOR,
                                         CODESTAB, CAUSABAS, LINHAA, LINHAB, IDADE)) possible_duplicates
        FROM sim_do WHERE ano IN (2024, 2025) GROUP BY 1 ORDER BY 1""")
    q(con, "certifier_and_place_2025", """
        SELECT 'ATESTANTE' field, coalesce(ATESTANTE, 'blank') code, count(*) n FROM sim_do WHERE ano = 2025 GROUP BY ALL
        UNION ALL
        SELECT 'LOCOCOR', coalesce(LOCOCOR, 'blank'), count(*) FROM sim_do WHERE ano = 2025 GROUP BY ALL
        ORDER BY 1, 2""")
    q(con, "ill_defined_by_place_2025", """
        SELECT CASE LOCOCOR WHEN '1' THEN 'hospital' WHEN '3' THEN 'home' ELSE 'other' END place, count(*) deaths,
               round(100.0 * count(*) FILTER (LEFT(CAUSABAS,1) = 'R') / count(*), 1) pct_ill_defined
        FROM sim_do WHERE ano = 2025 GROUP BY 1 ORDER BY 1""")
    q(con, "state_profile_2025", """
        SELECT uf, count(*) deaths,
               round(100.0 * count(*) FILTER (RACACOR IS NULL) / count(*), 1) race_blank,
               round(100.0 * count(*) FILTER (idade_anos >= 15 AND (ESC2010 IS NULL OR ESC2010 = '9'))
                     / count(*) FILTER (idade_anos >= 15), 1) schooling_unknown_15plus,
               round(100.0 * count(*) FILTER (idade_anos >= 15 AND OCUP IS NULL) / count(*) FILTER (idade_anos >= 15), 1)
                     occupation_blank_15plus
        FROM sim_do WHERE ano = 2025 GROUP BY 1 ORDER BY uf""")
    print("figures in", FIG, "tables in", TAB)


if __name__ == "__main__":
    main()
