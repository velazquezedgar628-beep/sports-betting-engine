from pathlib import Path
import pandas as pd


BASE_URL = "https://www.football-data.co.uk/mmz4281"


def descargar_temporada(
    league_code="E0",
    season_code="2526",
    output_dir="data/raw/football_data"
):
    """
    Descarga los datos históricos de Football-Data
    para una competición y temporada.
    """

    url = f"{BASE_URL}/{season_code}/{league_code}.csv"

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    file_path = output_path / f"{league_code}_{season_code}.csv"

    print(f"Descargando: {url}")

    try:
        df = pd.read_csv(url)

    except Exception as error:
        raise RuntimeError(
            f"No se pudo descargar o leer el archivo: {error}"
        )

    df.to_csv(file_path, index=False)

    print("Descarga completada.")
    print(f"Archivo: {file_path}")
    print(f"Partidos encontrados: {len(df)}")
    print(f"Columnas encontradas: {len(df.columns)}")

    return df


if __name__ == "__main__":
    descargar_temporada()
