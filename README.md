# Proyecto Esports - Predictor LoL & Valorant

Aplicacion de prediccion y recomendacion para esports competitivos: League of Legends y Valorant.

## Funcionalidades

- **Recoleccion de datos**: consume la Riot Games API para obtener datos de partidas, jugadores y composiciones
- **Prediccion de draft (LoL)**: recomienda el mejor campeon segun el estado del draft
- **Recomendacion de builds (LoL)**: sugiere items y runas optimos
- **Prediccion de composicion (Valorant)**: recomienda agentes segun mapa y composicion parcial
- **Probabilidad de victoria**: estima las probabilidades de ganar para ambas composiciones

## Stack Tecnologico

| Componente | Tecnologia |
|------------|-----------|
| Backend | FastAPI + Uvicorn |
| Base de datos | SQLite (dev) / PostgreSQL (prod) |
| ORM | SQLAlchemy 2.0 + Alembic |
| ML | scikit-learn, XGBoost |
| Frontend | Streamlit |
| API externa | Riot Games API |

## Instalacion

```bash
# Clonar el repositorio
git clone https://github.com/carlos-esplaa/Proyecto_esports.git
cd Proyecto_esports

# Crear entorno virtual
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/Mac

# Instalar dependencias
pip install -r requirements.txt

# Configurar variables de entorno
cp .env.example .env
# Editar .env con tu API key de Riot Games
```

## Uso

### Backend API
```bash
uvicorn app.main:app --reload
```
Accede a la documentacion en `http://localhost:8000/docs`

### Recolectar datos
```bash
python -m data_pipeline.etl
```

### Entrenar modelos ML
```bash
python -m app.ml.train
```

### Frontend Streamlit
```bash
streamlit run frontend/app.py
```

## Estructura del Proyecto

```
Proyecto_esports/
├── app/                    # Backend FastAPI
│   ├── api/v1/endpoints/   # Endpoints REST
│   ├── models/             # Modelos SQLAlchemy
│   ├── schemas/            # Schemas Pydantic
│   ├── services/           # Logica de negocio
│   ├── ml/                 # Modelos de Machine Learning
│   └── db/                 # Configuracion base de datos
├── data_pipeline/          # ETL y recoleccion de datos
├── frontend/               # Interfaz Streamlit
├── tests/                  # Tests
└── notebooks/              # Notebooks de exploracion
```

## API Endpoints

- `GET /api/v1/lol/champions` - Lista de campeones con estadisticas
- `POST /api/v1/predict/lol/draft` - Prediccion de draft
- `POST /api/v1/predict/lol/winrate` - Probabilidad de victoria LoL
- `GET /api/v1/val/agents` - Lista de agentes Valorant
- `POST /api/v1/predict/val/composition` - Prediccion de composicion Valorant
