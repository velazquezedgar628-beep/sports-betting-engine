# Sports Betting Engine

Motor de análisis de cuotas actuales. Compara precios de varios operadores con la mediana de sus probabilidades implícitas sin margen. La salida es una referencia relativa al mercado, **no un pronóstico independiente ni una garantía de ganancia**.

## Requisitos

- Python 3.10+
- Una clave de [The Odds API](https://the-odds-api.com/). El plan gratuito anuncia 500 créditos mensuales; cada consulta consume créditos según región y mercado.

## Configuración segura

La clave nunca debe guardarse en el código ni subirse a GitHub. En PowerShell, define la variable solo para la terminal actual:

```powershell
$env:ODDS_API_KEY = "tu-clave"
```

Opcionalmente, define el deporte y la región:

```powershell
$env:ODDS_SPORT_KEY = "soccer_epl"
$env:ODDS_REGION = "eu"
```

La región selecciona las casas que el proveedor puede devolver; el soporte de operadores varía por deporte y temporada.

## Instalar y ejecutar

```powershell
python -m pip install -r requirements.txt
python main.py --list-sports
python main.py --sport soccer_epl --region eu --market h2h
```

Usa la clave de deporte devuelta por `--list-sports`, por ejemplo `basketball_nba`. La primera versión integra el mercado principal `h2h` (ganador / 1X2); no simula partidos ni cuotas cuando la API falla o falta la clave.

## Cómo se calculan las cifras

- **Poisson 1X2:** amplía automáticamente los marcadores hasta cubrir la cola de probabilidad; el resultado se normaliza para sumar 100%. Los lambdas deben provenir de datos fiables antes de tratarlos como pronóstico.
- **Probabilidad de referencia:** retira el margen de cada operador y toma la mediana de las probabilidades de las otras casas disponibles para ese evento.
- **EV:** (p 	imes cuota - 1), como retorno neto esperado por unidad según esa referencia. El umbral de configuración de 2% se aplica antes de etiquetar una señal positiva.
- **Kelly:** fracción del 25%, limitada a un máximo de 2% de banca. Es un cálculo ilustrativo y no una recomendación personalizada.

Sin cuotas comparables de otro operador, el motor no genera una probabilidad por defecto ni una señal EV.

## Validar cálculos y normalización

```powershell
python -m unittest discover -s tests -v
```

Las pruebas usan datos simulados fijos y no consumen créditos de API. Para probar datos en vivo, configura `ODDS_API_KEY` y ejecuta el comando de ejemplo.

## Estructura

- `src/analytics.py`: Poisson, retiro de margen, consenso, EV y Kelly.
- `src/api_client.py`: cliente The Odds API v4 y normalización.
- `src/engine.py`: evaluación de señales con los parámetros configurados.
- `main.py`: interfaz de línea de comandos.
