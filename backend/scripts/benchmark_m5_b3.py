"""Benchmark ripetibile M5 B3: dashboard, report PDF (portafoglio+scheda), query count.

Esegue l'import reale (idempotente, non modifica il dataset se già importato) e misura 3 run per
ciascuna operazione su dati reali. Solo dev: non eseguito da pytest, va lanciato a mano.

Uso (da backend/):
    ../.venv/Scripts/python scripts/benchmark_m5_b3.py
"""

from __future__ import annotations

import datetime as dt
import os
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
import django

django.setup()

from django.conf import settings  # noqa: E402
from django.db import connection, reset_queries  # noqa: E402
from django.test.utils import CaptureQueriesContext  # noqa: E402

AS_OF = dt.date(2026, 11, 25)


def timed(label: str, fn, runs: int = 3) -> list[float]:
    durations = []
    for i in range(runs):
        reset_queries()
        start = time.perf_counter()
        fn()
        durations.append(time.perf_counter() - start)
        print(f"  run {i + 1}: {durations[-1]:.3f}s")
    print(f"  {label}: media={statistics.mean(durations):.3f}s mediana={statistics.median(durations):.3f}s")
    return durations


def main() -> None:
    from importers.controlli_apply import run_import
    from projects.models import Project

    xlsx = settings.CONTROLLI_XLSX
    if not xlsx.is_file():
        print(f"Excel reale non trovato ({xlsx}): benchmark non eseguibile su dati reali.")
        return

    print("Import (idempotente)...")
    run_import(xlsx, as_of=AS_OF)
    project_count = Project.objects.count()
    print(f"Dataset reale: {project_count} progetti.\n")

    from domain import kpi as kpi_domain

    def dashboard_once():
        portfolio = kpi_domain.load_portfolio()
        kpi_domain.compute_dashboard(
            portfolio,
            as_of=AS_OF,
            date_from=AS_OF - dt.timedelta(days=365),
            params=kpi_domain.KpiParams.from_settings(),
            board=kpi_domain.load_board(),
        )

    print("Dashboard KPI (load_portfolio + compute_dashboard, come la vera API):")
    timed("dashboard", dashboard_once)

    with CaptureQueriesContext(connection) as ctx:
        dashboard_once()
    print(f"  query count: {len(ctx.captured_queries)} (fisso per design, indipendente dal numero di progetti)\n")

    from domain import reports as reports_domain

    print("Report di portafoglio (snapshot + rendering):")

    def render_portfolio():
        snapshot = reports_domain.create_portfolio_snapshot(as_of=AS_OF, date_from=AS_OF - dt.timedelta(days=365))
        reports_domain.render_snapshot(snapshot)

    timed("report_portafoglio", render_portfolio)

    first_project = Project.objects.order_by("code").first()
    if first_project:
        print(f"Scheda progetto ({first_project.code}):")

        def render_project():
            snapshot = reports_domain.create_project_snapshot(
                first_project, as_of=AS_OF, date_from=AS_OF - dt.timedelta(days=365)
            )
            reports_domain.render_snapshot(snapshot)

        timed("scheda_progetto", render_project)


if __name__ == "__main__":
    main()
