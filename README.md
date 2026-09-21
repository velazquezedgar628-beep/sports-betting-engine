# Sports Betting Engine

Motor de análisis de apuestas deportivas orientado a la identificación de apuestas de valor esperable positivo (EV+).

## Estructura del Proyecto
sports-betting-engine/
├── data/
│   └── raw/
│       └── teams.json       # Datos base de equipos
├── src/
│   ├── analytics.py         # Cálculo de probabilidades y EV
│   ├── data_loader.py       # Carga de datos
│   └── engine.py            # Lógica principal del motor
├── config.py                # Configuración global
├── main.py                  # Punto de entrada ejecutable
└── requirements.txt         # Dependencias del proyecto
## Ejecución

1. Instalar dependencias:
   `pip install -r requirements.txt`

2. Ejecutar el motor:
   `python main.py`
