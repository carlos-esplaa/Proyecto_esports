"""Genera (y opcionalmente ejecuta) los notebooks de exploración a partir de este fichero.

    python scripts/build_notebooks.py            # escribe notebooks/*.ipynb
    python scripts/build_notebooks.py --execute  # además los ejecuta (requiere haber corrido run_all.py)

Los notebooks son la parte exploratoria; la lógica reutilizable vive en src/heretics y es la misma que usa
run_all.py, así que lo que se ve aquí coincide con los informes de reports/.
"""
from __future__ import annotations

import sys
from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
NB = ROOT / "notebooks"

SETUP = """import sys, warnings
from pathlib import Path
ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT / "src"))
warnings.filterwarnings("ignore")
import pandas as pd, numpy as np, matplotlib.pyplot as plt
%matplotlib inline
from heretics.config import get_settings
settings = get_settings()            # modo de config/settings.yaml o HERETICS_MODE (real por defecto; demo = datos sintéticos)
from heretics import db
print("Modo:", settings.mode)"""

NOTEBOOKS = {
    "00_base_comun.ipynb": [
        ("md", "# Base común: de Oracle's Elixir a un esquema en estrella\n\n"
               "Antes de comprometer el alcance de los proyectos hay que saber **qué ligas y temporadas cubren los "
               "datos** y con qué calidad. Este notebook revisa la cobertura, la limpieza de nombres y el Elo.\n\n"
               "> Requiere haber ejecutado `python run_all.py` (o `python -m heretics ingest`)."),
        ("code", SETUP),
        ("md", "## Cobertura por liga y año"),
        ("code", "from heretics.data.ingest import coverage_report\ncoverage_report(db.get_engine())"),
        ("md", "## Tablas del modelo\n\nPartidas, equipos por partida, jugadores por partida, draft, dimensiones "
               "de campeones y parches, tablas de equivalencias y Elo previo a cada partida."),
        ("code", "for t in ['fact_game','fact_team_game','fact_player_game','fact_draft','dim_player','dim_team',"
                 "'dim_patch','dim_champion','player_alias','feat_team_elo']:\n"
                 "    n = db.read_sql(f'SELECT COUNT(*) AS n FROM {t}')['n'].iat[0]\n    print(f'{t:18s} {n:>8,}')"),
        ("md", "## Limpieza de nombres\n\nJugadores con más de una grafía o nick para el mismo `playerid` "
               "(cambios de nombre, mayúsculas, espacios, caracteres invisibles)."),
        ("code", "alias = db.table('player_alias')\nmulti = alias.groupby('playerid')['alias_raw'].nunique()\n"
                 "ejemplos = alias[alias['playerid'].isin(multi[multi > 1].index)].sort_values(['playerid', 'year'])\n"
                 "print('Jugadores con varias grafías:', (multi > 1).sum())\nejemplos.head(12)"),
        ("md", "## Elo de equipos\n\nCalculado en orden cronológico: la probabilidad de cada partida solo usa "
               "información anterior. ¿Está calibrado?"),
        ("code", "elo = db.table('feat_team_elo')\ng = db.read_sql('SELECT gameid, blue_win FROM fact_game')\n"
                 "b = elo[elo.side=='Blue'].merge(g, on='gameid')\nb['bin'] = pd.cut(b['expected'], np.linspace(0,1,11))\n"
                 "cal = b.groupby('bin', observed=True).agg(p=('expected','mean'), y=('blue_win','mean'), n=('gameid','count'))\n"
                 "ax = cal.plot(x='p', y='y', marker='o', legend=False); ax.plot([0,1],[0,1],'--', color='grey')\n"
                 "ax.set_xlabel('P(victoria azul) por Elo'); ax.set_ylabel('Frecuencia real'); cal"),
    ],
    "01_scouting.ipynb": [
        ("md", "# Proyecto 1 — Scouting de jugadores de ERL\n\n**Pregunta:** ¿qué jugadores de ligas inferiores "
               "europeas rinden como los que acaban triunfando en LEC, y a cuáles debería seguir un equipo como "
               "Heretics?"),
        ("code", SETUP),
        ("code", "from heretics.scouting import metrics as M\nfrom heretics.scouting.pipeline import build\n"
                 "res = build(settings)\nseasons, cand = res['seasons'], res['cand']\nres['coefs']"),
        ("md", "## Normalización por liga y parche\n\nCada métrica se compara con su competición (z-score por liga, "
               "año y rol) después de quitar el efecto del parche. Ejemplo: diferencia de CS a los 15 en bruto y "
               "normalizada por liga."),
        ("code", "pg = M.normalize(M.load_player_games(settings))\nfig, ax = plt.subplots(1, 2, figsize=(11, 3.5))\n"
                 "for lg, part in pg[pg.position=='mid'].groupby('league'):\n"
                 "    ax[0].hist(part['csdiffat15'], bins=40, alpha=.4, label=lg, density=True)\n"
                 "    ax[1].hist(part['z_csdiffat15'], bins=40, alpha=.4, label=lg, density=True)\n"
                 "ax[0].set_title('CSD@15 bruto (mid)'); ax[1].set_title('CSD@15 normalizado'); ax[0].legend(fontsize=7);"),
        ("md", "## Fiabilidad: pocas partidas => el score se encoge hacia la media"),
        ("code", "ax = seasons.plot.scatter(x='games', y='composite', alpha=.3, s=8)\nax.set_xscale('log');"
                 " ax.axvline(settings['scouting']['min_games'], color='orange', ls='--');"),
        ("md", "## Ranking actual y lista corta"),
        ("code", "cand.sort_values('score', ascending=False)[['playername','teamname','league','position','games',"
                 "'reliability','score_pct','style']].head(15)"),
        ("md", "## Validación histórica (indicativa, pocos casos)"),
        ("code", "print(res['validation'])\nres['cases'][['playername','position','erl_league','erl_year','pre_pct',"
                 "'lec_team','lec_pct']].sort_values('pre_pct', ascending=False)"),
    ],
    "02_informe_rival.ipynb": [
        ("md", "# Proyecto 2 — Informe de rival automatizado\n\n**Pregunta:** ¿qué necesita saber un entrenador "
               "sobre el próximo rival en una sola página, y puede generarse solo cada semana?"),
        ("code", SETUP),
        ("code", "from heretics.rival import metrics as M\nfrom heretics.rival.report import build_profile\n"
                 "data = M.load(settings)\nlec = data.games[data.games.league == settings.top_leagues[0]]\n"
                 "equipo = data.names['team'][lec.blue_teamid.iloc[-1]]\nprof = build_profile(data, equipo, settings)\n"
                 "print(equipo, '-', prof['stats']['n'], 'partidas'); prof['insights']"),
        ("md", "## Frente a la media de la liga"),
        ("code", "pd.DataFrame({'rival': prof['stats'], 'liga': prof['league_stats']}).loc[['winrate','ahead15',"
                 "'first_dragon','dragon_share','grub_share','first_tower','len_all','ckpm']]"),
        ("md", "## Parametrizable por fechas: el mismo rival antes de una jornada pasada"),
        ("code", "corte = prof['until'] - pd.Timedelta(days=60)\nantes = build_profile(data, equipo, settings, until=corte)\n"
                 "print('Hasta', corte.date(), '->', antes['stats']['n'], 'partidas'); antes['insights']"),
        ("md", "## Backtest (ver reports/rival/RESULTADOS.md)"),
        ("code", "pd.read_csv(ROOT / 'reports/rival/backtest_resumen.csv')"),
    ],
    "03_draft.ipynb": [
        ("md", "# Proyecto 3 — Análisis de draft\n\n**Pregunta:** ¿qué picks, bans y combinaciones funcionan de "
               "verdad en el meta actual, y cuáles parecen buenos solo porque los juegan los mejores equipos?"),
        ("code", SETUP),
        ("code", "from heretics.draft import analysis as A, model as DM\nd = A.load_draft(settings)\n"
                 "cur = A.window(d, settings['draft']['window_patches'])\nst = A.champion_stats(cur)\n"
                 "print(cur.gameid.nunique(), 'partidas en la ventana')\nst.head(10)"),
        ("md", "## ¿Por qué no basta el winrate bruto?\n\nLos equipos fuertes eligen ciertos campeones: su winrate "
               "bruto mezcla la fuerza del campeón con la del equipo. El ajuste por Elo los separa."),
        ("code", "ok = st[st.reliable]\nprint('Correlación entre Elo medio de quien lo elige y winrate bruto:',"
                 " round(ok['elo_pickers'].corr(ok['winrate']), 2))\nprint('... y con el winrate ajustado:',"
                 " round(ok['elo_pickers'].corr(ok['adj_wr']), 2))\nover, under = A.classify(st)\nover[['champion','picks',"
                 "'winrate','adj_wr','elo_pickers']]"),
        ("md", "## Sinergias y arquetipos"),
        ("code", "A.synergies(cur, st).head(8)"),
        ("code", "A.archetype_tables(A.archetypes(cur))[0]"),
        ("md", "## Modelo walk-forward"),
        ("code", "ev, _ = DM.walk_forward(DM.to_games(d), settings['draft']['window_patches'], "
                 "settings['draft']['test_patches'])\nev.groupby('model')[['log_loss','brier','auc']].mean().sort_values('log_loss')"),
    ],
    "04_probabilidad_victoria.ipynb": [
        ("md", "# Proyecto 4 — Probabilidad de victoria en vivo\n\n**Pregunta:** ¿cuánto vale una ventaja de oro, "
               "un dragón o una torre según el minuto, y en qué momentos se decide realmente una partida?"),
        ("code", SETUP),
        ("code", "from heretics.winprob import modeling as W\npro = W.pro_snapshots(settings)\n"
                 "tr, te, cut = W.time_split(pro)\nprint('Corte train/test:', cut.date(), '| partidas test:', te.gameid.nunique())\n"
                 "assert not set(tr.gameid) & set(te.gameid)  # sin fuga entre partidas"),
        ("md", "## Por qué no se usan los totales de objetivos de OE\n\n`dragons`, `barons` o `firsttower` son de "
               "final de partida o no tienen minuto: usarlos a los 15 sería fuga de información. Mira lo "
               "'bien' que predicen y por qué es trampa:"),
        ("code", "t = db.read_sql(\"SELECT result, towers - opp_towers AS tower_diff FROM fact_team_game WHERE side='Blue'\")\n"
                 "print('Acierto usando la diferencia FINAL de torres:', ((t.tower_diff > 0) == (t.result == 1)).mean().round(3))"),
        ("md", "## Modelos sobre instantáneas"),
        ("code", "lr = W.LogitByMinute(W.PRO_FEATURES).fit(tr)\ngb = W.Boosting(W.PRO_FEATURES).fit(tr)\n"
                 "W.by_minute(te, {'logistica': lr.predict(te), 'boosting': gb.predict(te)})"),
        ("md", "## Minuto a minuto (ranked)"),
        ("code", "fr = W.ranked_frames(settings)\nif fr is None:\n    print('Sin timelines: python -m heretics riot-download')\n"
                 "else:\n    trR, teR, _ = W.time_split(fr)\n    m = W.Boosting(W.RANKED_FEATURES).fit(trR)\n"
                 "    ev = W.by_minute(teR, {'boosting': m.predict(teR)}, list(range(5, 41, 5)))\n"
                 "    ev[ev.minute != 'todas'].plot(x='minute', y='auc', marker='o', title='AUC por minuto');"),
    ],
}


def build() -> list[Path]:
    NB.mkdir(exist_ok=True)
    paths = []
    for name, cells in NOTEBOOKS.items():
        nb = nbf.v4.new_notebook()
        nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
        nb.cells = [nbf.v4.new_markdown_cell(src) if kind == "md" else nbf.v4.new_code_cell(src) for kind, src in cells]
        for i, cell in enumerate(nb.cells):  # ids fijos: regenerar no cambia el fichero si no cambia el contenido
            cell.id = f"{Path(name).stem[:2]}-{i:02d}"
        path = NB / name
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            nbf.write(nb, fh)
        paths.append(path)
    return paths


def execute(paths: list[Path]) -> None:
    from nbclient import NotebookClient

    for p in paths:
        nb = nbf.read(p, as_version=4)
        NotebookClient(nb, timeout=600, kernel_name="python3", record_timing=False,
                       resources={"metadata": {"path": str(NB)}}).execute()
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            nbf.write(nb, fh)
        print("ejecutado", p.name)


if __name__ == "__main__":
    ps = build()
    if "--execute" in sys.argv:
        execute(ps)
