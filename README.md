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

Usa la clave de deporte devuelta por `--list-sports`, por ejemplo `basketball_nba`. El cliente acepta cualquier clave de deporte y uno o varios mercados que soporte el proveedor (por ejemplo `h2h`, `spreads`, `totals`). La cobertura depende del deporte, la temporada, la región y la casa; el proveedor no ofrece todos los mercados para todos los eventos.

## Sitio web conectado a datos

La página se sirve desde el backend Flask. El navegador nunca recibe `ODDS_API_KEY`; el servidor la lee de su entorno y consulta The Odds API.

### Ejecutar en local (PowerShell)

```powershell
python -m pip install -r requirements.txt
$env:ODDS_API_KEY = "tu-clave"
python app.py
```

Abre [http://127.0.0.1:8000](http://127.0.0.1:8000). No guardes la clave en `index.html`, en archivos versionados ni en mensajes. Para una vista de demostración sin servidor ni clave, abre `outputs/sports-betting-engine-preview.html`; esa modalidad usa datos de muestra.

### Despliegue en Render

El archivo `render.yaml` prepara un servicio web gratuito. En Render conecta el repositorio privado y crea el servicio desde ese Blueprint. En **Environment**, agrega `ODDS_API_KEY` como valor secreto y vuelve a desplegar; no lo agregues al YAML ni al repositorio. Render puede detener los servicios gratuitos tras inactividad, así que la primera carga puede tardar. La clave y las cuotas deben configurarse antes de que el buscador pueda mostrar datos actuales.

### Alcance y consumo

El buscador consulta eventos de la competición elegida. La lista de competiciones se obtiene del proveedor; cuotas y eventos disponibles cambian por deporte, temporada y región. La página no consulta todos los torneos simultáneamente para evitar consumir créditos innecesariamente. El backend conserva la respuesta por cinco minutos. Las probabilidades mostradas son referencias de mercado, no pronósticos independientes.

## Continuar en GitLab Free y publicar la demo

El archivo `.gitlab-ci.yml` prepara GitLab Pages para publicar `index.html`. El repositorio puede permanecer privado y la web puede configurarse para que sea visible para todos.

1. Crea una cuenta en [GitLab.com](https://gitlab.com/).
2. Ve a **Create new → New project/repository → Import project → GitHub**.
3. Autoriza GitLab con tu cuenta GitHub y selecciona `sports-betting-engine`. GitLab importará el repositorio privado y su historial.
4. En GitLab, abre **Build → Pipelines** y espera a que termine la publicación.
5. En **Deploy → Pages**, consulta la dirección `gitlab.io). Si quieres que la web sea pública mientras el código queda privado, configura Pages para que el acceso de la web sea **Everyone**.

La web de Pages es una demostración estática con equipos y eventos de ejemplo. GitLab Pages no ejecuta el servidor Flask ni guarda la clave de The Odds API. Para cuotas reales, ejecuta el backend localmente o despliega el servidor y guarda la clave en el panel seguro del proveedor.

## Cómo se calculan las cifras

- **Poisson 1X2:** amplía automáticamente los marcadores hasta cubrir la cola de probabilidad; el resultado se normaliza para sumar 100%. Los lambdas deben provenir de datos fiables antes de tratarlos como pronóstico.
- **Probabilidad de referencia:** retira el margen de cada operador y toma la mediana de las probabilidades de las otras casas disponibles para el mismo mercado y línea.
- **Tickets combinados:** `src/tickets.py` calcula cuotas combinadas e implícitas, EV cuando hay estimaciones por selección y una combinación independiente solo si cada evento está identificado de forma distinta. Para selecciones correlacionadas del mismo evento exige una probabilidad conjunta explícita.
- **EV:** (p 	imes cuota - 1), como retorno neto esperado por unidad según esa referencia. El umbral de configuración de 2% se aplica antes de etiquetar una señal positiva.
- **Kelly:** fracción del 25%, limitada a un máximo de 2% de banca. Es un cálculo ilustrativo y no una recomendación personalizada.

Sin cuotas comparables de otro operador, el motor no genera una probabilidad por defecto ni una señal EV. Las probabilidades sin margen son una referencia derivada del mercado, no un modelo propio entrenado para predecir resultados. El repositorio todavía no incluye modelos calibrados por deporte ni una conexión visual entre estos cálculos y la página web.

## Validar cálculos y normalización

```powershell
python -m unittest discover -s tests -v
```

Las pruebas usan datos simulados fijos y no consumen créditos de API. Para probar datos en vivo, configura `ODDS_API_KEY` y ejecuta el comando de ejemplo.

## Estructura

- `src/analytics.py`: Poisson, retiro de margen, consenso, EV y Kelly.
- `src/api_client.py`: cliente The Odds API v4 y normalización de mercados disponibles.
- `src/tickets.py`: evaluación de tickets simples y combinados con controles de correlación.
- `src/engine.py`: evaluación de señales con los parámetros configurados.
- `main.py`: interfaz de línea de comandos.
