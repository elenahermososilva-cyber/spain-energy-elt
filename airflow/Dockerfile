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

# Cosmos turns a dbt project into Airflow tasks (one per model and test). It is installed with
# the same constraints, so it cannot change the versions Airflow was tested with.
RUN pip install --no-cache-dir "apache-airflow==${AIRFLOW_VERSION}" "astronomer-cosmos==1.16.1" \
    --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-${PYTHON_VERSION}.txt"

# dbt lives in its own virtual environment: its dependencies would clash with the versions
# Airflow pins. DAGs call it by path (/opt/dbt_venv/bin/dbt). The versions come from uv.lock
# (`make dbt-requirements`), so the image runs the same dbt as a local `make dbt-build`.
USER root
RUN mkdir /opt/dbt_venv /opt/dbt_deps && chown airflow:0 /opt/dbt_venv /opt/dbt_deps
USER airflow

COPY --chown=airflow:0 airflow/dbt-requirements.txt /tmp/dbt-requirements.txt
RUN python -m venv /opt/dbt_venv \
    && /opt/dbt_venv/bin/pip install --no-cache-dir -r /tmp/dbt-requirements.txt

# The dbt packages (dbt_utils, dbt_expectations) are installed at build time, so a task never
# needs the network. The project itself is mounted at run time (docker-compose.yml).
COPY --chown=airflow:0 dbt/energy/dbt_project.yml dbt/energy/packages.yml dbt/energy/package-lock.yml /opt/dbt_deps/
ENV DBT_PACKAGES_INSTALL_PATH=/opt/dbt_deps/dbt_packages
RUN /opt/dbt_venv/bin/dbt deps --project-dir /opt/dbt_deps

# Only for `make test-dags`; not part of the running services.
FROM runtime AS test
RUN pip install --no-cache-dir "apache-airflow==3.4.1" pytest
