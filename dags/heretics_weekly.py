"""DAGs de Airflow: actualización semanal de datos e informes de rival, y mensual del resto.

Copia este fichero a la carpeta `dags/` de tu Airflow y define la variable `heretics_repo` con la ruta del
repositorio clonado (Admin -> Variables). Usa el modo real (CSV de Oracle's Elixir).

Sin Airflow, lo mismo con cron (Linux/Mac):
    0 7 * * 1  cd /ruta/Proyecto_esports && .venv/bin/python -m heretics --mode real ingest && .venv/bin/python -m heretics --mode real rival
o con el Programador de tareas de Windows (acción):
    .venv\\Scripts\\python.exe -m heretics --mode real ingest   (Iniciar en: C:\\ruta\\Proyecto_esports)
"""
from __future__ import annotations

from datetime import datetime, timedelta

from airflow import DAG
from airflow.models import Variable
from airflow.operators.bash import BashOperator

REPO = Variable.get("heretics_repo", default_var="/opt/Proyecto_esports")
PY = f"cd {REPO} && .venv/bin/python -m heretics --mode real"
default_args = {"retries": 2, "retry_delay": timedelta(minutes=30)}

with DAG(
    dag_id="heretics_semanal",
    description="Ingesta de Oracle's Elixir + informes de rival + draft",
    schedule="0 7 * * 1",          # lunes 7:00, antes de preparar la jornada
    start_date=datetime(2026, 1, 1),
    catchup=False,
    default_args=default_args,
    tags=["lol", "heretics"],
) as weekly:
    ingest = BashOperator(task_id="ingesta", bash_command=f"{PY} ingest")
    rival = BashOperator(task_id="informes_rival", bash_command=f"{PY} rival")
    draft = BashOperator(task_id="draft", bash_command=f"{PY} draft")
    ingest >> [rival, draft]

with DAG(
    dag_id="heretics_mensual",
    description="Scouting de ERL y modelo de probabilidad de victoria",
    schedule="0 8 1 * *",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    default_args=default_args,
    tags=["lol", "heretics"],
) as monthly:
    ingest_m = BashOperator(task_id="ingesta", bash_command=f"{PY} ingest")
    scouting = BashOperator(task_id="scouting", bash_command=f"{PY} scouting")
    winprob = BashOperator(task_id="probabilidad_victoria", bash_command=f"{PY} winprob")
    ingest_m >> [scouting, winprob]
