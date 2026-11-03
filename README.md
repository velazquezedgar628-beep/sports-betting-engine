# PULSE — InsideSports

**Feel the game.** PULSE es una plataforma de inteligencia deportiva que reúne cuotas actuales y probabilidades de referencia para ayudar a leer cada partido con claridad. Compara precios entre operadores y resume señales del mercado en una experiencia fácil de consultar. La salida es una referencia relativa al mercado, **no un pronóstico independiente ni una garantía de ganancia**.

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

### Alcance de la demo gratuita

La demo consulta bajo demanda cinco deportes con cobertura en The Odds API: fútbol, críquet, baloncesto, tenis y béisbol. El catálogo muestra las competiciones que ofrece el proveedor para esos deportes; las que estén fuera de temporada se identifican y no se pueden consultar hasta que vuelvan a tener cuotas. No existe una clasificación mundial única de popularidad; esta selección prioriza audiencia amplia y cobertura disponible en el feed.

Cada consulta se hace al elegir una competición o pulsar **Consultar datos actuales**. El backend conserva la respuesta solo en memoria durante 60 segundos para no repetir solicitudes idénticas; no se escribe en SQLite ni se mantiene historial permanente. La demo no consulta todos los torneos a la vez ni ejecuta sondeos en segundo plano, para proteger la cuota gratuita. El catálogo se actualiza en memoria cada hora. La clave del proveedor solo vive en el servidor.

Las probabilidades mostradas son consenso de mercado sin margen, calculado con las otras casas que ofrecen el mismo mercado y línea. Son una referencia estadística derivada de cuotas, no un pronóstico independiente ni una garantía de valor. La cuota puede cambiar entre la consulta y su verificación en la casa.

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

## Base de inteligencia (no activada en la demo)

El repositorio conserva módulos experimentales para futuras fuentes, modelos y evaluación. La aplicación web de demostración no los ejecuta y no guarda historial. La estructura prevista es:

```mermaid
flowchart LR
    A[APIs, archivos y feeds autorizados] --> B[Conectores por fuente]
    B --> C[Contrato canónico y validación]
    C --> D[(Índice histórico + snapshots)]
    D --> E[Búsqueda y tendencias]
    D --> F[Modelos por deporte]
    F --> G[Evaluación temporal y registro de versiones]
    E --> H[API del backend]
    G --> H
    H --> I[Dashboard]
```

- `src/intelligence/contracts.py` define el formato común de fuente y registro.
- `src/intelligence/registry.py` permite registrar conectores independientes.
- `src/intelligence/sources.py` define conectores para fuentes; antes de habilitar cada uno hay que comprobar su licencia y condiciones de uso.
- `src/intelligence/pipeline.py` coordina la ingesta y registra ejecuciones exitosas o fallidas.
- `src/intelligence/store.py` persiste eventos, resultados y snapshots de cuotas en SQLite, con índices para consultas rápidas y deduplicación de resultados.
- `src/intelligence/trends.py` detecta movimientos observados de cuotas en una ventana temporal.
- `src/intelligence/modeling.py` define contratos de modelos por deporte y evaluación cronológica walk-forward con Brier y log-loss, sin mezclar futuro con pasado.
- `model_registry` y `model_forecasts` conservan la versión del modelo, su periodo de entrenamiento, métricas y predicciones emitidas para poder auditar y comparar.

El almacenamiento SQLite y las herramientas de ingesta permanecen disponibles solo para desarrollo futuro; no forman parte del flujo web de la demo. No se necesitan ni se ejecutan para ver datos actuales.

```powershell
# Las herramientas CLI de almacenamiento histórico están fuera del flujo de demo.
# Para consultar cuotas actuales, usa la web o el cliente principal.
python main.py --sport soccer_epl --region eu --market h2h
```

La web expone `/api/status`, `/api/sports`, `/api/events` y `/api/search`. Las dos últimas consultan cuotas del proveedor de forma puntual y usan una caché temporal de proceso de 60 segundos; las respuestas no se guardan como snapshots.

Esto es una base de inteligencia, no un modelo ya entrenado: cada deporte necesita históricos suficientes, resultados correctamente asociados y evaluación fuera de muestra antes de mostrar pronósticos. La publicación actual de GitLab Pages es solo estática; estos endpoints funcionan al ejecutar Flask localmente o desplegar el backend. No se rastrean indiscriminadamente sitios, blogs o casas de apuestas. Cada fuente nueva requiere un conector compatible que respete sus APIs, licencias, permisos y límites; los alias entre proveedores deben revisarse para no fusionar entidades incorrectas. SQLite sirve para empezar en local; para despliegue multiusuario con volumen, convendrá pasar el almacenamiento a PostgreSQL y ejecutar la ingesta en tareas programadas.

## Estructura

- `src/analytics.py`: Poisson, retiro de margen, consenso, EV y Kelly.
- `src/api_client.py`: cliente The Odds API v4 y normalización de mercados disponibles.
- `src/tickets.py`: evaluación de tickets simples y combinados con controles de correlación.
- `src/engine.py`: evaluación de señales con los parámetros configurados.
- `src/intelligence/`: conectores, almacenamiento, índice, tendencias y evaluación temporal de modelos.
- `main.py`: interfaz de línea de comandos.
