"""Cálculo genérico de tickets simples y combinados, válido para cualquier deporte."""
from __future__ import annotations

from collections import Counter
from math import prod
from typing import Any

from src.analytics import calcular_ev, calcular_probabilidad_implicita


def evaluar_ticket(
    selecciones: list[dict[str, Any]],
    cuota_ticket: float | None = None,
    probabilidad_conjunta: float | None = None,
) -> dict[str, Any]:
    """Evalúa la probabilidad estimada de un ticket.

    Si las piernas son de eventos distintos, multiplica sus probabilidades bajo
    independencia. Si repiten evento, exige una probabilidad conjunta explícita
    para evitar tratar resultados correlacionados como independientes.
    """
    if not selecciones:
        raise ValueError("El ticket debe incluir al menos una selección.")

    odds = [float(item["cuota_decimal"]) for item in selecciones]
    implied_each = [calcular_probabilidad_implicita(price) for price in odds]
    combined_odds = float(cuota_ticket) if cuota_ticket is not None else prod(odds)
    raw_ticket_probability = calcular_probabilidad_implicita(combined_odds)

    supplied_joint = probabilidad_conjunta is not None
    if supplied_joint:
        # Validación de rango reutilizando la función EV con cuota válida.
        joint_probability = calcular_ev(probabilidad_conjunta, combined_odds)
        joint_probability = (joint_probability + 1) / combined_odds
        probability_source = "probabilidad conjunta suministrada"
        independent = False
    else:
        event_ids = [
            str(item.get("event_id") or item.get("nombre_evento") or "").strip().casefold()
            for item in selecciones
        ]
        known_events = [event_id for event_id in event_ids if event_id]
        repeated_event = any(count > 1 for count in Counter(known_events).values())
        if repeated_event:
            joint_probability = None
            probability_source = "requiere modelo conjunto: hay selecciones del mismo evento"
            independent = False
        else:
            probabilities = [item.get("probabilidad_estimada") for item in selecciones]
            if any(probability is None for probability in probabilities):
                joint_probability = None
                probability_source = "faltan probabilidades estimadas por selección"
                independent = False
            else:
                joint_probability = prod(float(value) for value in probabilities)
                # calcular_ev valida que el resultado permanezca entre 0 y 1.
                calcular_ev(joint_probability, combined_odds)
                probability_source = "producto de probabilidades, asumiendo independencia"
                independent = True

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
            "La cuota inversa incluye el margen de la casa. Las probabilidades "
            "estimadas deben venir de modelos o mercados comparables."
        ),
    }
