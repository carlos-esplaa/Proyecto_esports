"""El proyecto de Power BI se genera y cada campo que usa el informe existe en el modelo."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load():
    spec = importlib.util.spec_from_file_location("build_powerbi", ROOT / "scripts" / "build_powerbi.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _refs(node, out):
    if isinstance(node, dict):
        for kind in ("Column", "Measure"):
            if kind in node and "SourceRef" in node[kind].get("Expression", {}):
                out.append((kind, node[kind]["Expression"]["SourceRef"].get("Entity"), node[kind]["Property"]))
        for v in node.values():
            _refs(v, out)
    elif isinstance(node, list):
        for v in node:
            _refs(v, out)


def test_powerbi_project(tmp_path):
    mod = _load()
    out = mod.main(tmp_path)
    cols = {(t["name"], c.name) for t in mod.TABLES for c in t["cols"]}
    meas = {(t["name"], m.name) for t in mod.TABLES for m in t["measures"]}
    assert len({m for _, m in meas}) == len(meas), "nombres de medida repetidos"
    visuals = list((out / "Heretics.Report" / "definition" / "pages").rglob("visual.json"))
    assert len(visuals) > 30
    for v in visuals:
        data = json.loads(v.read_text(encoding="utf-8"))
        assert data["name"] == v.parent.name
        refs = []
        _refs(data.get("visual", {}), refs)
        for kind, entity, prop in refs:
            assert (entity, prop) in (cols if kind == "Column" else meas), f"{v}: {kind} {entity}.{prop}"
    model = (out / "Heretics.SemanticModel" / "definition" / "model.tmdl").read_text(encoding="utf-8")
    for t in mod.TABLES:
        assert (out / "Heretics.SemanticModel" / "definition" / "tables" / f"{t['name']}.tmdl").exists()
        assert t["name"] in model
    assert (out / "Heretics.pbip").exists()
