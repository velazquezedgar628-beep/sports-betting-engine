"""Evaluación de cuotas frente a una referencia de mercado sin margen."""
from __future__ import annotations

from typing import Any

from config import CONFIG
from src.analytics import evaluar_mercado


def procesar_evento_universal(
    evento_data: dict[str, Any],
    min_ev: float | None = None,
    kelly_fraction: float | None = None,
    max_stake_pct: float | None = None,
) -> list[dict[str, Any]]:
    """Evalúa cada precio de operador usando la probabilidad de otras casas."""
    threshold = CONFIG["risk_management"]["min_ev"] if min_ev is None else min_ev
    fraction = (
        CONFIG["risk_management"]["kelly_fraction"]
        if kelly_fraction is None
        else kelly_fraction
    )
    stake_cap = (
        CONFIG["risk_management"]["max_stake_pct"]
        if max_stake_pct is None
        else max_stake_pct
    )

    evaluated: list[dict[str, Any]] = []
    for market in evento_data.get("mercados", []):
        probability = market.get("probabilidad_estimada")
        if probability is None:
            # Nunca asignar una probabilidad neutra arbitraria a un mercado sin datos.
            continue
        result = evaluar_mercado(
            nombre_evento=evento_data.get("nombre_evento", "Evento"),
            opcion=market.get("opcion_nombre", "Selección"),
            probabilidad_estimada=probability,
            cuota_ofrecida=market.get("cuota_ofrecida"),
            min_ev=threshold,
            kelly_fraction=fraction,
            max_stake_pct=stake_cap,
        )
        result["casa_apuestas"] = market.get("casa_apuestas")
        result["probabilidad_origen"] = market.get(
            "probabilidad_origen", evento_data.get("tipo_probabilidad")
        )
        result["es_referencia_de_mercado"] = True
        evaluated.append(result)
    return evaluated
