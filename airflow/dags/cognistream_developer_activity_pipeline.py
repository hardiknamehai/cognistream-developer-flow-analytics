"""Apache Airflow DAG for CogniStream batch developer activity analytics.

Runs six explicit, idempotent tasks:
1. extract_developer_events
2. validate_and_normalize_events
3. transform_events_with_polars
4. load_raw_events_to_clickhouse
5. calculate_flow_and_interruption_metrics
6. verify_pipeline_execution
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from airflow import DAG
from airflow.operators.python import PythonOperator

logger = logging.getLogger(__name__)

DAG_ID = "cognistream_developer_activity_pipeline"

DEFAULT_ARGS: dict[str, Any] = {
    "owner": "cognistream",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=2),
    "execution_timeout": timedelta(minutes=15),
}


def _extract_task(**context: Any) -> dict[str, Any]:
    from cognistream.config import get_settings
    from cognistream.storage.pipeline_runner import task_extract_events

    settings = get_settings()
    run_id = str(context["run_id"])
    return task_extract_events(settings, run_id)


def _validate_task(**context: Any) -> dict[str, Any]:
    from cognistream.config import get_settings
    from cognistream.storage.pipeline_runner import task_validate_and_normalize

    ti = context["ti"]
    extracted = ti.xcom_pull(task_ids="extract_developer_events")
    settings = get_settings()
    return task_validate_and_normalize(
        settings, str(context["run_id"]), extracted["extracted_path"]
    )


def _transform_task(**context: Any) -> dict[str, Any]:
    from cognistream.config import get_settings
    from cognistream.storage.pipeline_runner import task_transform_with_polars

    ti = context["ti"]
    validated = ti.xcom_pull(task_ids="validate_and_normalize_events")
    settings = get_settings()
    return task_transform_with_polars(settings, str(context["run_id"]), validated["validated_path"])


def _load_raw_task(**context: Any) -> dict[str, Any]:
    from cognistream.config import get_settings
    from cognistream.storage.pipeline_runner import task_load_raw_events_to_clickhouse

    ti = context["ti"]
    transformed = ti.xcom_pull(task_ids="transform_events_with_polars")
    settings = get_settings()
    return task_load_raw_events_to_clickhouse(settings, transformed["transformed_path"])


def _calculate_metrics_task(**context: Any) -> dict[str, Any]:
    from cognistream.config import get_settings
    from cognistream.storage.pipeline_runner import task_calculate_flow_metrics

    settings = get_settings()
    return task_calculate_flow_metrics(settings, str(context["run_id"]))


def _verify_task(**context: Any) -> dict[str, Any]:
    from cognistream.config import get_settings
    from cognistream.storage.pipeline_runner import task_verify_and_record_run

    ti = context["ti"]
    extracted = ti.xcom_pull(task_ids="extract_developer_events")
    validated = ti.xcom_pull(task_ids="validate_and_normalize_events")
    transformed = ti.xcom_pull(task_ids="transform_events_with_polars")
    metrics = ti.xcom_pull(task_ids="calculate_flow_and_interruption_metrics")

    dag_run = context.get("dag_run")
    started_at = dag_run.start_date if dag_run and dag_run.start_date else datetime.now(UTC)

    settings = get_settings()
    return task_verify_and_record_run(
        settings,
        str(context["run_id"]),
        dag_id=DAG_ID,
        started_at=started_at,
        extracted_count=int(extracted["extracted_count"]),
        valid_count=int(validated["valid_count"]),
        rejected_count=int(validated["rejected_count"]),
        deduplicated_count=int(transformed["deduplicated_count"]),
        flow_sessions_count=int(metrics["flow_sessions_count"]),
        episodes_count=int(metrics["episodes_count"]),
    )


def _log_failure(context: dict[str, Any]) -> None:
    task_id = getattr(context.get("task_instance"), "task_id", "unknown")
    exc = context.get("exception")
    logger.error("Task %s failed in DAG %s: %s", task_id, DAG_ID, exc)


with DAG(
    dag_id=DAG_ID,
    description="Scheduled batch pipeline for synthetic developer flow-state analytics",
    default_args=DEFAULT_ARGS,
    start_date=datetime(2026, 12, 1, tzinfo=UTC),
    schedule="0 2 * * *",
    catchup=False,
    max_active_runs=1,
    tags=["cognistream", "analytics", "polars", "clickhouse"],
    on_failure_callback=_log_failure,
) as dag:
    extract_events = PythonOperator(
        task_id="extract_developer_events",
        python_callable=_extract_task,
    )
    validate_events = PythonOperator(
        task_id="validate_and_normalize_events",
        python_callable=_validate_task,
    )
    transform_events = PythonOperator(
        task_id="transform_events_with_polars",
        python_callable=_transform_task,
    )
    load_raw = PythonOperator(
        task_id="load_raw_events_to_clickhouse",
        python_callable=_load_raw_task,
    )
    calculate_metrics = PythonOperator(
        task_id="calculate_flow_and_interruption_metrics",
        python_callable=_calculate_metrics_task,
    )
    verify_execution = PythonOperator(
        task_id="verify_pipeline_execution",
        python_callable=_verify_task,
    )

    (
        extract_events
        >> validate_events
        >> transform_events
        >> load_raw
        >> calculate_metrics
        >> verify_execution
    )
