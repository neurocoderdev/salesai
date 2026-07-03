"""Field registries for `searchable` and `catalogue` metadata.

The TS scaffold used `@Searchable` / `@Catalogue` decorators to register field
names per model. In Python we register the same metadata declaratively on the
DTO via `search_fields` / `catalogue_fields` class attributes, and expose the
same lookup helpers the repository relies on.
"""

_searchables: dict[str, list[str]] = {}
_catalogues: dict[str, list[str]] = {}


def register_searchables(model_name: str, fields: list[str]) -> None:
    _searchables[model_name] = list(fields)


def register_catalogue(model_name: str, fields: list[str]) -> None:
    _catalogues[model_name] = list(fields)


def get_searchables(model_name: str) -> list[str]:
    return _searchables.get(model_name, [])


def get_catalogue_fields(model_name: str) -> list[str]:
    # id is always included
    return ["id", *_catalogues.get(model_name, [])]
