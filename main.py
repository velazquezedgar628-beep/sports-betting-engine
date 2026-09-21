from src.engine import procesar_evento_universal

def ejecucion_principal():
    print("Iniciando motor estadístico abstracto de apuestas estilo Bet365...\n")
    
    # Evento de prueba multideporte
    evento_ejemplo = {
        "deporte": "futbol",
        "pais": "Inglaterra",
        "liga": "Premier League",
        "nombre_evento": "Arsenal vs Chelsea",
        "mercados": [
            {"opcion": "Victoria Local (Arsenal)", "probabilidad_estimada": 0.58, "cuota_ofrecida": 1.95},
            {"opcion": "Over 2.5 Goles", "probabilidad_estimada": 0.62, "cuota_ofrecida": 1.75}
        ]
    }
    
    procesar_evento_universal(evento_ejemplo)
    print("\nEjecución finalizada con éxito.")

if __name__ == "__main__":
    ejecucion_principal()
