import math

# --- MODELO 1: DISTRIBUCIÓN DE POISSON (Goles / Puntos) ---
def calcular_poisson(k, lambda_param):
    """Calcula la probabilidad puntual de que ocurran 'k' eventos con media 'lambda'."""
    return (math.pow(lambda_param, k) * math.exp(-lambda_param)) / math.factorial(k)

def estimar_probabilidades_poisson(exp_home, exp_away, max_score=5):
    """
    Calcula la matriz de probabilidades (Victoria Local, Empate, Victoria Visitante)
    y Over/Under según la expectativa de goles/puntos.
    """
    prob_home_win = 0.0
    prob_draw = 0.0
    prob_away_win = 0.0
    
    for h in range(max_score + 1):
        for a in range(max_score + 1):
            p = calcular_poisson(h, exp_home) * calcular_poisson(a, exp_away)
            if h > a:
                prob_home_win += p
            elif h == a:
                prob_draw += p
            else:
                prob_away_win += p
                
    return {
        "home_win": round(prob_home_win, 4),
        "draw": round(prob_draw, 4),
        "away_win": round(prob_away_win, 4)
    }

# --- MODELO 2: SISTEMA DE RATING ELO (Enfrentamiento Directo) ---
def estimar_probabilidad_elo(rating_a, rating_b, home_advantage=0):
    """
    Calcula la probabilidad esperada de victoria entre dos competidores usando Elo.
    """
    rating_diff = (rating_a + home_advantage) - rating_b
    prob_a = 1 / (1 + math.pow(10, -rating_diff / 400))
    return round(prob_a, 4)

# --- EVALUACIÓN DE VALOR ESPERADO (EV+) ---
def calcular_ev(probabilidad_estimada, cuota_ofrecida):
    if cuota_ofrecida <= 1 or probabilidad_estimada <= 0:
        return 0.0
    ev = (probabilidad_estimada * cuota_ofrecida) - 1
    return round(ev, 4)

def evaluar_mercado(nombre_evento, opcion, probabilidad_estimada, cuota_ofrecida):
    ev = calcular_ev(probabilidad_estimada, cuota_ofrecida)
    return {
        "evento": nombre_evento,
        "seleccion": opcion,
        "cuota": cuota_ofrecida,
        "probabilidad_estimada": probabilidad_estimada,
        "ev": ev,
        "es_rentable": ev > 0
    }
