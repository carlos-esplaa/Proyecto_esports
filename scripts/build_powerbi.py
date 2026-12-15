"""Genera el proyecto de Power BI (PBIP) del portfolio: modelo semántico (TMDL) + informe (PBIR).

    python scripts/build_powerbi.py            # escribe powerbi/Heretics.pbip y sus carpetas

Abre powerbi/Heretics.pbip con Power BI Desktop (activa antes, si hace falta, Archivo → Opciones →
Características en versión preliminar → «Formato de proyecto de Power BI» y «Formato de informe mejorado»).

Los datos se leen de los CSV que publica el pipeline, por URL. El parámetro UrlDatos elige el origen:
- la web del portfolio en GitHub Pages (datos reales, actualizados cada semana), o
- los CSV del repositorio en GitHub (datos demo, siempre disponibles).

Todo es determinista: identificadores y lineageTags salen de los nombres, así que regenerar el proyecto
solo cambia los ficheros cuyo contenido cambia. Formato tomado de proyectos escritos por Power BI Desktop
(visualContainer 2.13.0, tema base CY25SU12).
"""
from __future__ import annotations

import hashlib
import json
import shutil
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "powerbi"
NAME = "Heretics"
ASSETS = Path(__file__).resolve().parent / "powerbi_assets"
BASE_THEME = "CY25SU12"

URL_PAGES = "https://carlos-esplaa.github.io/Proyecto_esports"
URL_REPO = "https://raw.githubusercontent.com/carlos-esplaa/Proyecto_esports/main/reports"

# Paleta del repositorio (la misma de las figuras y dashboards)
PLANE, CARD, RING, GRID = "#F6F7F9", "#FFFFFF", "#E3E6EA", "#E6E6E6"
INK, INK2, MUTED = "#191919", "#666666", "#8A8A8A"
S1, S2, S3, NEUTRAL = "#257DE0", "#F47230", "#00B894", "#9C9C9C"
HEADER = "#0F2A4A"

SCH = "https://developer.microsoft.com/json-schemas/fabric"
SCH_VC = f"{SCH}/item/report/definition/visualContainer/2.13.0/schema.json"
SCH_PAGE = f"{SCH}/item/report/definition/page/2.1.0/schema.json"
SCH_PAGES = f"{SCH}/item/report/definition/pagesMetadata/1.1.0/schema.json"
NS = uuid.UUID("6a1f3c2e-5b7d-4e8f-9a0b-1c2d3e4f5a6b")


def tag(*parts: str) -> str:
    """lineageTag / logicalId estable a partir del nombre del objeto."""
    return str(uuid.uuid5(NS, "/".join(parts)))


def vid(seed: str) -> str:
    return hashlib.md5(seed.encode("utf-8")).hexdigest()[:20]


