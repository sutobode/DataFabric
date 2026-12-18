# Gold R2 dimensional model inventory and figures

## Scope and interpretation

This inventory follows the prepared, unpublished Gold R2 release manifest and the implemented dbt models based on Silver 0.3.0. It includes only registered fact/dimension products. Data marts and `stat_birth_analysis` are analytical outputs, not dimensions, and are not shown as dimensional nodes or FK relationships. Gold R2 is `PREPARED_UNPUBLISHED`; no publication or serving eligibility is inferred.

There is no repository evidence for physical Iceberg/SQL PK/FK constraints in these candidate schemas. Logical unique keys and join keys are distinct from enforced constraints. Natality dimension coverage is checked by Gold acceptance evidence; Country Health and Infant Mortality joins have separate SQL/dbt validation; TPEHG relationships have dbt relationship tests.

## Consolidated inventory

| Domain | Logical model / physical R2 relation | Type | Purpose; grain | Unique/logical key | Join/logical keys | Essential attributes/measures | Rows |
|---|---|---|---|---|---|---|---:|
| Natality | `gold_test_history_2021_2024_030_01.dim_birth_month` | Dimension | Birth month reference; one month per publication | `publication_id, birth_month_key` | `birth_month_key` | `birth_year`, `birth_month`, `birth_quarter` | 48 |
| Natality | `gold_test_history_2021_2024_030_01.dim_mother_education` | Dimension | Education code/status reference; one education code/status per year | `publication_id, education_key`; also validated `(publication_id,data_year,education_code,education_status)` | `education_key` | `data_year`, `education_code`, `education_status`, eligibility, labels | 40 |
| Natality | `gold_test_history_2021_2024_030_01.fact_birth_outcome` | Fact | Birth record analytical foundation; one Natality birth record | `record_key` within publication/year is the accepted foundation grain | `birth_month_key`, `education_key` | gestational age/status/method/PTB; birth weight/status/method/LBW; sex, plurality, maternal age/education; quality and lineage | 14,681,046 |
| Country Health | `gold_test_country_health_030_06.dim_country_area` | Dimension | Country/area reference, including source-native aggregate areas; one area per key | `country_area_key` | `country_area_key` | area type/code/name, ISO3/regions/income, aggregate/source provenance | 503 |
| Country Health | `gold_test_country_health_030_06.dim_health_indicator` | Dimension | Source-series reference; one source-system/source-code series | `health_indicator_key` | `health_indicator_key` | source system/code, indicator code/name/unit/domain, estimate type, primary-source flag | 26 |
| Country Health | `gold_test_country_health_030_06.fact_country_indicator` | Fact | One source observation; source-series × source area × year | `indicator_key` | `country_area_key`, `health_indicator_key` | value/status, low/high, unit, source, year, estimate type, lineage | 232,973 |
| Infant Mortality | `gold_test_infant_mortality_030_03.dim_death_age_group` | Dimension | Non-overlapping source death-age groups | `death_age_group_key` | `death_age_group_key` | early neonatal, late neonatal, postneonatal, unknown | 4 |
| Infant Mortality | `gold_test_infant_mortality_030_03.dim_infant_cause_group` | Dimension | Observed source UCODR130 cause codes; no invented clinical labels/grouping | `infant_cause_group_key`; source code unique in dbt | `infant_cause_group_key` | `cause_recode_130`, label-status; local code labels unavailable | 120 |
| Infant Mortality | `gold_test_infant_mortality_030_03.fact_infant_death` | Fact | Linked infant-death numerator; one linked numerator record | `record_key` | `death_age_group_key`, `infant_cause_group_key` | observed count, weighted estimate, year, age/cause/profile attributes, lineage | 40,115 |
| TPEHG | `gold_test_tpehg_signal_030_03.dim_signal_channel` | Dimension | Source-described raw/DOCFILT channel | `channel_key`; `signal_name` unique | `channel_key` | channel number/label, filtered flag, sampling frequency, unit | 12 |
| TPEHG | `gold_test_tpehg_signal_030_03.fact_signal_record` | Fact | One source recording | `record_id` | `record_id` (parent of samples) | preterm label, gestational age, recording metadata, serving flag | 300 |
| TPEHG | `gold_test_tpehg_signal_030_03.fact_signal_sample` | Fact | One recording × logical second × channel frame | `sample_frame_key`; `(record_id,second_index,signal_name)` validated unique | `record_id`, `channel_key` | ADC/mV arrays, start sample, replay/delivery provenance | 63,444 |

“Physical R2 relation” means candidate namespace plus leaf table name. `manifest.json` is the row-count/snapshot authority. Where the manifest has no separate logical name, the dbt model name is the logical name.

## Relationship matrix

| Domain | From | To | Evidence-backed join | Cardinality | Constraint status |
|---|---|---|---|---|---|
| Natality | fact_birth_outcome.birth_month_key | dim_birth_month.birth_month_key | Gold acceptance join/dimension-coverage checks | Many fact rows : one month (supported logical relationship) | Logically validated; no physical FK |
| Natality | fact_birth_outcome.education_key | dim_mother_education.education_key | Gold acceptance join/dimension-coverage checks, including year/code/status scope | Many fact rows : one education category (supported logical relationship) | Logically validated; no physical FK |
| Country Health | fact_country_indicator.country_area_key | dim_country_area.country_area_key | Fact SQL derives key and INNER JOINs dimension | Many fact rows : one area (supported logical relationship) | SQL join + dimension unique test; no physical FK |
| Country Health | fact_country_indicator.health_indicator_key | dim_health_indicator.health_indicator_key | Fact SQL derives key and INNER JOINs dimension | Many fact rows : one source-series (supported logical relationship) | SQL join + dimension unique test; no physical FK |
| Infant Mortality | fact_infant_death.death_age_group_key | dim_death_age_group.death_age_group_key | dbt `relationships` test | Many fact rows : one age group, expected | Logically validated; no physical FK |
| Infant Mortality | fact_infant_death.infant_cause_group_key | dim_infant_cause_group.infant_cause_group_key | dbt `relationships` test | Many fact rows : one cause code, expected | Logically validated; no physical FK |
| TPEHG | fact_signal_sample.record_id | fact_signal_record.record_id | dbt `relationships` test | One recording : zero or many sample-frame rows; each sample-frame row : exactly one recording | Logically validated; no physical FK |
| TPEHG | fact_signal_sample.channel_key | dim_signal_channel.channel_key | dbt `relationships` test | One channel : many sample frames | Logically validated; no physical FK |

