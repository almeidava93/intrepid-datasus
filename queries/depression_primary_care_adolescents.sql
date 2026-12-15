-- =============================================================================
-- Depression-related and total primary care visits, ages 10-19, Jan/2018-Dec/2023
-- by sex and age group (10-14, 15-19)
--
-- Source: SIA/SUS `pa` table (outpatient production paid by SUS).
-- Run:    uv run datasus query -F queries/depression_primary_care_adolescents.sql
--
-- Needs:  pa for competencias 201801-202406 (all states) and the SIGTAP lookups:
--           uv run datasus fetch -f 201801 -t 202406
--           uv run datasus sigtap fetch
--
-- -----------------------------------------------------------------------------
-- DEFINITIONS
-- -----------------------------------------------------------------------------
-- Primary care visit: approved quantity (SUM(PA_QTDAPR)) of these SIGTAP codes
--   In person:
--     0301010064  Consulta médica em atenção primária                (any doctor)
--     0301010072  Consulta médica em atenção especializada   (paediatricians and
--                                                             family doctors only)
--   Remote:
--     0301010250  Teleconsulta na atenção primária                    (any doctor)
--     0301010307  Teleconsulta médica na atenção especializada (paediatricians and
--                                                             family doctors only)
--   Paediatricians and family doctors often bill their visits with the
--   "specialised" codes, which is why those codes are kept for them only.
--   Paediatrician:  CBO 225124
--   Family doctor:  CBO 225130 (médico de família e comunidade),
--                   225142 (médico da estratégia de saúde da família)
--   Primary care codes (0301010064 / 0301010250) are restricted to doctors
--   (CBO 225xxx / 2231xx); 0301010250 can also be billed by other professionals.
--
-- Depression-related: main diagnosis PA_CIDPRI is ICD-10 F32 (depressive
--   episode) or F33 (recurrent depressive disorder), any subcode, or F34.1
--   (dysthymia) or F41.2 (mixed anxiety and depressive disorder). Codes are
--   matched by prefix; edit `depression_cid` below to change the list.
--
-- Period: month of care PA_CMP Jan/2018-Dec/2023. Records are read from
--   processing months (competencia) up to Jun/2024 to catch late reports.
--
-- Age: PA_IDADE in years. 10-14 and 15-19.
--
-- -----------------------------------------------------------------------------
-- LIMITATIONS (read before interpreting)
-- -----------------------------------------------------------------------------
-- 1. Most primary care visits in SIA are reported on BPA-C (consolidated):
--    those rows carry age but NOT sex or diagnosis (PA_SEXO = '0',
--    PA_CIDPRI = '0000'). In May/2023, ~98% of 0301010064 for ages 10-19 was
--    BPA-C. So:
--      * total visits include BPA-C rows, shown with sexo = 'Não informado';
--      * depression-related visits can only come from identified records
--        (BPA-I). Use `visitas_identificadas` as the denominator for a share.
-- 2. Since 2016 most primary care is recorded in e-SUS APS / SISAB, which is
--    not on the DATASUS FTP. SIA shows only part of primary care activity.
-- 3. 0301010250 (teleconsulta na atenção primária) had no approved production
--    in the months checked (May 2020-2023); it is kept for completeness.
--    Remote visits come almost entirely from 0301010307 (from 2021).
-- =============================================================================

WITH
params AS (
    SELECT '201801' AS cmp_ini,     -- first month of care
           '202312' AS cmp_fim,     -- last month of care
           201801   AS comp_ini,    -- first processing month to read
           202406   AS comp_fim     -- last processing month to read (late reports)
),

depression_cid(prefixo) AS (
    -- Prefix match: 'F32' covers F32 and F320-F329; 'F341' covers F341 only.
    VALUES ('F32'),    -- depressive episode (all subcodes)
           ('F33'),    -- recurrent depressive disorder (all subcodes)
           ('F341'),   -- dysthymia
           ('F412')    -- mixed anxiety and depressive disorder
),

visit_rules(proc, modalidade, apenas_ped_mfc) AS (
    VALUES ('0301010064', 'presencial', FALSE),
           ('0301010250', 'remota',     FALSE),
           ('0301010072', 'presencial', TRUE),
           ('0301010307', 'remota',     TRUE)
),

visits AS (
    SELECT
        CASE WHEN pa.PA_SEXO IN ('M', 'F') THEN pa.PA_SEXO ELSE 'Não informado' END AS sexo,
        CASE WHEN TRY_CAST(pa.PA_IDADE AS INTEGER) BETWEEN 10 AND 14 THEN '10-14'
             ELSE '15-19' END                                     AS faixa_etaria,
        r.modalidade,
        pa.PA_DOCORIG <> 'C'                                     AS identificada,
        EXISTS (SELECT 1 FROM depression_cid d
                WHERE starts_with(pa.PA_CIDPRI, d.prefixo))      AS depressao,
        pa.PA_QTDAPR                                             AS qtd
    FROM pa
    JOIN visit_rules r ON r.proc = pa.PA_PROC_ID
    CROSS JOIN params p
    WHERE pa.competencia BETWEEN p.comp_ini AND p.comp_fim
      AND pa.PA_CMP      BETWEEN p.cmp_ini  AND p.cmp_fim
      AND TRY_CAST(pa.PA_IDADE AS INTEGER) BETWEEN 10 AND 19
      AND (
            (NOT r.apenas_ped_mfc AND (pa.PA_CBOCOD LIKE '225%' OR pa.PA_CBOCOD LIKE '2231%'))
         OR (r.apenas_ped_mfc AND pa.PA_CBOCOD IN ('225124', '225130', '225142'))
      )
)

SELECT
    COALESCE(sexo, 'Total')                                AS sexo,
    COALESCE(faixa_etaria, 'Total')                        AS faixa_etaria,
    SUM(qtd)                                               AS visitas_total,
    SUM(qtd) FILTER (WHERE modalidade = 'presencial')      AS visitas_presenciais,
    SUM(qtd) FILTER (WHERE modalidade = 'remota')          AS visitas_remotas,
    SUM(qtd) FILTER (WHERE identificada)                   AS visitas_identificadas,
    SUM(qtd) FILTER (WHERE depressao)                      AS visitas_depressao,
    SUM(qtd) FILTER (WHERE depressao AND modalidade = 'presencial') AS visitas_depressao_presenciais,
    SUM(qtd) FILTER (WHERE depressao AND modalidade = 'remota')     AS visitas_depressao_remotas,
    ROUND(100.0 * SUM(qtd) FILTER (WHERE depressao)
          / NULLIF(SUM(qtd) FILTER (WHERE identificada), 0), 2)    AS pct_depressao_identificadas
FROM visits
GROUP BY ROLLUP (sexo, faixa_etaria)
ORDER BY GROUPING(sexo), sexo, GROUPING(faixa_etaria), faixa_etaria;
