from src.data_loader import cargar_equipos
from config import CONFIG

def analizar_cobertura_equipos():
    """Carga los equipos y muestra un resumen inicial."""
    equipos = cargar_equipos()
    print(f"--- MOTOR DE APUESTAS INICIADO ---")
    print(f"Deportes activos: {CONFIG['sports']}")
    print(f"Total de equipos registrados: {len(equipos)}\n")
    
    for eq in equipos:
        stats = eq.get("stats", {})
        print(f"Equipo: {eq['name']} | Victorias: {stats.get('wins', 0)} | Derrotas: {stats.get('losses', 0)}")

if __name__ == "__main__":
    analizar_cobertura_equipos()
