"""Contratos y evaluación temporal para modelos específicos por deporte."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Callable, Protocol, Sequence


class SportModel(Protocol):
    sport_key: str
    version: str

    def fit(self, records: Sequence[dict[str, Any]]) -> None: ...

    def predict_proba(self, features: dict[str, Any]) -> dict[str, float]: ...


@dataclass(frozen=True)
class ModelCard:
    name: str
    version: str
    sport_key: str
    target: str
    trained_at: str
    data_through: str
    training_records: int
    validation_brier: float | None
    validation_log_loss: float | None
    validation_method: str = "walk-forward cronológico"


def chronological_split(
    records: Sequence[dict[str, Any]], validation_fraction: float = 0.2
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Divide por fecha, nunca aleatoriamente, para evitar fuga temporal."""
    fraction = float(validation_fraction)
    if not math.isfinite(fraction) or not 0 < fraction < 1:
        raise ValueError("validation_fraction debe estar entre 0 y 1.")
    ordered = sorted(records, key=lambda row: str(row.get("event_date") or ""))
    if len(ordered) < 2:
        return ordered, []
    split_at = max(1, min(len(ordered) - 1, int(len(ordered) * (1 - fraction))))
    return ordered[:split_at], ordered[split_at:]


def probability_metrics(
    predictions: Sequence[dict[str, Any]], actual_outcomes: Sequence[str]
) -> dict[str, float | int]:
    """Mide predicciones categóricas con Brier multiclase y log-loss."""
    if len(predictions) != len(actual_outcomes):
        raise ValueError("Predicciones y resultados deben tener el mismo tamaño.")
    if not predictions:
        return {"samples": 0, "brier": math.nan, "log_loss": math.nan}
    brier_total = 0.0
    log_loss_total = 0.0
    for probabilities, actual in zip(predictions, actual_outcomes):
        if not probabilities or any(
            not math.isfinite(float(value)) or float(value) < 0 or float(value) > 1
            for value in probabilities.values()
        ):
            raise ValueError("El modelo produjo una probabilidad inválida.")
        total = sum(float(value) for value in probabilities.values())
        if not math.isclose(total, 1.0, rel_tol=1e-6, abs_tol=1e-6):
            raise ValueError("Las probabilidades de cada predicción deben sumar 1.")
        if actual not in probabilities:
            raise ValueError("Falta el resultado real en las clases predichas.")
        brier_total += sum(
            (float(probability) - (1.0 if outcome == actual else 0.0)) ** 2
            for outcome, probability in probabilities.items()
        )
        log_loss_total -= math.log(max(float(probabilities[actual]), 1e-15))
    return {
        "samples": len(predictions),
        "brier": brier_total / len(predictions),
        "log_loss": log_loss_total / len(predictions),
    }


def walk_forward_evaluate(
    records: Sequence[dict[str, Any]],
    train_and_predict: Callable[[Sequence[dict[str, Any]], dict[str, Any]], dict[str, float]],
    validation_fraction: float = 0.2,
) -> dict[str, float | int | str]:
    """Evalúa cada fecha usando solo resultados anteriores a esa fecha."""
    training, validation = chronological_split(records, validation_fraction)
    if not validation:
        return {"samples": 0, "brier": math.nan, "log_loss": math.nan,
                "method": "walk-forward cronológico", "reason": "historial insuficiente"}
    history = list(training)
    predictions: list[dict[str, float]] = []
    actual: list[str] = []
    for row in validation:
        predictions.append(train_and_predict(history, row))
        outcome = str(row.get("outcome") or "")
        actual.append(outcome)
        history.append(row)
    return {**probability_metrics(predictions, actual), "method": "walk-forward cronológico"}
