"""Punto de entrada para consultar eventos y cuotas actuales."""
from __future__ import annotations

import argparse
from datetime import datetime

from config import CONFIG
from src.api_client import OddsAPIClient, OddsAPIError
from src.engine import procesar_evento_universal


def crear_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Analiza cuotas actuales contra consenso sin margen de mercado."
    )
    parser.add_argument(
        "--sport",
        default=CONFIG["odds_api"]["sport_key"],
        help="Clave de deporte de The Odds API, por ejemplo soccer_epl o basketball_nba.",
    )
    parser.add_argument(
        "--region",
        default=CONFIG["odds_api"]["region"],
        help="Región de operadores: us, us2, uk, eu o au.",
    )
    parser.add_argument(
        "--market",
        default=CONFIG["odds_api"]["market"],
        help="Mercado soportado (por defecto h2h).",
    )
    parser.add_argument(
        "--list-sports",
        action="store_true",
        help="Lista las claves de deportes disponibles en el proveedor.",
    )
    return parser


def ejecucion_principal(argv: list[str] | None = None) -> int:
    args = crear_parser().parse_args(argv)
    client = OddsAPIClient()
    try:
        if args.list_sports:
            for sport in client.obtener_deportes():
                if sport.get("active"):
                    print(f"{sport.get('key')} — {sport.get('title')}")
            return 0

        events = client.obtener_cuotas_evento(
            deporte=args.sport, region=args.region, mercados=args.market
        )
        if not events:
            print("El proveedor no devolvió eventos para esos filtros.")
            return 0

        print(
            f"Eventos recibidos: {len(events)} | fuente: The Odds API | "
            f"mercado: {args.market} | región de cuotas: {args.region}"
        )
        for event in events:
            print(
                f"\n{event['nombre_evento']} | {event['liga']} | "
                f"inicio UTC: {event.get('inicio') or 'no informado'}"
            )
            results = procesar_evento_universal(event)
            if not results:
                print(
                    "Sin comparación disponible: se necesitan cuotas de al menos "
                    "dos operadores con el mismo mercado."
                )
                continue
            for result in results:
                ev_mark = "REFERENCIA +" if result["es_rentable"] else "SIN UMBRAL"
                print(
                    f"{ev_mark} | {result['seleccion']} | {result['casa_apuestas']} "
                    f"@ {result['cuota']:.2f} | referencia "
                    f"{result['probabilidad_estimada']:.1%} | EV "
                    f"{result['ev_pct']:+.2f}% | stake cap "
                    f"{result['stake_recomendado_pct']:.2f}%"
                )

        if client.last_usage:
            print(
                "\nCréditos API: usados en última consulta "
                f"{client.last_usage.get('last', '?')}; restantes "
                f"{client.last_usage.get('remaining', '?')}."
            )
        print(
            "\nLas probabilidades comparan operadores; no son un modelo "
            "independiente del resultado ni una garantía."
        )
        return 0
    except OddsAPIError as exc:
        print(f"Error de datos: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(ejecucion_principal())
