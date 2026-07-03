"""Naming conversions used by the generators.

A module is named in PascalCase (e.g. ``ProductVariant``). From it we derive:
  - snake_case   -> file names & python identifiers  (product_variant)
  - snake plural -> table name & route prefix         (product_variants)
  - Pascal       -> class name base                   (ProductVariant)
"""

import re


def to_snake(name: str) -> str:
    s = re.sub(r"(.)([A-Z][a-z]+)", r"\1_\2", name)
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s)
    return s.replace("-", "_").replace(" ", "_").lower()


def to_pascal(name: str) -> str:
    parts = re.split(r"[_\-\s]+", to_snake(name))
    return "".join(p[:1].upper() + p[1:] for p in parts if p)


def to_camel(name: str) -> str:
    pascal = to_pascal(name)
    return pascal[:1].lower() + pascal[1:]


def plural(snake: str) -> str:
    # simple, predictable pluralisation (matches the old `${name}s` convention)
    if snake.endswith(("s", "x", "z", "ch", "sh")):
        return snake + "es"
    if snake.endswith("y") and snake[-2:-1] not in "aeiou":
        return snake[:-1] + "ies"
    return snake + "s"


class Names:
    def __init__(self, raw: str) -> None:
        self.snake = to_snake(raw)          # product_variant
        self.pascal = to_pascal(raw)        # ProductVariant
        self.camel = to_camel(raw)          # productVariant
        self.snake_plural = plural(self.snake)  # product_variants

    def __repr__(self) -> str:
        return f"Names(pascal={self.pascal}, snake={self.snake}, plural={self.snake_plural})"
