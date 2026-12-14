"""Score a fitted model on later years without refitting."""

from __future__ import annotations

from itertools import pairwise

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from notebooks.ml.logistic import (
    AdjustedFit,
    collapse_for_model,
    predict_probability,
    select_analysis_counts,
)
from notebooks.ml.policy import PARTITION_YEARS, TRAIN_YEARS, format_years


def calibration_bins(
    n_births: np.ndarray,
    n_events: np.ndarray,
    predicted: np.ndarray,
    *,
    n_bins: int = 10,
) -> tuple[pd.DataFrame, float]:
    """Group cells into probability bins. The bin edge does not split a cell."""
    births = np.asarray(n_births, dtype=np.int64)
    events = np.asarray(n_events, dtype=np.int64)
    scores = np.asarray(predicted, dtype=float)
    if len(births) == 0 or int(births.sum()) == 0:
        raise ValueError("No births to calibrate")
    order = np.argsort(scores, kind="mergesort")
    births = births[order]
    events = events[order]
    scores = scores[order]
    total = int(births.sum())
    bin_count = min(n_bins, len(births))
    cumulative = np.cumsum(births)
    edges = [0]
    for bin_index in range(1, bin_count):
        cutoff = total * bin_index / bin_count
        position = int(np.searchsorted(cumulative, cutoff, side="left"))
        end = position + 1
        end = min(end, len(births) - (bin_count - bin_index))
        end = max(end, edges[-1] + 1)
        edges.append(end)
    edges.append(len(births))
    rows: list[dict[str, object]] = []
    absolute_gap = 0.0
    for bin_id, (start, stop) in enumerate(pairwise(edges), start=1):
        bin_births = int(births[start:stop].sum())
        bin_events = int(events[start:stop].sum())
        mean_predicted = float(np.average(scores[start:stop], weights=births[start:stop]))
        observed_rate = bin_events / bin_births
        absolute_gap += bin_births * abs(mean_predicted - observed_rate)
        rows.append(
            {
                "bin": bin_id,
                "n_births": bin_births,
                "n_events": bin_events,
                "mean_predicted": mean_predicted,
                "observed_rate": observed_rate,
            }
        )
    return pd.DataFrame(rows), absolute_gap / total


def classification_at_threshold(
    n_births: np.ndarray,
    n_events: np.ndarray,
    predicted: np.ndarray,
    threshold: float,
) -> dict[str, float]:
    """Sensitivity and specificity at a threshold fixed on the training years."""
    births = np.asarray(n_births, dtype=np.int64)
    events = np.asarray(n_events, dtype=np.int64)
    scores = np.asarray(predicted, dtype=float)
    negatives = births - events
    above = scores >= threshold
    true_positive = int(events[above].sum())
    false_negative = int(events[~above].sum())
    true_negative = int(negatives[~above].sum())
    false_positive = int(negatives[above].sum())
    positive_total = true_positive + false_negative
    negative_total = true_negative + false_positive
    sensitivity = true_positive / positive_total if positive_total else float("nan")
    specificity = true_negative / negative_total if negative_total else float("nan")
    return {"sensitivity": float(sensitivity), "specificity": float(specificity)}


def discrimination_scores(
    n_births: np.ndarray,
    n_events: np.ndarray,
    predicted: np.ndarray,
) -> dict[str, float]:
    """ROC-AUC and average precision from cell counts, without expanding to one row per birth."""
    labels, weights, scores = _weighted_labels(n_births, n_events, predicted)
    if len(set(labels.tolist())) < 2:
        return {"roc_auc": float("nan"), "average_precision": float("nan")}
    return {
        "roc_auc": float(roc_auc_score(labels, scores, sample_weight=weights)),
        "average_precision": float(average_precision_score(labels, scores, sample_weight=weights)),
    }


