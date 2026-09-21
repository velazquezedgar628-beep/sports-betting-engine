from src.engine import analizar_cobertura_equipos

def ejecucion_principal():
    print("Iniciando sistema de análisis de apuestas...")
    analizar_cobertura_equipos()
    print("Ejecución finalizada con éxito.")

if __name__ == "__main__":
    ejecucion_principal()
