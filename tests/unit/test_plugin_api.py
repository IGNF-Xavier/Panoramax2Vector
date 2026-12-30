"""The plugin class must keep the entry points QGIS calls by name.

Regression guard: QGIS looks up ``initGui`` and ``unload`` dynamically, so a
missing one only shows up as a dialog at load or unload time, never as an
import error.
"""

import ast
from pathlib import Path

PLUGIN_MAIN = Path(__file__).parents[2] / "panoramax2vector" / "plugin_main.py"

#: Methods QGIS calls by name on a plugin instance.
QGIS_ENTRY_POINTS = ("__init__", "initGui", "unload")


def _methods(path: Path, class_name: str) -> set:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            return {
                item.name for item in node.body if isinstance(item, ast.FunctionDef)
            }
    raise AssertionError(f"class {class_name} not found in {path}")


def test_plugin_exposes_the_qgis_entry_points():
    methods = _methods(PLUGIN_MAIN, "Panoramax2VectorPlugin")
    for entry_point in QGIS_ENTRY_POINTS:
        assert entry_point in methods, f"{entry_point}() is missing"


def test_every_connected_slot_exists():
    """Anything wired with `self.<name>` in initGui must be defined."""
    source = PLUGIN_MAIN.read_text(encoding="utf-8")
    methods = _methods(PLUGIN_MAIN, "Panoramax2VectorPlugin")
    tree = ast.parse(source)
    referenced = set()
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "connect"
        ):
            for argument in node.args:
                if (
                    isinstance(argument, ast.Attribute)
                    and isinstance(argument.value, ast.Name)
                    and argument.value.id == "self"
                ):
                    referenced.add(argument.attr)
    unknown = {
        name
        for name in referenced
        if name not in methods and not name.startswith("action_")
    }
    assert not unknown, f"slots connected but not defined: {sorted(unknown)}"