No cross-domain join key is implemented or validated. Natality and Infant Mortality share methodological/year concepts but intentionally do not have an individual-record join (NCHS period versus cohort identifiers are not used). Country Health and Natality/Country health are independent analytical grains. TPEHG is independent recording/signal data.

## Modelling patterns

- **Natality:** logical star-like dimensional model. Gold acceptance checks validate join coverage for `birth_month_key` and year/code/status-scoped `education_key`; these are not physical FK constraints.
- **Country Health:** logical star-like model around one source-observation fact and two dimensions. It is not a fact constellation because it contains only one fact table. Source-native aggregate areas prevent treating all dimension members as countries.
- **Infant Mortality:** logical star-like dimensional model for linked numerator records, with dbt relationship validation. Analytical marts are outside the dimensional fact/dimension inventory.
- **TPEHG:** parent-child fact model: `fact_signal_record` is parent to `fact_signal_sample`, while `dim_signal_channel` supports sample frames. It is not described as a fact constellation unless shared-dimension evidence supports one; here the channel dimension is attached to the sample fact and the record fact does not share that dimension.
- **Independence:** the four domains are not joined in one individual-record star; there is no shared conformed dimension evidenced across domains.

## Evidence

- R2 release inventory and snapshots/rows: [manifest.json](../../../backups/gold-releases/gold_release_030_r2/manifest.json)
- R2 scope and limitations: [phase6g-consolidated-release-r2.md](../phase6g-consolidated-release-r2.md)
- Natality foundation dbt: [fact_birth_outcome.sql](../../../transform/dbt/models/gold/facts/fact_birth_outcome.sql), [dim_birth_month.sql](../../../transform/dbt/models/gold/dimensions/dim_birth_month.sql), [dim_mother_education.sql](../../../transform/dbt/models/gold/dimensions/dim_mother_education.sql), [schema.yml](../../../transform/dbt/models/gold/schema.yml)
- Natality release evidence: [phase6c1-foundation-030.md](../phase6c1-foundation-030.md)
- Country Health: [fact_country_indicator.sql](../../../transform/dbt/models/gold/multisource/fact_country_indicator.sql), [dim_country_area.sql](../../../transform/dbt/models/gold/multisource/dim_country_area.sql), [dim_health_indicator.sql](../../../transform/dbt/models/gold/multisource/dim_health_indicator.sql), [schema.yml](../../../transform/dbt/models/gold/multisource/schema.yml), [Phase 6D report](../phase6d-country-health-030.md)
- Infant Mortality: [fact_infant_death.sql](../../../transform/dbt/models/gold/multisource/fact_infant_death.sql), [infant_mortality.yml](../../../transform/dbt/models/gold/multisource/infant_mortality.yml), [Phase 6E report](../phase6e-infant-mortality-030.md)
- TPEHG: [sources.yml](../../../transform/dbt/models/gold/tpehg_signal/sources.yml), [fact_signal_record.sql](../../../transform/dbt/models/gold/tpehg_signal/fact_signal_record.sql), [fact_signal_sample.sql](../../../transform/dbt/models/gold/tpehg_signal/fact_signal_sample.sql), [Phase 6F report](../phase6f-tpehg-signal-030.md)

## Limitations and unverified items

- No physical PK/FK constraints or cardinality metadata were identified in the inspected implementation.
- Natality dimension-to-fact joins are validated by Gold acceptance join/dimension-coverage evidence, but no physical FK constraints or dbt `relationships` tests are evidenced.
- Fact-to-dimension cardinalities are shown as expected many-to-one only where supported by grain/join construction, not as database-enforced constraints.
- Release snapshot availability is evidence at preparation time, not a future restoration guarantee.
- Infant cause labels are unavailable locally; UCODR130 is retained as a code.
- TPEHG Bronze stream payload conflicts cannot be conclusively evaluated; stream coverage is incomplete and timestamp replay is not physiological time.
- Cross-domain and lineage/analytical dependencies must not be drawn as FK relationships.

## Suggested academic figure captions

- **Figure 1:** Gold R2 dimensional model overview, showing implemented fact/dimension products by analytical domain and evidence-backed or conceptual relationships. Data marts and statistical datasets are analytical products and are omitted.
- **Figure 2:** Natality logical star-like foundation, based on the Silver 0.3.0 birth foundation. Dimension joins are validated by Gold acceptance evidence, not physical constraints.
- **Figure 3:** Country Health star-like source-observation model.
- **Figure 4:** Infant Mortality star-like linked-numerator model, including dbt relationship validation.
- **Figure 5:** TPEHG parent-child fact model and channel dimension.
- **Figure 6:** Presentation overview of the four independent Gold R2 domains.

## Report/presentation recommendations

- Main report: Figures 1–5. Use Figure 1 as the architecture overview and domain figures for evidence/limitations.
- Presentation: Figure 6 (simplified), optionally Figure 5 if signal modelling is central.
- Appendix: Figures 2–5 in full or vector/PDF form, plus this inventory.

