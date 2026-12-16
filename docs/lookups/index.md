# Reference data

The data files hold codes; these lookup tables turn them into names. They are shared by
every database: the same `cid10` table names diagnoses in SIA and causes of death in SIM.

| Table | Turns into a name | Available |
|---|---|---|
| [`ufs`](#ufs) | state codes (`SP`) and IBGE state codes (`35`), with region | always (built in) |
| [`procedimentos`](#procedimentos) | SIGTAP procedure codes (`0301010064`) | after `uv run datasus sigtap fetch` |
| [`cid10`](#cid10) | ICD-10 codes (`J189`, `C50`) | after `uv run datasus sigtap fetch` |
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
