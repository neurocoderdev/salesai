"""Code generation: renders module layer files from templates and wires them
into the router/model registries via marker-based insertion.
"""

from pathlib import Path
from string import Template

from cli.naming import Names

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = Path(__file__).resolve().parent / "templates"

# layer -> (target dir under app/, filename suffix)
LAYERS = {
    "model": ("models", ""),
    "dto": ("dtos", ""),
    "repository": ("repositories", ""),
    "service": ("services", ""),
    "controller": ("controllers", ""),
    "router": ("routers", ""),
}


def _render(layer: str, names: Names) -> str:
    tmpl = (TEMPLATES / f"{layer}.py.tmpl").read_text()
    return Template(tmpl).substitute(
        pascal=names.pascal,
        snake=names.snake,
        camel=names.camel,
        plural=names.snake_plural,
    )


def _target_path(layer: str, names: Names) -> Path:
    subdir, _ = LAYERS[layer]
    return ROOT / "app" / subdir / f"{names.snake}.py"


def generate_layer(layer: str, module: str, *, force: bool = False, skip: bool = False) -> str:
    names = Names(module)
    path = _target_path(layer, names)
    if path.exists():
        if skip:
            return f"skipped (exists): {path.relative_to(ROOT)}"
        if not force:
            raise FileExistsError(
                f"{path.relative_to(ROOT)} already exists. Use --force to overwrite or --skip to skip."
            )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_render(layer, names))
    if layer == "router":
        register_router(names)
    if layer == "model":
        register_model(names)
    return f"generated: {path.relative_to(ROOT)}"


def _insert_between(text: str, start: str, end: str, line: str) -> str:
    """Insert `line` just before the `end` marker if not already present."""
    if line.strip() in text:
        return text
    idx = text.index(end)
    # find the start of the line the end-marker sits on to preserve indentation
    line_start = text.rfind("\n", 0, idx) + 1
    indent = text[line_start:idx]
    return text[:line_start] + f"{indent}{line.strip()}\n" + text[line_start:]


def register_router(names: Names) -> None:
    reg = ROOT / "app" / "routers" / "registry.py"
    text = reg.read_text()
    import_line = f"from app.routers.{names.snake} import router as {names.snake}_router"
    include_line = (
        f'app.include_router({names.snake}_router, '
        f'prefix=f"{{prefix}}/{names.snake_plural}", tags=["{names.snake}"])'
    )
    text = _insert_between(text, "# ROUTER-IMPORTS-START", "# ROUTER-IMPORTS-END", import_line)
    text = _insert_between(text, "# REGISTER-ROUTES-START", "# REGISTER-ROUTES-END", include_line)
    reg.write_text(text)


def register_model(names: Names) -> None:
    reg = ROOT / "app" / "models" / "__init__.py"
    text = reg.read_text()
    import_line = f"from app.models.{names.snake} import {names.pascal}"
    export_line = f'"{names.pascal}",'
    text = _insert_between(text, "# MODEL-IMPORTS-START", "# MODEL-IMPORTS-END", import_line)
    text = _insert_between(text, "# MODEL-EXPORTS-START", "# MODEL-EXPORTS-END", export_line)
    reg.write_text(text)


def generate_module(module: str, *, force: bool = False, skip: bool = False) -> list[str]:
    results = []
    # order matters: model & dto first (imported by others)
    for layer in ("model", "dto", "repository", "service", "controller", "router"):
        results.append(generate_layer(layer, module, force=force, skip=skip))
    return results


def remove_module(module: str) -> list[str]:
    names = Names(module)
    results = []
    for layer in LAYERS:
        path = _target_path(layer, names)
        if path.exists():
            path.unlink()
            results.append(f"removed: {path.relative_to(ROOT)}")
    _unregister_router(names)
    _unregister_model(names)
    return results


def _remove_lines_containing(text: str, needle: str) -> str:
    return "\n".join(ln for ln in text.splitlines() if needle not in ln) + "\n"


def _unregister_router(names: Names) -> None:
    reg = ROOT / "app" / "routers" / "registry.py"
    text = reg.read_text()
    text = _remove_lines_containing(text, f"app.routers.{names.snake} import")
    text = _remove_lines_containing(text, f"{names.snake}_router,")
    reg.write_text(text)


def _unregister_model(names: Names) -> None:
    reg = ROOT / "app" / "models" / "__init__.py"
    text = reg.read_text()
    text = _remove_lines_containing(text, f"app.models.{names.snake} import")
    text = _remove_lines_containing(text, f'"{names.pascal}",')
    reg.write_text(text)
