"""Cálculo genérico de tickets simples y combinados, válido para cualquier deporte."""
from __future__ import annotations

from collections import Counter
from math import isfinite, prod
from typing import Any

from src.analytics import (
    calcular_ev,
    calcular_probabilidad_implicita,
)


def _validar_probabilidad(value: Any) -> float:
    try:
        probability = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("Cada probabilidad estimada debe ser numérica.") from exc
    if not isfinite(probability) or not 0 <= probability <= 1:
        raise ValueError("Cada probabilidad estimada debe estar entre 0 y 1.")
    return probability


def evaluar_ticket(
    selecciones: list[dict[str, Any]],
    cuota_ticket: float | None = None,
    probabilidad_conjunta: float | None = None,
) -> dict[str, Any]:
    """Evalúa un ticket sin atribuir independencia a selecciones desconocidas.

    Multiplica probabilidades solamente si cada selección pertenece a un evento
    identificado distinto. Selecciones del mismo evento requieren una probabilidad
    conjunta calculada por un modelo que represente su correlación.
    """
    if not isinstance(selecciones, list) or not selecciones:
        raise ValueError("El ticket debe incluir al menos una selección.")
    if any(not isinstance(item, dict) for item in selecciones):
        raise ValueError("Cada selección del ticket debe ser un objeto.")

    try:
        odds = [float(item["cuota_decimal"]) for item in selecciones]
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Cada selección necesita una cuota decimal numérica.") from exc
    implied_each = [calcular_probabilidad_implicita(price) for price in odds]
    try:
        combined_odds = (
            float(cuota_ticket)
            if cuota_ticket is not None
            else prod(odds)
        )
    except (TypeError, ValueError) as exc:
        raise ValueError("La cuota del ticket debe ser numérica.") from exc
    raw_ticket_probability = calcular_probabilidad_implicita(combined_odds)

    if probabilidad_conjunta is not None:
        joint_probability = _validar_probabilidad(probabilidad_conjunta)
        probability_source = "probabilidad conjunta suministrada"
        independent = False
    else:
        probabilities_raw = [item.get("probabilidad_estimada") for item in selecciones]
        if any(value is None for value in probabilities_raw):
            joint_probability = None
            probability_source = "faltan probabilidades estimadas por selección"
            independent = False
        else:
            probabilities = [_validar_probabilidad(value) for value in probabilities_raw]
            event_ids = [
                str(item.get("event_id") or item.get("nombre_evento") or "")
                .strip()
                .casefold()
                for item in selecciones
            ]
            repeated_event = any(count > 1 for count in Counter(event_ids).values())
            unknown_event = any(not event_id for event_id in event_ids)
            if repeated_event:
                joint_probability = None
                probability_source = (
                    "requiere modelo conjunto: hay selecciones del mismo evento"
                )
                independent = False
            elif unknown_event and len(selecciones) > 1:
                joint_probability = None
                probability_source = (
                    "no se puede asumir independencia: faltan identificadores de evento"
                )
                independent = False
            else:
                joint_probability = prod(probabilities)
                probability_source = (
                    "producto de probabilidades, asumiendo independencia entre eventos"
                )
                independent = len(selecciones) > 1

    expected_value = (
        calcular_ev(joint_probability, combined_odds)
        if joint_probability is not None
        else None
    )
    return {
        "cantidad_selecciones": len(selecciones),
        "cuotas_individuales": odds,
        "probabilidades_implicitas_brutas_por_seleccion": implied_each,
        "cuota_combinada": combined_odds,
        "probabilidad_implicita_bruta_del_ticket": raw_ticket_probability,
        "probabilidad_estimada_del_ticket": joint_probability,
        "probabilidad_origen": probability_source,
        "asume_independencia": independent,
        "ev_estimado": expected_value,
        "ev_estimado_pct": expected_value * 100 if expected_value is not None else None,
        "advertencia": (
            "La cuota inversa incluye el margen de la casa. La probabilidad estimada "
            "depende de la calidad del modelo y de cómo trate la correlación."
        ),
    }
