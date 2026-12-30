"""Airflow DAG validation tests (works with or without Airflow installed locally)."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

DAG_PATH = (
    Path(__file__).resolve().parents[1]
    / "airflow"
    / "dags"
    / "cognistream_developer_activity_pipeline.py"
)


def test_dag_file_has_required_id_and_six_tasks() -> None:
    source = DAG_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(DAG_PATH))
    assert tree is not None
    assert "cognistream_developer_activity_pipeline" in source
    for task_id in (
        "extract_developer_events",
        "validate_and_normalize_events",
        "transform_events_with_polars",
        "load_raw_events_to_clickhouse",
        "calculate_flow_and_interruption_metrics",
        "verify_pipeline_execution",
    ):
        assert task_id in source


@pytest.mark.airflow
def test_airflow_dagbag_imports_cleanly() -> None:
    airflow_models = pytest.importorskip("airflow.models")
    dag_bag = airflow_models.DagBag(dag_folder=str(DAG_PATH.parent), include_examples=False)
    assert dag_bag.import_errors == {}
    assert "cognistream_developer_activity_pipeline" in dag_bag.dags
    dag = dag_bag.dags["cognistream_developer_activity_pipeline"]
    assert len(dag.tasks) == 6
