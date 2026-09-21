from src.engine import procesar_evento_generico

def ejecucion_principal():
    print("Iniciando motor estadístico abstracto de apuestas...")
    procesar_evento_generico()
    print("Ejecución finalizada con éxito.")

if __name__ == "__main__":
    ejecucion_principal()
