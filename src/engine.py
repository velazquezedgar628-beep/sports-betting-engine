from src.data_loader import cargar_equipos
from src.analytics import evaluar_partido
from config import CONFIG

def analizar_cobertura_equipos():
    equipos = cargar_equipos()
    print("--- MOTOR DE APUESTAS INICIADO ---")
    print(f"Deportes activos: {CONFIG['sports']}")
    print(f"Total de equipos registrados: {len(equipos)}\n")
    
    if len(equipos) >= 2:
        eq1 = equipos[0]["name"]
        eq2 = equipos[1]["name"]
        
        # Simulación de evaluación con cuota y probabilidad estimada
        resultado = evaluar_partido(eq1, eq2, prob_a=0.55, cuota_a=2.10)
        print("Análisis de prueba:")
        print(f"Partido: {resultado['partido']}")
        print(f"Cuota: {resultado['cuota']} | Valor Esperado (EV): {resultado['ev']}")
        print(f"¿Es rentable apostar?: {resultado['apostar']}\n")

if __name__ == "__main__":
    analizar_cobertura_equipos()
