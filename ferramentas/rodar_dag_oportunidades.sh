#!/usr/bin/env bash
set -euo pipefail
airflow db migrate
airflow dags test dag_oportunidades
