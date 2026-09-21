from src.data_loader import cargar_datos_evento, normalizar_metricas
from src.analytics import evaluar_mercado
from config import CONFIG

def procesar_evento_generico(ruta_archivo=None):
    print("--- MOTOR ESTADÍSTICO Y PROYECTIVO INICIADO ---")
    print(f"Deportes configurados: {CONFIG['sports']}\n")
    
    # Evaluación de prueba genérica
    resultado = evaluar_mercado(
        nombre_evento="Evento Genérico / Cualquier Deporte",
        opcion="Local / Opción 1",
        probabilidad_estimada=0.60,
        cuota_ofrecida=1.85
    )
    
    print("Análisis de prueba dinámica:")
    print(f"Evento: {resultado['evento']}")
    print(f"Selección: {resultado['seleccion']}")
    print(f"Cuota: {resultado['cuota']} | Probabilidad: {resultado['probabilidad_estimada']}")
    print(f"Valor Esperado (EV): {resultado['ev']}")
    print(f"¿Apuesta Rentable?: {resultado['es_rentable']}\n")

if __name__ == "__main__":
    procesar_evento_generico()
