WITH expected(source_system, source_indicator_code, analytical_domain) AS (
    VALUES
        ('who_gho', 'PRETERMBIRTH_RATE', 'perinatal_outcome'),
        ('who_gho', 'PRETERMBIRTH_NUMBER', 'perinatal_outcome'),
        ('who_gho', 'LBW_PREVALENCE', 'perinatal_outcome'),
        ('unicef', 'NT_BW_LBW', 'perinatal_outcome'),
        ('worldbank_wdi', 'SH.ANM.ALLW.ZS', 'maternal_health'),
        ('worldbank_wdi', 'SH.PRG.ANEM', 'maternal_health'),
        ('worldbank_wdi', 'SH.STA.ANVC.ZS', 'maternal_health'),
        ('worldbank_wdi', 'SH.STA.BRTC.ZS', 'maternal_health'),
        ('worldbank_wdi', 'SH.STA.MMRT', 'maternal_health'),
        ('worldbank_wdi', 'SP.ADO.TFRT', 'reproductive_health'),
        ('worldbank_wdi', 'SH.DYN.MORT', 'child_survival'),
        ('worldbank_wdi', 'SH.DYN.NMRT', 'child_survival'),
        ('worldbank_wdi', 'SP.DYN.IMRT.IN', 'child_survival')
),
actual AS (
    SELECT source_system, source_indicator_code, analytical_domain
    FROM {{ ref('dim_health_indicator') }}
    WHERE is_in_analytical_scope
)
SELECT COALESCE(e.source_indicator_code, a.source_indicator_code) AS source_indicator_code
FROM expected AS e
FULL OUTER JOIN actual AS a
    ON e.source_system = a.source_system
    AND e.source_indicator_code = a.source_indicator_code
    AND e.analytical_domain = a.analytical_domain
WHERE e.source_indicator_code IS NULL OR a.source_indicator_code IS NULL
