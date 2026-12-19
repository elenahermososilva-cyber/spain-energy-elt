# Proyecto 1: pipeline ELT batch con Airflow + dbt

Propuesta de alcance (19 dic 2026). Objetivo: un proyecto pequeño pero "de verdad", que un recruiter entienda en 30 segundos leyendo el README y que demuestre orquestación, modelado, calidad de datos, Docker y CI.

---

## 1. Fuente de datos (elige una)

| | A. Red Eléctrica (REE) + Open-Meteo **(recomendada)** | B. NYC Taxi (TLC) | C. Calidad del aire de Madrid |
|---|---|---|---|
| Qué es | Demanda, generación por tecnología y precios de la electricidad en España ([REData API](https://www.ree.es/es/apidatos)), cruzado con clima diario/horario (Open-Meteo, gratis, sin API key) | Viajes de taxi publicados en Parquet cada mes | Mediciones horarias por estación (portal de datos abiertos de Madrid) |
| API key | No | No (descarga de ficheros) | No |
| Volumen | Moderado: series horarias de varios widgets, años de histórico → decenas o cientos de miles de filas | Muy alto: millones de filas al mes | Medio |
| Carga incremental | Natural: un día por ejecución, con backfill histórico | Mensual (poco "diario") | Diaria/mensual, según el fichero |
| Pros | Original y local; encaja con clientes de energía de Accenture; JSON anidado (buena práctica de *staging*); varias fuentes que cruzar en *intermediate* (demanda vs temperatura, % renovable vs precio) | Volumen grande; muy conocido | Tema cercano; buen cruce con clima |
| Contras | El volumen no es "big data" (no importa aquí: eso lo cubren los proyectos 2 y 3); la API no documenta límites de uso, hay que gestionar reintentos | Es el dataset más repetido en portfolios; Postgres en portátil sufre con el volumen | Formatos de fichero menos estables, más limpieza y menos "pipeline" |

**Mi recomendación: A.** Diferencia tu portfolio, tiene historia de negocio ("¿cuánto pesa la renovable y cómo afecta al precio y a la demanda según el clima?") y obliga a resolver problemas reales: paginación por fechas, idempotencia, backfill, JSON anidado y joins entre fuentes.

Ejemplo de llamada REE (diaria, sin key):
`https://apidatos.ree.es/es/datos/balance/balance-electrico?start_date=2024-01-01T00:00&end_date=2024-01-31T23:59&time_trunc=day`
Categorías: `balance`, `demanda`, `generacion`, `intercambios`, `transporte`, `mercados`; `time_trunc` = hour/day/month/year.

---

## 2. Arquitectura objetivo

```
REE API ─┐                    Airflow (Docker, LocalExecutor)
         ├─► ingest (Python) ─► landing zone ─► Postgres "raw" ─► dbt: staging ─► intermediate ─► marts
Open-Meteo┘   requests + retry   data/raw/...      JSONB + metadatos    (tests + docs)                       │
                                  (JSON por fecha)                                                         ▼
                                                                                       consultas / dashboard opcional
```

- **Ingesta (Python puro, en un paquete `src/`)**: una función por fuente que descarga un rango de fechas, guarda el JSON crudo en una "landing zone" particionada por fecha (`data/raw/ree/<widget>/date=YYYY-MM-DD.json`, imita un data lake / ADLS) y lo carga en `raw.*` como JSONB con columnas de metadatos (`_ingested_at`, `_source_date`). **Idempotente**: re-ejecutar un día lo reemplaza, no lo duplica.
- **Almacén: Postgres** (contenedor propio, separado de la metadata de Airflow). Es el estándar, Airflow ya lo usa y enlaza con Azure Database for PostgreSQL. DuckDB sería más ligero, pero Postgres se parece más a lo que verás en un cliente.
- **Orquestación: Airflow 3.x** en Docker Compose con LocalExecutor (sin Celery ni Redis: más simple). Dos DAGs: `ingest_*` diario con `catchup` para backfill, y `transform_dbt` que se dispara por **Assets** cuando la ingesta termina (data-aware scheduling, novedad buena de mencionar en entrevista).
- **Transformación: dbt-core + dbt-postgres**
  - `staging`: aplanar JSONB, tipar, renombrar; 1 modelo por fuente/tabla.
  - `intermediate`: unir demanda + generación + precio + clima por fecha/hora.
  - `marts`: `fct_energy_daily` (o horaria), `dim_date`, `dim_technology`; modelos **incrementales** donde tenga sentido.
- **Calidad de datos**: tests de dbt (`not_null`, `unique`, `accepted_values`, `relationships`), `dbt_utils`/`dbt-expectations` para rangos, `source freshness`, y tests de pytest para la ingesta (HTTP mockeado) y un test de "los DAGs importan sin errores".
- **CI (GitHub Actions)**: ruff + pytest + `dbt build` contra un Postgres de servicio con datos de muestra.
- **Escaparate**: README con diagrama (Mermaid), decisiones de diseño (ADRs cortos), `dbt docs` publicado en GitHub Pages, capturas de Airflow. Dashboard (Metabase o Streamlit) solo como extra.
- **Puente a Azure (opcional, no ahora)**: escribir la landing zone con `fsspec` para que cambiar de carpeta local a ADLS sea configuración. El Azure de verdad llega en el proyecto 2.

---

## 3. Estructura del repo

Nombre sugerido: `spain-energy-elt`

```
spain-energy-elt/
├── CLAUDE.md
├── README.md
├── docker-compose.yml
├── .env.example
├── Makefile                  # make up / down / test / dbt-build
├── pyproject.toml            # uv, ruff, pytest
├── airflow/
│   ├── Dockerfile            # imagen oficial + tus dependencias
│   └── dags/
│       ├── ingest_ree.py
│       ├── ingest_weather.py
│       └── transform_dbt.py
├── src/energy_pipeline/      # lógica de ingesta (sin Airflow dentro)
│   ├── clients/              # ree.py, open_meteo.py
│   ├── landing.py            # escribir JSON crudo
│   └── loaders.py            # cargar a Postgres raw
├── dbt/energy/
│   ├── dbt_project.yml
│   ├── packages.yml
│   ├── profiles.yml          # credenciales por variables de entorno
│   ├── models/{staging,intermediate,marts}/
│   ├── tests/  macros/  seeds/
├── tests/                    # unit + DAG integrity
├── data/                     # landing zone (en .gitignore)
├── docs/                     # architecture.md, adr/, imágenes
└── .github/workflows/ci.yml
```

Principio clave: **los DAGs solo orquestan**; la lógica vive en `src/` y se puede testear sin Airflow.

---

## 4. Milestones (cada uno = 1 rama + 1 PR que reviso)

1. **M0 – Esqueleto**: repo, `CLAUDE.md`, `.gitignore`, `pyproject.toml` (uv), ruff + pre-commit, README con objetivo.
2. **M1 – Explorar la API**: script/notebook para entender las respuestas; elegir 3–4 widgets; documentar el "contrato" (campos, granularidad, zona horaria) en `docs/`.
3. **M2 – Ingesta sin Airflow**: cliente REE con reintentos, landing JSON, carga a `raw` idempotente + tests con pytest.
4. **M3 – Docker Compose + Airflow**: Airflow 3 (LocalExecutor) + Postgres almacén; DAG diario con backfill de ~2 años.
5. **M4 – dbt staging**: `dbt init`, sources, modelos staging, tests y `source freshness`.
6. **M5 – Segunda fuente + marts**: ingesta Open-Meteo, intermediate, marts incrementales, `dim_date`, `dbt docs`.
7. **M6 – dbt orquestado**: DAG `transform_dbt` (primero `BashOperator` con `dbt build`, luego mejora con Astronomer Cosmos) disparado por Assets.
8. **M7 – CI**: GitHub Actions (lint, pytest, DAG integrity, `dbt build`).
9. **M8 – Escaparate**: diagrama, ADRs, capturas, dbt docs en Pages, sección "What I'd do next" (Azure, proyecto 2).

Cada milestone es pequeño a propósito: commits frecuentes y PRs revisables también se ven en tu perfil de GitHub.

---

## 5. Cómo trabajamos

- Programas tú en **VS Code con la extensión de Claude**; el `CLAUDE.md` del repo le da el contexto y el modo mentor.
- Aquí planificamos cada milestone y reviso tus PRs.
- Borrador de `CLAUDE.md`: ver `CLAUDE.md` en esta misma carpeta (cópialo a la raíz del repo y ajústalo a la fuente elegida).