def evaluate_fit(counts: pd.DataFrame, fit: AdjustedFit) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Score train, 2023, and 2024 with the coefficients already fit. Do not refit."""
    train_cells, _train_dropped = _partition_cells(counts, fit, TRAIN_YEARS)
    train_births = int(train_cells["n_births"].sum())
    train_events = int(train_cells["n_events"].sum())
    if train_births != fit.n_births or train_events != fit.n_events:
        raise ValueError("Training counts no longer match the fitted model")
    threshold = train_events / train_births
    metric_rows: list[dict[str, object]] = []
    calibration_rows: list[pd.DataFrame] = []
    for partition, years in PARTITION_YEARS.items():
        cells, dropped = _partition_cells(counts, fit, years)
        metric_rows.append(_metric_row(fit, partition, years, cells, dropped, threshold))
        if int(cells["n_births"].sum()) == 0:
            continue
        predicted = predict_probability(cells, fit)
        table, _mae = calibration_bins(
            cells["n_births"].to_numpy(),
            cells["n_events"].to_numpy(),
            predicted,
        )
        table.insert(0, "data_years", format_years(years))
        table.insert(0, "partition", partition)
        table.insert(0, "analysis_set", fit.analysis_set)
        table.insert(0, "outcome", fit.outcome)
        table.insert(0, "model_id", fit.model_id)
        calibration_rows.append(table)
    metrics = pd.DataFrame(metric_rows)
    calibration = (
        pd.concat(calibration_rows, ignore_index=True) if calibration_rows else pd.DataFrame()
    )
    return metrics, calibration


def _partition_cells(
    counts: pd.DataFrame,
    fit: AdjustedFit,
    years: tuple[int, ...],
) -> tuple[pd.DataFrame, int]:
    subset = counts.loc[counts["data_year"].isin(years)]
    if "outcome" in subset.columns:
        subset = subset.loc[subset["outcome"] == fit.outcome]
    selected, dropped = select_analysis_counts(
        subset,
        drop_imputed_age=fit.drop_imputed_age,
        levels=fit.train_education_levels,
    )
    return collapse_for_model(selected), dropped


def _metric_row(
    fit: AdjustedFit,
    partition: str,
    years: tuple[int, ...],
    cells: pd.DataFrame,
    dropped_births: int,
    threshold: float,
) -> dict[str, object]:
    births = int(cells["n_births"].sum()) if len(cells) else 0
    events = int(cells["n_events"].sum()) if len(cells) else 0
    row: dict[str, object] = {
        "model_id": fit.model_id,
        "outcome": fit.outcome,
        "analysis_set": fit.analysis_set,
        "partition": partition,
        "data_years": format_years(years),
        "n_births": births,
        "n_events": events,
        "n_dropped_unseen_education": dropped_births,
        "threshold": threshold,
        "threshold_note": "Tỷ lệ kết cục trên các năm xây mô hình; không phải ngưỡng lâm sàng",
        "roc_auc": float("nan"),
        "average_precision": float("nan"),
        "sensitivity": float("nan"),
        "specificity": float("nan"),
        "calibration_mae": float("nan"),
    }
    if births == 0:
        return row
    predicted = predict_probability(cells, fit)
    discrimination = discrimination_scores(
        cells["n_births"].to_numpy(), cells["n_events"].to_numpy(), predicted
    )
    classified = classification_at_threshold(
        cells["n_births"].to_numpy(),
        cells["n_events"].to_numpy(),
        predicted,
        threshold,
    )
    _table, mae = calibration_bins(
        cells["n_births"].to_numpy(), cells["n_events"].to_numpy(), predicted
    )
    row.update(discrimination)
    row.update(classified)
    row["calibration_mae"] = mae
    return row


def _weighted_labels(
    n_births: np.ndarray,
    n_events: np.ndarray,
    predicted: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    labels: list[int] = []
    weights: list[int] = []
    scores: list[float] = []
    for births, events, score in zip(n_births, n_events, predicted, strict=True):
        negatives = int(births) - int(events)
        if int(events) > 0:
            labels.append(1)
            weights.append(int(events))
            scores.append(float(score))
        if negatives > 0:
            labels.append(0)
            weights.append(negatives)
            scores.append(float(score))
    return np.asarray(labels), np.asarray(weights, dtype=float), np.asarray(scores, dtype=float)
