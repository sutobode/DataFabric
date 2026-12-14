"""Run the Member 5 age and education analysis on the handoff parquet files."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from notebooks.ml.associate import crude_effects
from notebooks.ml.evaluate import evaluate_fit
from notebooks.ml.export_tables import (
    rates_by_age,
    rates_by_education,
    suppress_birth_counts,
    suppress_effect_rows,
    suppress_exclusion_table,
    with_provenance,
    write_table,
)
from notebooks.ml.logistic import coefficients_frame, fit_adjusted
from notebooks.ml.policy import (
    DEFAULT_DATA_DIR,
    INPUT_FILENAMES,
    INPUT_SHA256,
    MODEL_ADJUSTED,
    MODEL_ADJUSTED_VALID_AGE,
    OUTCOMES,
    RESULTS_DIR,
)
from notebooks.ml.prepare import aggregate_counts, exclusion_counts, read_year, verify_sha256


def run(data_dir: Path, results_dir: Path) -> None:
    """Hash the four files, aggregate each year, fit on 2021-2022, and write tables."""
    _verify_inputs(data_dir)
    exclusions: list[pd.DataFrame] = []
    counts: list[pd.DataFrame] = []
    for year in INPUT_SHA256:
        path = data_dir / INPUT_FILENAMES[year]
        print(f"Reading {path.name}", flush=True)
        frame = read_year(path)
        print(f"Aggregating {year}: {len(frame)} rows", flush=True)
        for outcome in OUTCOMES:
            exclusions.append(exclusion_counts(frame, outcome))
            counts.append(aggregate_counts(frame, outcome))
        del frame
    exclusion_table = pd.concat(exclusions, ignore_index=True)
    count_table = pd.concat(counts, ignore_index=True)
    crude_frames: list[pd.DataFrame] = []
    coefficient_frames: list[pd.DataFrame] = []
    metric_frames: list[pd.DataFrame] = []
    calibration_frames: list[pd.DataFrame] = []
    for outcome in OUTCOMES:
        outcome_counts = count_table.loc[count_table["outcome"] == outcome]
        crude_frames.append(crude_effects(outcome_counts, outcome))
        for model_id, drop_imputed_age in (
            (MODEL_ADJUSTED, False),
            (MODEL_ADJUSTED_VALID_AGE, True),
        ):
            fit = fit_adjusted(
                outcome_counts,
                outcome,
                drop_imputed_age=drop_imputed_age,
                model_id=model_id,
            )
            print(
                f"Fit {model_id} {outcome}: births={fit.n_births} events={fit.n_events}",
                flush=True,
            )
            coefficient_frames.append(coefficients_frame(fit))
            metrics, calibration = evaluate_fit(outcome_counts, fit)
            metric_frames.append(metrics)
            calibration_frames.append(calibration)
            train_metrics = metrics.loc[metrics["partition"] == "train"].iloc[0]
            print(
                f"  train ROC-AUC={train_metrics['roc_auc']:.4f} "
                f"AP={train_metrics['average_precision']:.4f}",
                flush=True,
            )
    tables = {
        "exclusion_counts.csv": with_provenance(suppress_exclusion_table(exclusion_table)),
        "crude_effects.csv": with_provenance(
            suppress_effect_rows(pd.concat(crude_frames, ignore_index=True))
        ),
        "adjusted_coefficients.csv": with_provenance(
            suppress_effect_rows(pd.concat(coefficient_frames, ignore_index=True))
        ),
        "metrics.csv": with_provenance(
            suppress_birth_counts(
                pd.concat(metric_frames, ignore_index=True),
                rate_columns=(
                    "roc_auc",
                    "average_precision",
                    "sensitivity",
                    "specificity",
                    "calibration_mae",
                    "threshold",
                ),
            )
        ),
        "calibration.csv": with_provenance(
            suppress_birth_counts(
                pd.concat(calibration_frames, ignore_index=True),
                rate_columns=("mean_predicted", "observed_rate"),
            )
        ),
        "rates_by_education.csv": with_provenance(
            suppress_birth_counts(
                rates_by_education(count_table),
                rate_columns=("observed_rate", "risk_difference_pp"),
            )
        ),
        "rates_by_age.csv": with_provenance(
            suppress_birth_counts(
                rates_by_age(count_table),
                rate_columns=("observed_rate", "risk_difference_pp_vs_age_30"),
            )
        ),
    }
    for name, table in tables.items():
        destination = results_dir / name
        write_table(table, destination)
        print(f"Wrote {destination}", flush=True)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Fit Member 5 age and education models")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    args = parser.parse_args(argv)
    run(args.data_dir, args.results_dir)


def _verify_inputs(data_dir: Path) -> None:
    for year, filename in INPUT_FILENAMES.items():
        path = data_dir / filename
        if not path.is_file():
            raise FileNotFoundError(f"Input parquet not found: {path}")
        print(f"Checking SHA-256 {path.name}", flush=True)
        verify_sha256(path, INPUT_SHA256[year])


if __name__ == "__main__":
    main()
