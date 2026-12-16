# Reference data

The data files hold codes; these lookup tables turn them into names. They are shared by
every database: the same `cid10` table names diagnoses in SIA and causes of death in SIM
until 2024; [`cid10_sim`](#cid10_sim) also has the codes SIM uses from 2025.

| Table | Turns into a name | Available |
|---|---|---|
| [`ufs`](#ufs) | state codes (`SP`) and IBGE state codes (`35`), with region | always (built in) |
| [`procedimentos`](#procedimentos) | SIGTAP procedure codes (`0301010064`) | after `uv run datasus sigtap fetch` |
| [`cid10`](#cid10) | ICD-10 codes (`J189`, `C50`) as SUS uses them for procedures | after `uv run datasus sigtap fetch` |
| [`cid10_sim`](#cid10_sim) | ICD-10 codes with the WHO 2019 update, as SIM codes causes of death (`I489`, `A979`) | always (built in) |
| [`ocupacoes`](#ocupacoes) | CBO occupation codes (`225125`) | after `uv run datasus sigtap fetch` |
| [`sigtap_*`](sigtap.md) | every other SIGTAP table: funding, services, accreditations, rules | after `uv run datasus sigtap fetch` |

Use a `LEFT JOIN` when you don't want rows whose code is missing from the lookup to
disappear (retired codes, `'0000'` for "not informed").

## ufs

Built into the package, no download needed. 27 rows.

| Column | Type | Meaning |
|---|---|---|
| `uf` | text | State abbreviation (`SP`). Joins the `uf` partition column of every table. |
| `ibge` | text | 2-digit IBGE state code (`35`). Matches the first two digits of `PA_UFMUN`, `PA_MUNPCN`, `PA_GESTAO` in `pa`, and of every other 6-digit IBGE municipality code (`MUNPAC` in `bi`, `AP_MUNPCN` in the APAC tables, ...). |
| `nome` | text | State name (`São Paulo`). |
| `regiao` | text | Region: `Norte`, `Nordeste`, `Sudeste`, `Sul`, `Centro-Oeste`. |

```sql
-- by region of the patient's residence ('999999' = not informed drops out of the join)
SELECT u.regiao, SUM(PA_QTDAPR) FROM pa
JOIN ufs u ON u.ibge = LEFT(pa.PA_MUNPCN, 2)
WHERE competencia = 202505 GROUP BY 1;
```

## procedimentos

One row per SIGTAP procedure code, with its hierarchy, complexity, funding and price, taken
from the most recent SIGTAP version you fetched that contains the code. Join with
`pa.PA_PROC_ID = procedimentos.codigo`.

| Column | Type | Meaning | Source in SIGTAP |
|---|---|---|---|
| `codigo` | text | 10-digit procedure code. | `tb_procedimento.CO_PROCEDIMENTO` |
| `nome` | text | Procedure name. | `NO_PROCEDIMENTO` |
| `grupo_cod` | text | Group code (first 2 digits). | |
| `grupo` | text | Group name (e.g. *Procedimentos clínicos*). | `tb_grupo` |
| `subgrupo` | text | Subgroup name (digits 1–4). | `tb_sub_grupo` |
| `forma_organizacao` | text | Form of organisation (digits 1–6). | `tb_forma_organizacao` |
| `complexidade` | text | `Não se aplica`, `Atenção Básica`, `Média Complexidade`, `Alta Complexidade`. | `TP_COMPLEXIDADE` |
| `financiamento_cod` | text | Funding code (same codes as `PA_TPFIN`). | `CO_FINANCIAMENTO` |
| `financiamento` | text | Funding name (e.g. *Média e Alta Complexidade (MAC)*). | `tb_financiamento` |
| `sexo` | text | Sex allowed: `M`, `F`, `I` (both), `N` (not applicable). | `TP_SEXO` |
| `idade_minima_meses` | integer | Minimum age, **in months**. `9999` = age not required. | `VL_IDADE_MINIMA` |
| `idade_maxima_meses` | integer | Maximum age, **in months**. `1571` (≈ 130 years) is the usual "any age"; `9999` = age not required. | `VL_IDADE_MAXIMA` |
| `valor_ambulatorial` | double | Outpatient service value, R$ (`SA`). | `VL_SA / 100` |
| `valor_hospitalar` | double | Hospital service value, R$ (`SH`). | `VL_SH / 100` |
| `valor_profissional` | double | Professional service value, R$ (`SP`). | `VL_SP / 100` |
| `primeira_versao` | integer | First fetched SIGTAP version (`YYYYMM`) that has the code. | |
| `ultima_versao` | integer | Last fetched version that has the code. | |
| `ativo` | boolean | The code is in the most recent version you fetched. | |

SIGTAP procedure groups (first 2 digits):

| Code | Group |
|---|---|
| `01` | Ações de promoção e prevenção em saúde |
| `02` | Procedimentos com finalidade diagnóstica |
| `03` | Procedimentos clínicos |
| `04` | Procedimentos cirúrgicos |
| `05` | Transplantes de órgãos, tecidos e células |
| `06` | Medicamentos |
| `07` | Órteses, próteses e materiais especiais |
| `08` | Ações complementares da atenção à saúde |
| `09` | Procedimentos para Ofertas de Cuidados Integrados |

!!! tip "Old and retired codes"
    Fetch several versions (`datasus sigtap fetch --from 2008 --yearly`) so codes retired
    years ago still get a name. With `--yearly`, `primeira_versao` / `ultima_versao` are
    precise only to the year.

## cid10

ICD-10 codes as used by SUS (`sigtap_cid`). Join `pa.PA_CIDPRI`, `PA_CIDSEC` or
`PA_CIDCAS` to `codigo`, or SIM's underlying cause `sim_do.CAUSABAS` (3- and 4-character
codes both join: see [SIM pitfalls](../databases/sim/data-notes.md#5-cause-codes-have-3-or-4-characters)).

| Column | Type | Meaning |
|---|---|---|
| `codigo` | text | ICD-10 code without the dot (`J189`). |
| `nome` | text | Description. |
| `sexo` | text | Sex the code applies to (`M`, `F`, `I` both). |
| `ativo` | boolean | In the most recent version fetched. |

!!! warning "SIM from 2025: use `cid10_sim`"
    SIGTAP's table predates the WHO ICD-10 2019 update, which SIM uses for deaths from 2025.
    23,861 underlying causes of 2025 (1.6%) have no row here, against 35 in 2024: `I489`, `C809`,
    `A979` (dengue), `R572`, ... [`cid10_sim`](#cid10_sim) has them all.

## cid10_sim

ICD-10 as SIM codes causes of death: the 2019 update of the WHO classification, with the
codes it added (`&`), renamed (`@`) and discontinued (`#`). Built into the package, no
download needed. 14,465 rows: every 3- and 4-character code of the 22 chapters, including
every code of [`cid10`](#cid10) (checked against SIGTAP's yearly versions 2008–2026). Join `sim_do.CAUSABAS`, `CAUSABAS_O`, `CB_PRE` or
`CAUSAMAT` to `codigo`.

| Column | Type | Meaning |
|---|---|---|
| `codigo` | text | ICD-10 code without the dot: 3 characters for a category (`I48`), 4 for a subcategory (`I489`). |
| `nome` | text | Description, in Portuguese. |
| `capitulo` | text | ICD-10 chapter, `01` (A00–B99) to `22` (U00–U99). |
| `atualizacao` | text | What a WHO update did to the code: `nova` (added, e.g. `A97` dengue, `I480`–`I489`), `alterada` (renamed, e.g. *Septicemia* → *Sepse*), `descontinuada` (no longer to be used); `NULL` for codes unchanged since the 1993 edition. |
| `substituida_por` | text | For a discontinued code, the code that replaces it when the source says so (`A90`, `A91` → `A97`; `U80`–`U89` → `U82`). |
| `marca` | text | The marker as written in the source: `&`, `@`, `#`; `&-` on 12 codes (`A090`, `A099`, `O960`…`O979`, `R170`, `R179`, `R950`, `R959`), whose meaning DATASUS does not document. |

Coverage of `sim_do.CAUSABAS`, every state:

| Year | Deaths | Not in `cid10` | Not in `cid10_sim` |
|---|---|---|---|
| 2024 | 1,532,015 | 35 | 0 |
| 2025 | 1,537,397 | 23,861 | 0 |

Discontinued codes are kept, so one join names both years: 2024 deaths still use the
codes the update retired (`A90`/`A91` dengue: 6,741 deaths; `N180`, `K350`, `K359`).
When comparing causes across 2024 and 2025, group by what the update split or merged:
dengue is `A90`–`A91` until 2024 and `A97` from 2025.

```sql
-- deaths by underlying cause, 2024 and 2025, with names
SELECT d.ano, d.CAUSABAS, c.nome, c.atualizacao, COUNT(*) AS obitos
FROM sim_do d LEFT JOIN cid10_sim c ON c.codigo = d.CAUSABAS
WHERE d.ano >= 2024
GROUP BY ALL ORDER BY obitos DESC LIMIT 20;
```

Source: DATASUS's TabWin conversion files for SIM, `CID10_01.CNV` to `CID10_22.CNV` (June
2025), in `OBITOS_CID10_TAB.zip` in `/dissemin/publicos/SIM/CID10/TAB` on the DATASUS FTP
(the same files are in `CNVS_CID10_v2019.rar` there). The older `CID10.DBF` in
`SIM/CID10/TABELAS` (2020) lacks the 2019 codes. Names are cut at about 95 characters in
those files: for 125 codes SIGTAP's [`cid10`](#cid10) has the longer text (`C492` ends in
*incluindo quadr*), and some others have a different wording there.

To rebuild the table after DATASUS updates the files (maintainers):
`uv run python -m intrepid_datasus.cid10_sim`, which downloads the zip (10 MB) and rewrites
`src/intrepid_datasus/data/cid10_sim.csv`.

## ocupacoes

CBO occupations (`sigtap_ocupacao`). Join `pa.PA_CBOCOD` to `codigo`, or `sim_do.OCUP` from 2006
(earlier SIM years use the older CBO-94 codes, which do not join).

| Column | Type | Meaning |
|---|---|---|
| `codigo` | text | 6-digit CBO code (`225125` = clinical physician). |
| `nome` | text | Occupation name. |
| `ativo` | boolean | In the most recent version fetched. |

```sql
SELECT o.nome, SUM(PA_QTDAPR) qtd
FROM pa JOIN ocupacoes o ON o.codigo = pa.PA_CBOCOD
WHERE competencia = 202505 GROUP BY 1 ORDER BY 2 DESC LIMIT 15;
```
