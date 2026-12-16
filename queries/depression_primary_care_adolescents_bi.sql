-- =============================================================================
-- Depression-related primary care visits, ages 10-19, Jan/2018-Dec/2023
-- from BPA-I (bi): visits AND distinct patients, by sex, age group and year
--
-- Source: SIA/SUS `bi` table (BPA Individualizado: one identified patient per row).
-- Run:    uv run datasus query -F queries/depression_primary_care_adolescents_bi.sql
--
-- Needs:  bi for competencias 201801-202406 (all states):
--           uv run datasus fetch -T bi -f 201801 -t 202406
--
-- Companion of depression_primary_care_adolescents.sql (pa). Same definitions
-- of a visit, of depression and of the period; see that file for details.
-- Every bi row is also a pa row with PA_DOCORIG = 'I', so visit counts here
-- should equal `visitas_identificadas` / `visitas_depressao` there. Never add
-- the two together.
--
-- What bi adds: the encoded patient CNS (CNS_PAC), so distinct patients and
-- visits per patient can be counted.
--
-- -----------------------------------------------------------------------------
-- LIMITATIONS (read before interpreting)
-- -----------------------------------------------------------------------------
-- 1. Only identified (BPA-I) visits are in bi: the ~98% of primary care visits
--    reported on BPA-C are not here at all.
-- 2. CNS_PAC is encoded by DATASUS and often empty or a placeholder ('{{{...').
--    Patient counts use only rows with a usable CNS, so they are a LOWER BOUND;
--    `pct_visitas_depressao_sem_cns` shows how many depression visits had none.
--    That the same patient keeps the same code across months and states is
--    assumed, not verified.
-- 3. A patient seen at 14 and again at 15 counts in both age groups; the Total
--    rows count each patient once.
-- 4. Most visits have no diagnosis (CIDPRI = '0000'); `pct_depressao_com_cid`
--    uses only visits with a diagnosis as the denominator.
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
        CASE WHEN bi.SEXOPAC IN ('M', 'F') THEN bi.SEXOPAC ELSE 'Não informado' END AS sexo,
        CASE WHEN TRY_CAST(bi.IDADEPAC AS INTEGER) BETWEEN 10 AND 14 THEN '10-14'
             ELSE '15-19' END                                     AS faixa_etaria,
        LEFT(bi.DT_ATEND, 4)                                      AS ano,
        r.modalidade,
        COALESCE(bi.CIDPRI, '0000') NOT IN ('0000', '')           AS com_cid,
        EXISTS (SELECT 1 FROM depression_cid d
                WHERE starts_with(bi.CIDPRI, d.prefixo))          AS depressao,
        -- usable patient code: not empty, not a placeholder
        CASE WHEN TRIM(COALESCE(bi.CNS_PAC, '')) <> ''
              AND NOT starts_with(bi.CNS_PAC, '{')
             THEN bi.CNS_PAC END                                  AS paciente,
        bi.QT_APROV                                               AS qtd
    FROM bi
    JOIN visit_rules r ON r.proc = bi.PROC_ID
    CROSS JOIN params p
    WHERE bi.competencia BETWEEN p.comp_ini AND p.comp_fim
      AND bi.DT_ATEND    BETWEEN p.cmp_ini  AND p.cmp_fim
      AND bi.TPIDADEPAC = '4'                                    -- age in years
      AND TRY_CAST(bi.IDADEPAC AS INTEGER) BETWEEN 10 AND 19
      AND (
            (NOT r.apenas_ped_mfc AND (bi.CBOPROF LIKE '225%' OR bi.CBOPROF LIKE '2231%'))
         OR (r.apenas_ped_mfc AND bi.CBOPROF IN ('225124', '225130', '225142'))
      )
)

SELECT
    CASE WHEN GROUPING(ano) = 0 THEN 'ano' WHEN GROUPING(sexo) = 0 THEN 'sexo/idade' ELSE 'total' END AS recorte,
    COALESCE(ano, 'Total')                                 AS ano,
    COALESCE(sexo, 'Total')                                AS sexo,
    COALESCE(faixa_etaria, 'Total')                        AS faixa_etaria,
    SUM(qtd)                                               AS visitas,
    SUM(qtd) FILTER (WHERE modalidade = 'remota')          AS visitas_remotas,
    SUM(qtd) FILTER (WHERE com_cid)                        AS visitas_com_cid,
    SUM(qtd) FILTER (WHERE depressao)                      AS visitas_depressao,
    SUM(qtd) FILTER (WHERE depressao AND modalidade = 'remota') AS visitas_depressao_remotas,
    ROUND(100.0 * SUM(qtd) FILTER (WHERE depressao)
          / NULLIF(SUM(qtd), 0), 2)                        AS pct_depressao_visitas,
    ROUND(100.0 * SUM(qtd) FILTER (WHERE depressao)
          / NULLIF(SUM(qtd) FILTER (WHERE com_cid), 0), 2) AS pct_depressao_com_cid,
    COUNT(DISTINCT paciente)                               AS pacientes,
    COUNT(DISTINCT paciente) FILTER (WHERE depressao)      AS pacientes_depressao,
    ROUND(SUM(qtd) FILTER (WHERE depressao AND paciente IS NOT NULL)
          / NULLIF(COUNT(DISTINCT paciente) FILTER (WHERE depressao), 0), 1) AS visitas_depressao_por_paciente,
    ROUND(100.0 * SUM(qtd) FILTER (WHERE depressao AND paciente IS NULL)
          / NULLIF(SUM(qtd) FILTER (WHERE depressao), 0), 1) AS pct_visitas_depressao_sem_cns,
    ROUND(100.0 * SUM(qtd) FILTER (WHERE paciente IS NULL)
          / NULLIF(SUM(qtd), 0), 1)                        AS pct_visitas_sem_cns
FROM visits
GROUP BY GROUPING SETS ((sexo, faixa_etaria), (sexo), (ano), ())
ORDER BY GROUPING(ano), ano, GROUPING(sexo), sexo, GROUPING(faixa_etaria), faixa_etaria;
