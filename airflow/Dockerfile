# Official Airflow image plus the energy_pipeline package.
# Build context is the repository root (see docker-compose.yml).
ARG AIRFLOW_VERSION=3.4.1
ARG PYTHON_VERSION=3.12

FROM apache/airflow:${AIRFLOW_VERSION}-python${PYTHON_VERSION} AS runtime
ARG AIRFLOW_VERSION
ARG PYTHON_VERSION

COPY pyproject.toml README.md /opt/energy/
COPY src /opt/energy/src

# Airflow's constraints file keeps our install from changing the versions Airflow was
# tested with; pinning apache-airflow prevents an accidental upgrade.
RUN pip install --no-cache-dir "apache-airflow==${AIRFLOW_VERSION}" /opt/energy \
    --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-${PYTHON_VERSION}.txt"

# Only for `make test-dags`; not part of the running services.
FROM runtime AS test
RUN pip install --no-cache-dir "apache-airflow==3.4.1" pytest
