import json
import os

def cargar_equipos(ruta_archivo="data/raw/teams.json"):
    """Lee y retorna la lista de equipos cargados en el sistema."""
    if not os.path.exists(ruta_archivo):
        raise FileNotFoundError(f"No se encontró el archivo de datos en: {ruta_archivo}")
        
    with open(ruta_archivo, "r", encoding="utf-8") as f:
        datos = json.load(f)
        
    return datos.get("teams", [])

if __name__ == "__main__":
    equipos = cargar_equipos()
    print(f"Equipos cargados correctamente: {len(equipos)}")