def write(path: Path, text: str) -> None:
    """UTF-8 sin BOM y CRLF, como escribe Power BI Desktop."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))


def write_json(path: Path, data) -> None:
    write(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


# =====================================================================================================
# Modelo semántico
# =====================================================================================================

ROLES = '[top = "Top", jng = "Jungla", mid = "Mid", bot = "ADC", sup = "Soporte"]'
METRIC_LABELS = ('[csdiffat15 = "Dif. CS @15", golddiffat15 = "Dif. oro @15", xpdiffat15 = "Dif. XP @15", '
                 'dpm = "Daño/min", damageshare = "% daño del equipo", kp = "Participación en kills", '
                 'deaths = "Muertes (menos es mejor)", vspm = "Visión/min", wcpm = "Guardianes limpiados/min", '
                 'earnedgoldshare = "% oro del equipo", dtpm_share = "% daño recibido", '
                 'early_involvement = "K+A antes del 15", cspm = "CS/min", kda = "KDA"]')


def m_table(path: str, rename: dict[str, str], types: dict[str, str], extra: list[str] | None = None) -> str:
    """Consulta M: lee un CSV publicado, se queda con las columnas útiles, las renombra y tipa."""
    types = {**{new: "type text" for new in rename.values() if new not in types}, **types}
    keep = ", ".join(f'"{c}"' for c in rename)
    ren = ", ".join(f'{{"{a}", "{b}"}}' for a, b in rename.items())
    typ = ", ".join(f'{{"{c}", {t}}}' for c, t in types.items())
    steps = [f'Origen = LeerCsv("{path}")',
             f"Columnas = Table.SelectColumns(Origen, {{{keep}}})",
             f"Nombres = Table.RenameColumns(Columnas, {{{ren}}})",
             f'Tipos = Table.TransformColumnTypes(Nombres, {{{typ}}}, "en-US")']
    steps += extra or []
    last = steps[-1].split(" = ")[0]
    return "let\n    " + ",\n    ".join(steps) + f"\nin\n    {last}"


class Col:
    def __init__(self, name, dtype, fmt=None, hidden=False, sort_by=None, summarize="none"):
        self.name, self.dtype, self.fmt, self.hidden, self.sort_by, self.summarize = (
            name, dtype, fmt, hidden, sort_by, summarize)


class Measure:
    def __init__(self, name, dax, fmt=None, folder=None):
        self.name, self.dax, self.fmt, self.folder = name, dax.strip(), fmt, folder


def q(name: str) -> str:
    """Nombre TMDL: entre comillas simples si no es un identificador simple."""
    return name if name.replace("_", "").isalnum() and name.isascii() else "'" + name.replace("'", "''") + "'"


TABLES: list[dict] = []


def table(name, m, cols, measures=()):
    TABLES.append({"name": name, "m": m, "cols": cols, "measures": list(measures)})


table("Candidatos",
      m_table("scouting/powerbi/ranking_candidates.csv",
              {"playerid": "ID jugador", "playername": "Jugador", "teamname": "Equipo", "league": "Liga",
               "position": "Rol", "games": "Partidas", "reliability": "Fiabilidad", "score": "Score",
               "score_pct": "Percentil score", "style": "Estilo", "shortlist": "Lista corta"},
              {"Partidas": "Int64.Type", "Score": "type number", "Percentil score": "type number",
               "Lista corta": "type logical"},
              [f"Roles = Table.TransformColumns(Tipos, {{{{\"Rol\", each Record.FieldOrDefault({ROLES}, _, _), type text}}}})"]),
      [Col("ID jugador", "string", hidden=True), Col("Jugador", "string"), Col("Equipo", "string"),
       Col("Liga", "string"), Col("Rol", "string"), Col("Partidas", "int64", "#,0"),
       Col("Fiabilidad", "string"), Col("Score", "double", "0.00"), Col("Percentil score", "double", "0"),
       Col("Estilo", "string"), Col("Lista corta", "boolean")],
      [Measure("Jugador seleccionado", 'SELECTEDVALUE ( Candidatos[Jugador], "Selecciona un jugador en el ranking" )'),
       Measure("Estilo seleccionado", 'SELECTEDVALUE ( Candidatos[Estilo], " " )'),
       Measure("Nº partidas", "IF ( HASONEVALUE ( Candidatos[ID jugador] ), SUM ( Candidatos[Partidas] ) )", "#,0"),
       Measure("Percentil del jugador",
               "IF ( HASONEVALUE ( Candidatos[ID jugador] ), AVERAGE ( Candidatos[Percentil score] ) )", "0"),
       Measure("Fiabilidad del dato", 'SELECTEDVALUE ( Candidatos[Fiabilidad], "–" )'),
       Measure("Nº candidatos", "COUNTROWS ( Candidatos )", "#,0")])

table("CandidatoMetricas",
      "let\n    Origen = LeerCsv(\"scouting/powerbi/ranking_candidates.csv\"),\n"
      "    Columnas = List.Select(Table.ColumnNames(Origen), each Text.StartsWith(_, \"pct_\")),\n"
      "    Largo = Table.UnpivotOtherColumns(Table.SelectColumns(Origen, {\"playerid\"} & Columnas), {\"playerid\"}, "
      "\"clave\", \"Percentil\"),\n"
      "    Clave = Table.TransformColumns(Largo, {{\"clave\", each Text.AfterDelimiter(_, \"pct_\"), type text}}),\n"
      f"    Etiqueta = Table.AddColumn(Clave, \"Métrica\", each Record.FieldOrDefault({METRIC_LABELS}, [clave], [clave]), type text),\n"
      "    Nombres = Table.RenameColumns(Etiqueta, {{\"playerid\", \"ID jugador\"}}),\n"
      "    Tipos = Table.TransformColumnTypes(Nombres, {{\"ID jugador\", type text}, {\"Percentil\", type number}}, \"en-US\")\n"
      "in\n    Tipos",
      [Col("ID jugador", "string", hidden=True), Col("clave", "string", hidden=True), Col("Métrica", "string"),
       Col("Percentil", "double", "0")],
      [Measure("Percentil medio", "AVERAGE ( CandidatoMetricas[Percentil] )", "0")])

table("Similares",
      m_table("scouting/powerbi/similar_lec_players.csv",
              {"playerid": "ID jugador", "rank": "Puesto", "ref_playername": "Jugador LEC",
               "ref_teamname": "Equipo LEC", "similarity": "Similitud"},
              {"Puesto": "Int64.Type", "Similitud": "type number"}),
      [Col("ID jugador", "string", hidden=True), Col("Puesto", "int64", "0"), Col("Jugador LEC", "string"),
       Col("Equipo LEC", "string"), Col("Similitud", "double", "0.00")],
      [Measure("Similitud media", "AVERAGE ( Similares[Similitud] )", "0.00")])

table("RivalKPIs",
      m_table("rival/powerbi/rival_kpis.csv",
              {"team": "Rival", "league": "Liga del rival", "n_games": "Partidas del rival", "metric": "Indicador",
               "kind": "Tipo", "team_value": "Valor equipo", "league_value": "Valor liga"},
              {"Partidas del rival": "Int64.Type", "Valor equipo": "type number", "Valor liga": "type number"},
              ["Orden = List.Distinct(Tipos[Indicador])",
               "ConOrden = Table.AddColumn(Tipos, \"Orden indicador\", each List.PositionOf(Orden, [Indicador]), Int64.Type)"]),
      [Col("Rival", "string"), Col("Liga del rival", "string"), Col("Partidas del rival", "int64", "#,0"),
       Col("Indicador", "string", sort_by="Orden indicador"), Col("Tipo", "string", hidden=True),
       Col("Valor equipo", "double", "0.00"), Col("Valor liga", "double", "0.00"),
       Col("Orden indicador", "int64", "0", hidden=True)],
      [Measure("Rival seleccionado", 'SELECTEDVALUE ( RivalKPIs[Rival], "Elige un rival" )'),
       Measure("Partidas analizadas", "MAX ( RivalKPIs[Partidas del rival] )", "#,0"),
       Measure("Rival (%)", 'CALCULATE ( AVERAGE ( RivalKPIs[Valor equipo] ), RivalKPIs[Tipo] = "pct" )', "0%"),
       Measure("Liga (%)", 'CALCULATE ( AVERAGE ( RivalKPIs[Valor liga] ), RivalKPIs[Tipo] = "pct" )', "0%"),
       Measure("Valor del rival", """
VAR v = AVERAGE ( RivalKPIs[Valor equipo] )
VAR t = SELECTEDVALUE ( RivalKPIs[Tipo] )
RETURN IF ( ISBLANK ( v ), BLANK (),
    SWITCH ( t, "pct", FORMAT ( v, "0%" ), "int", FORMAT ( v, "+#,0;-#,0;0" ), "f2", FORMAT ( v, "0.00" ), FORMAT ( v, "0.0" ) ) )
