"""Cálculos de probabilidad y valor esperado para mercados deportivos.

Las probabilidades de consenso son referencias de mercado sin margen, no un
pronóstico independiente ni una garantía de resultado.
"""
from __future__ import annotations

import math
from statistics import median
from typing import Mapping

_EPSILON = 1e-12
_MAX_LAMBDA = 700.0


def _probabilidad_valida(probabilidad: float) -> float:
    p = float(probabilidad)
    if not math.isfinite(p) or not 0 <= p <= 1:
        raise ValueError("La probabilidad debe estar entre 0 y 1.")
    return p


def _cuota_valida(cuota: float) -> float:
    odds = float(cuota)
    if not math.isfinite(odds) or odds <= 1:
        raise ValueError("La cuota decimal debe ser finita y mayor que 1.")
    return odds


def calcular_probabilidad_implicita(cuota_decimal: float) -> float:
    """Convierte una cuota decimal en probabilidad implícita bruta (1/cuota)."""
    return 1 / _cuota_valida(cuota_decimal)


def calcular_poisson(k: int, lambda_param: float) -> float:
    """Devuelve P(X=k) para una variable de Poisson."""
    rate = float(lambda_param)
    if isinstance(k, bool) or not isinstance(k, int) or k < 0:
        raise ValueError("k debe ser un entero no negativo.")
    if not math.isfinite(rate) or rate < 0 or rate > _MAX_LAMBDA:
        raise ValueError(f"lambda debe estar entre 0 y {_MAX_LAMBDA}.")
    if rate == 0:
        return 1.0 if k == 0 else 0.0
    return math.exp(k * math.log(rate) - rate - math.lgamma(k + 1))


def _distribucion_poisson(rate: float, tolerance: float, max_score: int | None) -> list[float]:
    if not math.isfinite(rate) or rate < 0 or rate > _MAX_LAMBDA:
        raise ValueError(f"lambda debe estar entre 0 y {_MAX_LAMBDA}.")
    if max_score is not None and (
        isinstance(max_score, bool) or not isinstance(max_score, int) or max_score < 0
    ):
        raise ValueError("max_score debe ser None o un entero no negativo.")

    probabilities = [math.exp(-rate)]
    cumulative = probabilities[0]
    score = 0
    while (max_score is None and cumulative < 1 - tolerance) or (
        max_score is not None and score < max_score
    ):
        score += 1
        probabilities.append(probabilities[-1] * rate / score)
        cumulative += probabilities[-1]
        if score >= 2000:
            raise ValueError("No se pudo cerrar la cola de Poisson dentro del límite.")

    # Si se fija un máximo, la distribución se condiciona al rango representado
    # para que los tres resultados sigan sumando 1.
    mass = sum(probabilities)
    if mass <= 0 or not math.isfinite(mass):
        raise ValueError("No se pudo normalizar la distribución de Poisson.")
    return [value / mass for value in probabilities]


def estimar_probabilidades_poisson(
    exp_home: float,
    exp_away: float,
    max_score: int | None = None,
    tolerance: float = _EPSILON,
) -> dict[str, float]:
    """Estima 1X2 con Poisson independiente y normaliza la masa representada.

    Por defecto amplía dinámicamente el rango hasta que la probabilidad omitida
    sea inferior a tolerance; evita el truncamiento fijo que sesgaba el 1X2.
    """
    if not math.isfinite(tolerance) or not 0 < tolerance < 1:
        raise ValueError("tolerance debe estar estrictamente entre 0 y 1.")
    home = _distribucion_poisson(float(exp_home), tolerance, max_score)
    away = _distribucion_poisson(float(exp_away), tolerance, max_score)

    home_win = draw = away_win = 0.0
    for home_goals, p_home in enumerate(home):
        for away_goals, p_away in enumerate(away):
            joint = p_home * p_away
            if home_goals > away_goals:
                home_win += joint
            elif home_goals == away_goals:
                draw += joint
            else:
                away_win += joint

    total = home_win + draw + away_win
    if total <= 0:
        raise ValueError("La distribución conjunta no tiene masa de probabilidad.")
    return {
        "home_win": home_win / total,
        "draw": draw / total,
        "away_win": away_win / total,
    }


