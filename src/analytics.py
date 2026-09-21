import math

# --- MODELO 1: DISTRIBUCIÓN DE POISSON ---
def calcular_poisson(k, lambda_param):
    return (math.pow(lambda_param, k) * math.exp(-lambda_param)) / math.factorial(k)

def estimar_probabilidades_poisson(exp_home, exp_away, max_score=5):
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

# --- MODELO 2: RATING ELO ---
def estimar_probabilidad_elo(rating_a, rating_b, home_advantage=0):
    rating_diff = (rating_a + home_advantage) - rating_b
    prob_a = 1 / (1 + math.pow(10, -rating_diff / 400))
    return round(prob_a, 4)

# --- MODELO 3: GESTIÓN DE BANCA (CRITERIO DE KELLY) ---
def calcular_criterio_kelly(probabilidad_estimada, cuota_ofrecida, fraccion=0.25):
    """
    Calcula el porcentaje recomendado del bankroll utilizando el Criterio de Kelly Fraccionado.
    f* = (p * b - q) / b
    donde b = cuota - 1, p = prob_estimada, q = 1 - p
    """
    if cuota_ofrecida <= 1 or probabilidad_estimada <= 0:
        return 0.0
    
    b = cuota_ofrecida - 1
    p = probabilidad_estimada
    q = 1 - p
    
    f_kelly = (p * b - q) / b
    
    if f_kelly <= 0:
        return 0.0
        
    # Aplicar fracción de seguridad (ej. Fractional Kelly al 25% para mitigar varianza)
    stake_sugerido = f_kelly * fraccion
    return round(stake_sugerido * 100, 2)  # Retorna el % del bankroll

# --- EVALUACIÓN GENERAL DE MERCADO ---
def calcular_ev(probabilidad_estimada, cuota_ofrecida):
    if cuota_ofrecida <= 1 or probabilidad_estimada <= 0:
        return 0.0
    ev = (probabilidad_estimada * cuota_ofrecida) - 1
    return round(ev, 4)

def evaluar_mercado(nombre_evento, opcion, probabilidad_estimada, cuota_ofrecida):
    ev = calcular_ev(probabilidad_estimada, cuota_ofrecida)
    stake_pct = calcular_criterio_kelly(probabilidad_estimada, cuota_ofrecida) if ev > 0 else 0.0
    
    return {
        "evento": nombre_evento,
        "seleccion": opcion,
        "cuota": cuota_ofrecida,
        "probabilidad_estimada": probabilidad_estimada,
        "ev": ev,
        "es_rentable": ev > 0,
        "stake_recomendado_pct": stake_pct
    }