"""),
       Measure("Media de la liga", """
VAR v = AVERAGE ( RivalKPIs[Valor liga] )
VAR t = SELECTEDVALUE ( RivalKPIs[Tipo] )
RETURN IF ( ISBLANK ( v ), BLANK (),
    SWITCH ( t, "pct", FORMAT ( v, "0%" ), "int", FORMAT ( v, "+#,0;-#,0;0" ), "f2", FORMAT ( v, "0.00" ), FORMAT ( v, "0.0" ) ) )
"""),
       Measure("Diferencia con la liga", """
VAR d = AVERAGE ( RivalKPIs[Valor equipo] ) - AVERAGE ( RivalKPIs[Valor liga] )
VAR t = SELECTEDVALUE ( RivalKPIs[Tipo] )
RETURN IF ( ISBLANK ( d ), BLANK (),
    SWITCH ( t, "pct", FORMAT ( 100 * d, "+0;-0;0" ) & " pp", "int", FORMAT ( d, "+#,0;-#,0;0" ), FORMAT ( d, "+0.0;-0.0;0.0" ) ) )
""")])

table("Campeones",
      m_table("draft/campeones_meta_actual.csv",
              {"champion": "Campeón", "main_position": "Rol principal", "picks": "Picks", "bans": "Bans",
               "n_games": "Partidas en ventana", "presence": "Presencia", "winrate": "WR bruto",
               "wr_shrunk": "WR bruto suavizado", "adj_wr": "WR ajustado", "level_effect": "Efecto del nivel",
               "elo_pickers": "Elo medio de quien lo elige", "reliable": "Muestra suficiente"},
              {"Picks": "Int64.Type", "Bans": "Int64.Type", "Partidas en ventana": "Int64.Type",
               "Presencia": "type number", "WR bruto": "type number", "WR bruto suavizado": "type number",
               "WR ajustado": "type number", "Efecto del nivel": "type number",
               "Elo medio de quien lo elige": "type number", "Muestra suficiente": "type logical"},
              [f"Roles = Table.TransformColumns(Tipos, {{{{\"Rol principal\", each Record.FieldOrDefault({ROLES}, _, _), type text}}}})"]),
      [Col("Campeón", "string"), Col("Rol principal", "string"), Col("Picks", "int64", "#,0"),
       Col("Bans", "int64", "#,0"), Col("Partidas en ventana", "int64", "#,0"),
       Col("Presencia", "double", "0%"), Col("WR bruto", "double", "0%"), Col("WR bruto suavizado", "double", "0%"),
       Col("WR ajustado", "double", "0%"), Col("Efecto del nivel", "double", "+0.0%;-0.0%;0.0%"),
       Col("Elo medio de quien lo elige", "double", "#,0"), Col("Muestra suficiente", "boolean")],
      [Measure("Partidas en la ventana", "MAX ( Campeones[Partidas en ventana] )", "#,0"),
       Measure("Campeones con muestra", "CALCULATE ( COUNTROWS ( Campeones ), Campeones[Muestra suficiente] = TRUE () )", "#,0"),
       Measure("Efecto del nivel (pp)",  # solo con muestra suficiente: con pocas partidas no se interpreta
               "100 * CALCULATE ( AVERAGE ( Campeones[Efecto del nivel] ), KEEPFILTERS ( Campeones[Muestra suficiente] = TRUE () ) )",
               "+0.0;-0.0;0.0"),
       Measure("Color efecto del nivel", f'IF ( [Efecto del nivel (pp)] >= 0, "{S2}", "{S1}" )',
               folder="Formato condicional")])

table("Sinergias",
      m_table("draft/sinergias.csv",
              {"pair": "Pareja", "champ_a": "Campeón A", "champ_b": "Campeón B", "n": "Partidas juntos",
               "winrate": "WR pareja", "synergy": "Sinergia"},
              {"Partidas juntos": "Int64.Type", "WR pareja": "type number", "Sinergia": "type number"}),
      [Col("Pareja", "string"), Col("Campeón A", "string"), Col("Campeón B", "string"),
       Col("Partidas juntos", "int64", "#,0"), Col("WR pareja", "double", "0%"), Col("Sinergia", "double", "0.000")],
      [Measure("Sinergia (pp)", "100 * AVERAGE ( Sinergias[Sinergia] )", "+0.0;-0.0;0.0")])

table("ValorOro",
      m_table("winprob/valor_oro.csv",
              {"minuto": "Minuto", "ventaja_oro": "Ventaja de oro", "p_victoria": "Probabilidad de victoria"},
              {"Minuto": "Int64.Type", "Ventaja de oro": "Int64.Type", "Probabilidad de victoria": "type number"},
              ['Etiqueta = Table.AddColumn(Tipos, "Ventaja", each "+" & Number.ToText([Ventaja de oro], "#,0", "es-ES") & " de oro", type text)']),
      [Col("Minuto", "int64", "0"), Col("Ventaja de oro", "int64", "#,0", hidden=True),
       Col("Probabilidad de victoria", "double", "0%"), Col("Ventaja", "string", sort_by="Ventaja de oro")],
      [Measure("Probabilidad media", "AVERAGE ( ValorOro[Probabilidad de victoria] )", "0%")])

table("MomentosClave",
      m_table("winprob/momentos_clave.csv",
              {"evento": "Evento", "fase": "Fase", "n": "Nº eventos", "delta_pp": "Cambio medio (pp)"},
              {"Nº eventos": "Int64.Type", "Cambio medio (pp)": "type number"}),
      [Col("Evento", "string"), Col("Fase", "string"), Col("Nº eventos", "int64", "#,0"),
       Col("Cambio medio (pp)", "double", "0.0")],
      [Measure("Cambio de probabilidad (pp)",  # media de toda la partida (fase "todas")
               'CALCULATE ( AVERAGE ( MomentosClave[Cambio medio (pp)] ), KEEPFILTERS ( MomentosClave[Fase] = "todas" ) )',
               "+0.0;-0.0;0.0")])

RELATIONSHIPS = [("CandidatoMetricas", "ID jugador", "Candidatos", "ID jugador"),
                 ("Similares", "ID jugador", "Candidatos", "ID jugador")]

LEER_CSV = """(ruta as text) as table =>
let
    Contenido = Csv.Document(Web.Contents(UrlDatos & "/" & ruta), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Cabeceras = Table.PromoteHeaders(Contenido, [PromoteAllScalars = true]),
    SinVacios = Table.ReplaceValue(Cabeceras, "", null, Replacer.ReplaceValue, Table.ColumnNames(Cabeceras))
in
    SinVacios"""


def indent(text: str, tabs: int) -> str:
    return "\n".join(("\t" * tabs + ln) if ln.strip() else "" for ln in text.splitlines())


def tmdl_table(t: dict) -> str:
    name = t["name"]
    out = [f"table {q(name)}", f"\tlineageTag: {tag('table', name)}", ""]
    for m in t["measures"]:
        if "\n" in m.dax:
            out.append(f"\tmeasure {q(m.name)} = ```")
            out.append(indent(m.dax, 3))
            out.append("\t\t\t```")
        else:
            out.append(f"\tmeasure {q(m.name)} = {m.dax}")
        if m.fmt:
            out.append(f"\t\tformatString: {m.fmt}")
        if m.folder:
            out.append(f"\t\tdisplayFolder: {m.folder}")
        out += [f"\t\tlineageTag: {tag('measure', name, m.name)}", ""]
    for c in t["cols"]:
        out.append(f"\tcolumn {q(c.name)}")
        out.append(f"\t\tdataType: {c.dtype}")
        if c.fmt:
            out.append(f"\t\tformatString: {c.fmt}")
        if c.hidden:
            out.append("\t\tisHidden")
        out.append(f"\t\tlineageTag: {tag('column', name, c.name)}")
        out.append(f"\t\tsummarizeBy: {c.summarize}")
        out.append(f"\t\tsourceColumn: {c.name}")
        if c.sort_by:
            out.append(f"\t\tsortByColumn: {q(c.sort_by)}")
        out += ["", "\t\tannotation SummarizationSetBy = User", ""]
    out += [f"\tpartition {q(name)} = m", "\t\tmode: import", "\t\tsource =", indent(t["m"], 4), "",
            "\tannotation PBI_ResultType = Table", ""]
    return "\n".join(out)


def write_model(base: Path) -> None:
    sm = base / f"{NAME}.SemanticModel"
    write_json(sm / ".platform", {
        "$schema": f"{SCH}/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "SemanticModel", "displayName": NAME},
        "config": {"version": "2.0", "logicalId": tag("semanticmodel", NAME)}})
    write_json(sm / "definition.pbism", {
        "$schema": f"{SCH}/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.2", "settings": {}})
    d = sm / "definition"
    write(d / "database.tmdl", "database\n\tcompatibilityLevel: 1606\n\n")
    order = json.dumps([t["name"] for t in TABLES], ensure_ascii=False)
    model = ["model Model", "\tculture: es-ES", "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
             "\tsourceQueryCulture: es-ES", "\tdataAccessOptions", "\t\tlegacyRedirects",
             "\t\treturnErrorValuesAsNull", "", "annotation __PBI_TimeIntelligenceEnabled = 0", "",
             'annotation PBI_ProTooling = ["DevMode"]', "", f"annotation PBI_QueryOrder = {order}", ""]
    model += [f"ref table {q(t['name'])}" for t in TABLES] + [""]
    write(d / "model.tmdl", "\n".join(model))
    url_list = f'{{"{URL_PAGES}", "{URL_REPO}"}}'
    expr = [f'expression UrlDatos = "{URL_REPO}" meta [IsParameterQuery = true, IsParameterQueryRequired = true, '
            f'Type = type text, List = {url_list}, DefaultValue = "{URL_REPO}"]',
            f"\tlineageTag: {tag('expression', 'UrlDatos')}", "", "\tannotation PBI_ResultType = Text", "",
            "expression LeerCsv = ```", indent(LEER_CSV, 2), "\t\t```",
            f"\tlineageTag: {tag('expression', 'LeerCsv')}", "", "\tannotation PBI_ResultType = Function", ""]
    write(d / "expressions.tmdl", "\n".join(expr))
    rel = []
    for ft, fc, tt, tc in RELATIONSHIPS:
        rel += [f"relationship {tag('rel', ft, fc, tt, tc)}", f"\tfromColumn: {q(ft)}.{q(fc)}",
                f"\ttoColumn: {q(tt)}.{q(tc)}", ""]
    write(d / "relationships.tmdl", "\n".join(rel))
    for t in TABLES:
        write(d / "tables" / f"{t['name']}.tmdl", tmdl_table(t))


# =====================================================================================================
# Informe (PBIR)
# =====================================================================================================

def L(v): return {"expr": {"Literal": {"Value": v}}}
def S(s): return L("'" + str(s).replace("'", "''") + "'")
def B(b): return L("true" if b else "false")
def D(x): return L(f"{x}D")
def color(h): return {"solid": {"color": L(f"'{h}'")}}
def obj(props, selector=None): return {"properties": props, **({"selector": selector} if selector else {})}
def col(e, p): return {"Column": {"Expression": {"SourceRef": {"Entity": e}}, "Property": p}}
def mea(e, p): return {"Measure": {"Expression": {"SourceRef": {"Entity": e}}, "Property": p}}


def color_by(e, p):
    return {"solid": {"color": {"expr": mea(e, p)}}}


def pcol(e, p):
    return {"field": col(e, p), "queryRef": f"{e}.{p}", "nativeQueryRef": p, "active": True}


def pmea(e, p):
    return {"field": mea(e, p), "queryRef": f"{e}.{p}", "nativeQueryRef": p}


def chrome(title=None, subtitle=None, bg=CARD, border=True):
    d = {"title": [obj({"show": B(True), "text": S(title), "fontColor": color(INK), "bold": B(True),
                        "fontSize": D(12), "alignment": S("left"), "titleWrap": B(True)})]
         if title else [obj({"show": B(False)})]}
    if subtitle:
        d["subTitle"] = [obj({"show": B(True), "text": S(subtitle), "fontColor": color(INK2), "fontSize": D(9),
                              "alignment": S("left")})]
    d["background"] = [obj({"show": B(bool(bg)), **({"color": color(bg), "transparency": D(0)} if bg else {})})]
    d["border"] = [obj({"show": B(border), "color": color(RING), "radius": D(8), "width": D(1)})]
    d["visualHeader"] = [obj({"show": B(False)})]
    d["padding"] = [obj({"left": D(10), "right": D(10), "top": D(6), "bottom": D(6)})]
    return d


BARE = {"title": [obj({"show": B(False)})], "background": [obj({"show": B(False)})],
        "border": [obj({"show": B(False)})], "visualHeader": [obj({"show": B(False)})],
        "padding": [obj({"left": D(0), "right": D(0), "top": D(0), "bottom": D(0)})]}


def v_text(runs, align="left"):
    """runs: lista de (texto, tamaño, color, negrita)."""
    return {"visualType": "textbox",
            "objects": {"general": [obj({"paragraphs": [{"horizontalTextAlignment": align, "textRuns": [
                {"value": t, "textStyle": {"fontSize": f"{s}pt", "color": c, "fontWeight": "bold" if b else "normal"}}
                for t, s, c, b in runs]}]})]},
            "visualContainerObjects": dict(BARE), "drillFilterOtherVisuals": True}


def v_shape(fill):
    return {"visualType": "shape",
            "objects": {"shape": [obj({"tileShape": S("rectangle")})],
                        "fill": [obj({"show": B(True), "fillColor": color(fill), "transparency": D(0)}, {"id": "default"})],
                        "outline": [obj({"show": B(False)}, {"id": "default"})]},
            "visualContainerObjects": {"title": [obj({"show": B(False)})], "border": [obj({"radius": D(0)})]},
            "drillFilterOtherVisuals": True}


def v_card(e, m, size=22, label=None):
    return {"visualType": "card",
            "query": {"queryState": {"Values": {"projections": [pmea(e, m)]}}},
            "objects": {"labels": [obj({"show": B(True), "fontSize": D(size), "bold": B(True), "color": color(INK),
                                        "labelDisplayUnits": D(0)})],
                        "categoryLabels": [obj({"show": B(False)})],
                        "wordWrap": [obj({"show": B(True)})]},
            "visualContainerObjects": chrome(label) if label else dict(BARE),
            "drillFilterOtherVisuals": True}


def v_slicer(e, c, title, single=False):
    return {"visualType": "slicer",
            "query": {"queryState": {"Values": {"projections": [pcol(e, c)]}}},
            "objects": {"data": [obj({"mode": S("Dropdown")})],
                        "header": [obj({"show": B(True), "text": S(title)})],
                        "items": [obj({"textSize": D(10), "fontColor": color(INK)})],
                        "selection": [obj({"selectAllCheckboxEnabled": B(not single), "singleSelect": B(single)})],
                        "general": [obj({"selfFilterEnabled": B(True)})]},
            "visualContainerObjects": chrome(None), "drillFilterOtherVisuals": True}


def axis(grid=False, extra=None):
    p = {"show": B(True), "showAxisTitle": B(False), "fontSize": D(9), "labelColor": color(INK2),
         "gridlineShow": B(grid)}
    if grid:
        p.update({"gridlineColor": color(GRID), "gridlineThickness": D(1), "gridlineStyle": S("solid")})
    p.update(extra or {})
    return p


def v_bar(e_cat, c_cat, measures, title, subtitle=None, sort_by=None, sort_dir="Descending", fill=None,
          fill_measure=None, legend=False, ref=None, colors=None):
    """Barras horizontales; measures = [(tabla, medida)]."""
    sort_field = sort_by or mea(*measures[0])
    v = {"visualType": "clusteredBarChart",
         "query": {"queryState": {"Category": {"projections": [pcol(e_cat, c_cat)]},
                                  "Y": {"projections": [pmea(e, m) for e, m in measures]}},
                   "sortDefinition": {"sort": [{"field": sort_field, "direction": sort_dir}], "isDefaultSort": True}},
         "objects": {"categoryAxis": [obj(axis(extra={"maxMarginFactor": D(40), "concatenateLabels": B(False)}))],
                     "valueAxis": [obj(axis(grid=True))],
                     "labels": [obj({"show": B(True), "labelPosition": S("OutsideEnd"), "fontSize": D(8),
                                     "color": color(INK2)})],
                     "legend": [obj({"show": B(legend), "position": S("TopLeft"), "showTitle": B(False),
                                     "fontSize": D(9), "labelColor": color(INK2)})]},
         "visualContainerObjects": chrome(title, subtitle), "drillFilterOtherVisuals": True}
    if fill_measure:
        v["objects"]["dataPoint"] = [obj({"fill": color_by(*fill_measure)})]
    elif colors:
        v["objects"]["dataPoint"] = [obj({"fill": color(h)}, {"metadata": f"{e}.{m}"})
                                     for (e, m), h in zip(measures, colors, strict=True)]
    elif fill:
        v["objects"]["dataPoint"] = [obj({"fill": color(fill)})]
    if ref is not None:
        v["objects"]["y1AxisReferenceLine"] = [obj({
            "show": B(True), "value": D(ref[0]), "lineColor": color(MUTED), "style": S("dashed"),
            "transparency": D(0), "displayName": S(ref[1]), "dataLabelShow": B(True),
            "dataLabelColor": color(INK2), "dataLabelText": S("Name"),
            "dataLabelHorizontalPosition": S("Right"), "dataLabelVerticalPosition": S("Above")}, {"id": "0"})]
    return v


def v_line(e, c_cat, m, series, title, subtitle=None):
    return {"visualType": "lineChart",
            "query": {"queryState": {"Category": {"projections": [pcol(e, c_cat)]},
                                     "Y": {"projections": [pmea(e, m)]},
                                     "Series": {"projections": [pcol(e, series)]}},
                      "sortDefinition": {"sort": [{"field": col(e, c_cat), "direction": "Ascending"}],
                                         "isDefaultSort": True}},
            "objects": {"categoryAxis": [obj(axis(extra={"axisType": S("Categorical")}))],
                        "valueAxis": [obj(axis(grid=True, extra={"start": D(0.5), "end": D(1)}))],
                        "legend": [obj({"show": B(True), "position": S("TopLeft"), "showTitle": B(False),
                                        "fontSize": D(9), "labelColor": color(INK2)})],
                        "labels": [obj({"show": B(False)})],
                        "lineStyles": [obj({"strokeWidth": D(2), "showMarker": B(True), "markerShape": S("circle"),
                                            "markerSize": D(5), "lineStyle": S("solid")})]},
            "visualContainerObjects": chrome(title, subtitle), "drillFilterOtherVisuals": True}


def v_table(fields, title, subtitle=None, sort=None, font_measure=None):
    """fields: lista de ("c"|"m", tabla, nombre); sort: (campo, dirección)."""
    proj = [pcol(e, n) if k == "c" else pmea(e, n) for k, e, n in fields]
    query = {"queryState": {"Values": {"projections": proj}}}
    if sort:
        query["sortDefinition"] = {"sort": [{"field": sort[0], "direction": sort[1]}], "isDefaultSort": True}
    values = [obj({"fontSize": D(10), "fontColor": color(INK), "backColorPrimary": color(CARD),
                   "backColorSecondary": color("#F7F8FA")})]
    if font_measure:
        target, (e, m) = font_measure
        values.append(obj({"fontColor": color_by(e, m), "bold": B(True)}, {"metadata": target}))
    return {"visualType": "tableEx", "query": query,
            "objects": {"columnHeaders": [obj({"fontSize": D(10), "bold": B(True), "fontColor": color(CARD),
                                               "backColor": color(HEADER), "alignment": S("Left"),
                                               "wordWrap": B(True)})],
                        "values": values,
                        "grid": [obj({"gridVertical": B(False), "gridHorizontal": B(True),
                                      "gridHorizontalColor": color(GRID), "rowPadding": D(3),
                                      "outlineColor": color(GRID), "textSize": D(10)})],
                        "total": [obj({"totals": B(False)})]},
            "visualContainerObjects": chrome(title, subtitle), "drillFilterOtherVisuals": True}


class Page:
    W, H = 1600, 900

    def __init__(self, key, display):
        self.key, self.display, self.visuals, self.z = vid("page/" + key), display, [], 0

    def add(self, seed, x, y, w, h, visual, filters=None):
        self.z += 1000
        c = {"$schema": SCH_VC, "name": vid(self.key + seed),
             "position": {"x": x, "y": y, "z": self.z, "height": h, "width": w, "tabOrder": self.z},
             "visual": visual}
        if filters:
            c["filterConfig"] = filters
        if visual["visualType"] in ("shape", "textbox"):
            c["howCreated"] = "InsertVisualButton"
        self.visuals.append(c)

    def header(self, title, subtitle):
        self.add("hdr", 0, 0, self.W, 76, v_shape(HEADER))
        self.add("hdr_t", 24, 10, 1200, 34, v_text([(title, 18, CARD, True)]))
        self.add("hdr_s", 24, 44, 1500, 26, v_text([(subtitle, 10, "#C9D6EA", False)]))

    def footer(self, text):
        self.add("ftr", 24, self.H - 24, self.W - 48, 20, v_text([(text, 8, MUTED, False)]))

    def json(self):
        return {"$schema": SCH_PAGE, "name": self.key, "displayName": self.display, "displayOption": "FitToPage",
                "height": self.H, "width": self.W,
                "objects": {"background": [obj({"color": color(PLANE), "transparency": D(0)})],
                            "outspace": [obj({"color": color(PLANE)})]}}


FOOT = ("Datos: Oracle's Elixir (oracleselixir.com) y API de Riot Games · origen configurable en el parámetro "
        "UrlDatos · generado con scripts/build_powerbi.py")


def page_scouting() -> Page:
    p = Page("scouting", "1 · Scouting ERL")
    p.header("Scouting de ERL · ficha de jugador",
             "Haz clic en un jugador del ranking: a la derecha, su perfil por métrica (percentil frente a su rol en ERL) "
             "y los jugadores de LEC más parecidos.")
    for i, (c, t) in enumerate((("Rol", "Rol"), ("Liga", "Liga"), ("Lista corta", "Lista corta"),
                                ("Fiabilidad", "Fiabilidad"))):
        p.add(f"sl{i}", 24 + i * 222, 92, 210, 58, v_slicer("Candidatos", c, t))
    p.add("rank", 24, 164, 900, 704, v_table(
        [("c", "Candidatos", "Jugador"), ("c", "Candidatos", "Equipo"), ("c", "Candidatos", "Liga"),
         ("c", "Candidatos", "Rol"), ("c", "Candidatos", "Partidas"), ("c", "Candidatos", "Percentil score"),
         ("c", "Candidatos", "Fiabilidad"), ("c", "Candidatos", "Estilo")],
        "Ranking de candidatos", "Score por rol ajustado por liga y parche; percentil dentro de su rol en ERL",
        sort=(col("Candidatos", "Percentil score"), "Descending")))
    x, w = 940, 636
    p.add("bgsel", x, 92, w, 72, v_shape(CARD))
    p.add("sel", x + 12, 96, w - 24, 38, v_card("Candidatos", "Jugador seleccionado", 18))
    p.add("sty", x + 12, 134, w - 24, 26, v_card("Candidatos", "Estilo seleccionado", 10))
    tw = (w - 24) // 3
    for i, (m, lab) in enumerate((("Nº partidas", "Partidas"), ("Percentil del jugador", "Percentil del score"),
                                  ("Fiabilidad del dato", "Fiabilidad"))):
        p.add(f"k{i}", x + i * (tw + 12), 176, tw, 92, v_card("Candidatos", m, 20, lab))
    p.add("prof", x, 280, w, 380, v_bar(
        "CandidatoMetricas", "Métrica", [("CandidatoMetricas", "Percentil medio")], "Perfil por métrica",
        "Percentil frente a su rol en ERL (50 = mediana)", fill=S1, ref=(50, "Mediana")))
    p.add("sim", x, 672, w, 196, v_table(
        [("c", "Similares", "Puesto"), ("c", "Similares", "Jugador LEC"), ("c", "Similares", "Equipo LEC"),
         ("m", "Similares", "Similitud media")],
        "Jugadores de LEC más parecidos", None, sort=(col("Similares", "Puesto"), "Ascending")))
    p.footer(FOOT)
    return p


def page_rival() -> Page:
    p = Page("rival", "2 · Informe de rival")
    p.header("Informe de rival", "Elige un rival: cada indicador frente a la media de su liga en el mismo periodo "
             "(últimos parches, plantilla actual).")
    p.add("sl", 24, 92, 360, 58, v_slicer("RivalKPIs", "Rival", "Rival", single=True))
    p.add("bgsel", 400, 92, 760, 58, v_shape(CARD))
    p.add("sel", 412, 98, 736, 46, v_card("RivalKPIs", "Rival seleccionado", 18))
    p.add("n", 1176, 92, 400, 58, v_card("RivalKPIs", "Partidas analizadas", 18, "Partidas analizadas"))
    p.add("tab", 24, 164, 760, 704, v_table(
        [("c", "RivalKPIs", "Indicador"), ("m", "RivalKPIs", "Valor del rival"),
         ("m", "RivalKPIs", "Media de la liga"), ("m", "RivalKPIs", "Diferencia con la liga")],
        "Indicadores del rival", "Diferencia en puntos porcentuales (pp) para los porcentajes",
        sort=(col("RivalKPIs", "Indicador"), "Ascending")))
    p.add("bar", 800, 164, 776, 704, v_bar(
        "RivalKPIs", "Indicador", [("RivalKPIs", "Rival (%)"), ("RivalKPIs", "Liga (%)")],
        "Porcentajes: rival frente a la liga", "Azul: rival · gris: media de la liga",
        sort_by=col("RivalKPIs", "Indicador"), sort_dir="Ascending", legend=True, colors=[S1, NEUTRAL]))
    p.footer(FOOT)
    return p


def page_draft() -> Page:
    p = Page("draft", "3 · Draft")
    p.header("Draft: ¿buen campeón o campeón de buenos equipos?",
             "Efecto del nivel = winrate bruto − winrate ajustado por el Elo de quien lo elige. Naranja: su winrate "
             "se explica por el nivel de los equipos (sobrevalorado); azul: gana más de lo esperado.")
    p.add("sl0", 24, 92, 210, 58, v_slicer("Campeones", "Rol principal", "Rol"))
    p.add("k0", 250, 92, 210, 58, v_card("Campeones", "Partidas en la ventana", 16, "Partidas en la ventana"))
    p.add("k1", 476, 92, 210, 58, v_card("Campeones", "Campeones con muestra", 16, "Campeones con muestra"))
    p.add("eff", 24, 164, 662, 704, v_bar(
        "Campeones", "Campeón", [("Campeones", "Efecto del nivel (pp)")], "Efecto del nivel (puntos de winrate)",
        "Solo campeones con muestra suficiente", fill_measure=("Campeones", "Color efecto del nivel")))
    p.add("tab", 702, 92, 874, 520, v_table(
        [("c", "Campeones", "Campeón"), ("c", "Campeones", "Rol principal"), ("c", "Campeones", "Picks"),
         ("c", "Campeones", "Presencia"), ("c", "Campeones", "WR bruto"), ("c", "Campeones", "WR ajustado"),
         ("m", "Campeones", "Efecto del nivel (pp)"), ("c", "Campeones", "Elo medio de quien lo elige")],
        "Campeones del meta actual", "Ordenados por presencia (picks + bans)",
        sort=(col("Campeones", "Presencia"), "Descending"),
        font_measure=("Campeones.Efecto del nivel (pp)", ("Campeones", "Color efecto del nivel"))))
    p.add("syn", 702, 624, 874, 244, v_table(
        [("c", "Sinergias", "Pareja"), ("c", "Sinergias", "Campeón A"), ("c", "Sinergias", "Campeón B"),
         ("c", "Sinergias", "Partidas juntos"), ("c", "Sinergias", "WR pareja"), ("m", "Sinergias", "Sinergia (pp)")],
        "Sinergias", "Lo que gana la pareja por encima de cada campeón por separado (suavizado)",
        sort=(mea("Sinergias", "Sinergia (pp)"), "Descending")))
    p.footer(FOOT)
    return p


def page_winprob() -> Page:
    p = Page("winprob", "4 · Probabilidad de victoria")
    p.header("Probabilidad de victoria: lo que vale una ventaja",
             "Izquierda: competitivo (Oracle's Elixir), modelo solo con oro por minuto. Derecha: cambio medio de "
             "probabilidad cuando ocurre cada evento (ranked minuto a minuto).")
    p.add("gold", 24, 92, 776, 640, v_line(
        "ValorOro", "Minuto", "Probabilidad media", "Ventaja",
        "Probabilidad de ganar según la ventaja de oro y el minuto",
        "La misma ventaja vale menos cuanto más tarde llega"))
    p.add("ev", 816, 92, 760, 640, v_bar(
        "MomentosClave", "Evento", [("MomentosClave", "Cambio de probabilidad (pp)")],
        "Eventos que más cambian la probabilidad", "Puntos porcentuales, media de todas las fases de la partida",
        fill=S1))
    p.add("note", 24, 748, 1552, 110, v_text([(
        "Cómo leerlo: el cambio de un evento incluye lo que pasa a la vez (la pelea que da el barón), así que no es "
        "un efecto causal aislado. Los modelos se evalúan en partidas posteriores a las de entrenamiento; la "
        "calibración y el detalle por minuto están en reports/winprob/RESULTADOS.md.", 10, INK2, False)]))
    p.footer(FOOT)
    return p


def write_report(base: Path, pages: list[Page]) -> None:
    rp = base / f"{NAME}.Report"
    write_json(rp / ".platform", {
        "$schema": f"{SCH}/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "Report", "displayName": NAME},
        "config": {"version": "2.0", "logicalId": tag("report", NAME)}})
    write_json(rp / "definition.pbir", {
        "$schema": f"{SCH}/item/report/definitionProperties/2.0.0/schema.json", "version": "4.0",
        "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    write_json(rp / "definition" / "version.json", {
        "$schema": f"{SCH}/item/report/definition/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    ver = {"visual": "2.5.0", "report": "3.1.0", "page": "2.3.0"}
    write_json(rp / "definition" / "report.json", {
        "$schema": f"{SCH}/item/report/definition/report/3.3.0/schema.json",
        "themeCollection": {
            "baseTheme": {"name": BASE_THEME, "reportVersionAtImport": ver, "type": "SharedResources"},
            "customTheme": {"name": "Heretics", "reportVersionAtImport": ver, "type": "RegisteredResources"}},
        "objects": {"section": [obj({"verticalAlignment": S("Top")})]},
        "resourcePackages": [
            {"name": "SharedResources", "type": "SharedResources",
             "items": [{"name": BASE_THEME, "path": f"BaseThemes/{BASE_THEME}.json", "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources",
             "items": [{"name": "Heretics", "path": "Heretics.json", "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "exportDataMode": "AllowSummarized",
                     "defaultDrillFilterOtherVisuals": True, "allowChangeFilterTypes": True,
                     "useEnhancedTooltips": True, "useDefaultAggregateDisplayName": True}})
    themes = rp / "StaticResources" / "SharedResources" / "BaseThemes"
    themes.mkdir(parents=True, exist_ok=True)
    shutil.copy(ASSETS / f"{BASE_THEME}.json", themes / f"{BASE_THEME}.json")
    write_json(rp / "StaticResources" / "RegisteredResources" / "Heretics.json", {
        "name": "Heretics", "dataColors": [S1, S2, S3, NEUTRAL, "#6B4FD8", "#D9A400", "#E0457B", "#2E8B57"],
        "background": CARD, "foreground": INK, "tableAccent": HEADER,
        "good": S3, "neutral": "#D9A400", "bad": "#E0457B",
        "textClasses": {"label": {"fontFace": "Segoe UI", "fontSize": 9, "color": INK2},
                        "callout": {"fontFace": "Segoe UI Semibold", "fontSize": 22, "color": INK},
                        "title": {"fontFace": "Segoe UI Semibold", "fontSize": 12, "color": INK}}})
    write_json(rp / "definition" / "pages" / "pages.json", {
        "$schema": SCH_PAGES, "pageOrder": [pg.key for pg in pages], "activePageName": pages[0].key})
    for pg in pages:
        d = rp / "definition" / "pages" / pg.key
        write_json(d / "page.json", pg.json())
        for v in pg.visuals:
            write_json(d / "visuals" / v["name"] / "visual.json", v)


def main(out: Path | None = None) -> Path:
    global OUT
    OUT = Path(out) if out else OUT
    for sub in (f"{NAME}.Report", f"{NAME}.SemanticModel"):  # regenerar desde cero (sin tocar .pbi/ local)
        target = OUT / sub
        if target.exists():
            for child in target.iterdir():
                if child.name != ".pbi":
                    shutil.rmtree(child) if child.is_dir() else child.unlink()
    write_model(OUT)
    write_report(OUT, [page_scouting(), page_rival(), page_draft(), page_winprob()])
    write_json(OUT / f"{NAME}.pbip", {
        "$schema": f"{SCH}/pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
        "artifacts": [{"report": {"path": f"{NAME}.Report"}}], "settings": {"enableAutoRecovery": True}})
    print(f"Proyecto escrito en {OUT / (NAME + '.pbip')}")
    return OUT


if __name__ == "__main__":
    import sys

    main(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
