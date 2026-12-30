FROM apache/airflow:2.10.5-python3.12

USER airflow

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir \
    polars==1.21.0 \
    pydantic==2.10.6 \
    pydantic-settings==2.7.1 \
    clickhouse-connect==0.8.15 \
    python-dotenv==1.0.1 \
    tzdata==2025.1
