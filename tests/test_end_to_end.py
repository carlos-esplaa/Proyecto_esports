"""Prueba de humo: base común + los cuatro proyectos sobre un año de datos demo, en una carpeta temporal."""
import os
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_run_all_demo_small(tmp_path):
    cfg = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    cfg["demo"] = {"years": [2024, 2025], "ranked_matches": 400}
    cfg["reports_dir"] = str(tmp_path / "reports")
    conf = tmp_path / "settings.yaml"
    conf.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    env = {**os.environ, "HERETICS_CONFIG": str(conf), "DATABASE_URL": f"sqlite:///{(tmp_path / 't.db').as_posix()}",
           "HERETICS_DEMO_DIR": str(tmp_path / "raw"), "PYTHONPATH": str(ROOT / "src")}
    r = subprocess.run([sys.executable, "-m", "heretics", "--mode", "demo", "all"], cwd=ROOT, env=env,
                       capture_output=True, text=True, encoding="utf-8", timeout=900)
    assert r.returncode == 0, r.stderr[-3000:]
    rep = tmp_path / "reports"
    for f in ["scouting/RESULTADOS.md", "scouting/dashboard.html", "scouting/resumen_una_pagina.pdf",
              "rival/informe_ejemplo.pdf", "rival/RESULTADOS.md", "rival/caso_real.md",
              "draft/RESULTADOS.md", "draft/resumen_draft.md", "draft/dashboard.html",
              "winprob/RESULTADOS.md", "winprob/fig_calibracion.png", "winprob/que_minuto_decide.md",
              "winprob/curva_oro.csv", "directo/datos_directo.json", "directo/RESULTADOS.md"]:
        assert (rep / f).exists(), f

    # Web estática a partir de esas salidas
    r = subprocess.run([sys.executable, "-m", "heretics", "--mode", "demo", "site", "--out", str(tmp_path / "site")],
                       cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=300)
    assert r.returncode == 0, r.stderr[-3000:]
    index = (tmp_path / "site" / "index.html").read_text(encoding="utf-8")
    for key in ("scouting", "rival", "draft", "winprob"):
        assert f'id="{key}"' in index
    assert not list((tmp_path / "site").rglob("*.md"))
    assert (tmp_path / "site" / "draft" / "RESULTADOS.html").exists()
    live = (tmp_path / "site" / "directo.html").read_text(encoding="utf-8")
    assert 'id="payload"' in live and "</script>" not in live.split('id="payload">', 1)[1].split("</script>", 1)[0]
    assert 'href="directo.html"' in index