def estimar_probabilidad_elo(
    rating_a: float, rating_b: float, home_advantage: float = 0
) -> float:
    """Probabilidad Elo de A frente a B."""
    values = (float(rating_a), float(rating_b), float(home_advantage))
    if not all(math.isfinite(value) for value in values):
        raise ValueError("Los ratings y la ventaja deben ser finitos.")
    rating_diff = values[0] + values[2] - values[1]
    return 1 / (1 + 10 ** (-rating_diff / 400))


def calcular_probabilidades_sin_vig(cuotas: Mapping[str, float]) -> dict[str, float]:
    """Convierte cuotas decimales de un mismo operador en probabilidades sin margen."""
    if len(cuotas) < 2:
        raise ValueError("Se requieren al menos dos resultados para retirar el margen.")
    implied = {name: calcular_probabilidad_implicita(price) for name, price in cuotas.items()}
    total = sum(implied.values())
    if not math.isfinite(total) or total <= 0:
        raise ValueError("Las cuotas no producen probabilidades válidas.")
    return {name: value / total for name, value in implied.items()}


def calcular_probabilidades_consenso(
    cuotas_por_casa: Mapping[str, Mapping[str, float]],
) -> dict[str, float]:
    """Mediana de probabilidades sin margen de operadores con resultados completos."""
    if not cuotas_por_casa:
        raise ValueError("No hay cuotas de operadores para calcular consenso.")

    converted: list[dict[str, float]] = []
    expected_outcomes: set[str] | None = None
    for odds in cuotas_por_casa.values():
        if len(odds) < 2:
            continue
        outcome_set = set(odds)
        if expected_outcomes is None:
            expected_outcomes = outcome_set
        if outcome_set != expected_outcomes:
            continue
        try:
            converted.append(calcular_probabilidades_sin_vig(odds))
        except (ValueError, TypeError):
            continue

    if not converted:
        raise ValueError("No hay al menos un mercado completo y válido para el consenso.")
    medians = {
        outcome: median(book[outcome] for book in converted)
        for outcome in converted[0]
    }
    total = sum(medians.values())
    return {outcome: probability / total for outcome, probability in medians.items()}


def calcular_ev(probabilidad_estimada: float, cuota_ofrecida: float) -> float:
    """EV neto por unidad apostada (p * cuota - 1); 0.05 equivale a +5%."""
    probability = _probabilidad_valida(probabilidad_estimada)
    odds = _cuota_valida(cuota_ofrecida)
    return probability * odds - 1


def calcular_criterio_kelly(
    probabilidad_estimada: float,
    cuota_ofrecida: float,
    fraccion: float = 0.25,
    max_stake_pct: float = 2.0,
) -> float:
    """Stake fraccional de Kelly, expresado como porcentaje del bankroll y limitado."""
    probability = _probabilidad_valida(probabilidad_estimada)
    odds = _cuota_valida(cuota_ofrecida)
    fraction = float(fraccion)
    cap_pct = float(max_stake_pct)
    if not math.isfinite(fraction) or not 0 <= fraction <= 1:
        raise ValueError("La fracción Kelly debe estar entre 0 y 1.")
    if not math.isfinite(cap_pct) or cap_pct < 0:
        raise ValueError("El tope de stake debe ser finito y no negativo.")

    b = odds - 1
    full_kelly = (probability * odds - 1) / b
    if full_kelly <= 0:
        return 0.0
    return min(full_kelly * fraction * 100, cap_pct)


def evaluar_mercado(
    nombre_evento: str,
    opcion: str,
    probabilidad_estimada: float,
    cuota_ofrecida: float,
    min_ev: float = 0.02,
    kelly_fraction: float = 0.25,
    max_stake_pct: float = 2.0,
) -> dict[str, object]:
    ev = calcular_ev(probabilidad_estimada, cuota_ofrecida)
    threshold = float(min_ev)
    if not math.isfinite(threshold) or threshold < 0:
        raise ValueError("min_ev debe ser finito y no negativo.")
    stake_pct = (
        calcular_criterio_kelly(
            probabilidad_estimada, cuota_ofrecida, kelly_fraction, max_stake_pct
        )
        if ev >= threshold
        else 0.0
    )
    return {
        "evento": nombre_evento,
        "seleccion": opcion,
        "cuota": float(cuota_ofrecida),
        "probabilidad_estimada": float(probabilidad_estimada),
        "ev": ev,
        "ev_pct": ev * 100,
        "min_ev": threshold,
        "es_rentable": ev >= threshold,
        "stake_recomendado_pct": stake_pct,
    }
