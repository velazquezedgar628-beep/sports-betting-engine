"""Comandos controlados de ingesta; no se exponen como endpoints públicos."""
from __future__ import annotations

import argparse
import json

from src.intelligence.pipeline import IngestionPipeline
from src.intelligence.registry import SourceRegistry
from src.intelligence.sources import FootballDataSource, OddsApiSource
from src.intelligence.store import IntelligenceStore


def main() -> None:
    parser = argparse.ArgumentParser(description="Carga datos deportivos al índice local.")
    commands = parser.add_subparsers(dest="command", required=True)
    odds = commands.add_parser("odds", help="Guardar snapshots de cuotas actuales.")
    odds.add_argument("--sport-key", default="soccer_epl")
    odds.add_argument("--region", default="eu")
    odds.add_argument("--markets", default="h2h")
    historical = commands.add_parser("football-data", help="Importar resultados históricos de fútbol.")
    historical.add_argument("--league-code", default="E0")
    historical.add_argument("--season-code", required=True)
    historical.add_argument("--output-dir", default="data/raw/football_data")
    commands.add_parser("overview", help="Mostrar cobertura y últimas ejecuciones de fuentes.")
    args = parser.parse_args()

    store = IntelligenceStore()
    if args.command == "overview":
        print(json.dumps(store.overview(), ensure_ascii=False, indent=2))
        return
    registry = SourceRegistry()
    registry.register(OddsApiSource())
    registry.register(FootballDataSource())
    pipeline = IngestionPipeline(registry, store)
    if args.command == "odds":
        result = pipeline.ingest(
            "the_odds_api", sport_key=args.sport_key, region=args.region, markets=args.markets
        )
    else:
        result = pipeline.ingest(
            "football_data", league_code=args.league_code,
            season_code=args.season_code, output_dir=args.output_dir,
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
