# Phase 10.3 - Gold R2 Data Warehouse and Governance Evaluation

## Status

R2 OLAP benchmark and report-ready evidence generation completed on 17/12/2026.

## Executed evidence

- Release: `gold_release_030_r2`
- Suite: 3 cases, 7 variants, 1 warm-up per variant, 3 measured repetitions
- Benchmark executions: 28
- Analytical correctness: PASS
- Query-level reproducibility: 3/3 representative Foundation queries PASS in a fresh Trino session
- Snapshots, release manifest, Silver/Gold data and frozen packages: unchanged

## Outputs

All report-ready evidence is under `backups/gold-benchmarks/phase10_3_r2_01/report_ready/`.

- Raw R2 results: `raw_r2_benchmark_results.json`
- Benchmark summary: `benchmark_summary.csv`
- R1/R2 comparison: `r1_r2_comparison.csv`
- Reproducibility: `query_reproducibility.json`
- Governance summary: `governance_validation_summary.json`
- Figures: `figures/`
- LaTeX tables/snippets: `benchmark_results.tex`, `figure_includes.tex`
- Narrative report: `experimental_results.md`
- Checksums: `SHA256SUMS`

## Limitations

The run is a warm-cache, single-host, selected-query experiment. It does not establish cold-cache behavior, production SLA, statistical significance, or universal performance. R1/R2 comparisons are descriptive because runs were separate and environment/contracts may differ.
