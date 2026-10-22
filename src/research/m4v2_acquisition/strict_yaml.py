"""Fail-closed YAML for governance records (acquisition authorization, Stage-B verification record).

Accepted: ONE block or flow document of mappings, sequences and plain or quoted scalars. Implicit typing is
reduced to exactly three forms: `true`/`false` (bool), `null`, and decimal integers without sign or leading
zeros other than `0` (and an optional leading `-`); every other plain scalar is a string. Hence `yes`, `on`,
`True`, `TRUE`, `1.0`, `0x10`, `1_000`, `~` and unquoted dates are NOT booleans, floats, integers, nulls
or dates.
Refused (`YamlRejected`): invalid UTF-8 or YAML, more than one document, duplicate mapping keys at any
depth, non-string keys, merge keys (`<<`), anchors, aliases and explicit tags (`!!bool`, `!foo`, ...).
`check_schema` then matches the loaded value EXACTLY: mappings must have exactly the listed keys, and every
leaf has an exact type (`type(v) is T`; a bool is never an int) or satisfies a predicate.
"""
from __future__ import annotations

import re
from typing import Any, Callable, Iterable, Optional

import yaml


class YamlRejected(Exception):
    pass


class SchemaMismatch(Exception):
    def __init__(self, path: str):
        self.path = path
        super().__init__(path)


class _StrictLoader(yaml.SafeLoader):
    pass


_StrictLoader.yaml_implicit_resolvers = {}
_StrictLoader.add_implicit_resolver("tag:yaml.org,2002:bool", re.compile(r"^(?:true|false)$"), list("tf"))
_StrictLoader.add_implicit_resolver("tag:yaml.org,2002:null", re.compile(r"^null$"), ["n"])
_StrictLoader.add_implicit_resolver("tag:yaml.org,2002:int", re.compile(r"^-?(?:0|[1-9][0-9]*)$"), list("-0123456789"))


def _construct_mapping(loader, node, deep=False):
    if not isinstance(node, yaml.MappingNode):
        raise YamlRejected("expected a mapping")
    seen = set()
    for key_node, _ in node.value:
        if not isinstance(key_node, yaml.ScalarNode) or key_node.tag != "tag:yaml.org,2002:str" or key_node.value == "<<":
            raise YamlRejected("mapping keys must be plain strings")
        if key_node.value in seen:
            raise YamlRejected("duplicate mapping key")
        seen.add(key_node.value)
    return {loader.construct_object(k, deep=True): loader.construct_object(v, deep=True) for k, v in node.value}


_StrictLoader.add_constructor("tag:yaml.org,2002:map", _construct_mapping)


def load(data: bytes) -> Any:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise YamlRejected("not UTF-8") from None
    if text.startswith("﻿"):
        raise YamlRejected("byte-order mark")
    try:
        docs = 0
        for ev in yaml.parse(text, Loader=_StrictLoader):
            if isinstance(ev, yaml.DocumentStartEvent):
                docs += 1
            if isinstance(ev, yaml.AliasEvent) or getattr(ev, "anchor", None) is not None:
                raise YamlRejected("anchors and aliases are not permitted")
            if isinstance(ev, (yaml.ScalarEvent, yaml.MappingStartEvent, yaml.SequenceStartEvent)) and ev.tag is not None:
                raise YamlRejected("explicit tags are not permitted")
        if docs != 1:
            raise YamlRejected("exactly one YAML document is required")
        return yaml.load(text, Loader=_StrictLoader)
    except YamlRejected:
        raise
    except yaml.YAMLError:
        raise YamlRejected("malformed YAML") from None


class ListOf:
    def __init__(self, item, length: Optional[int] = None):
        self.item, self.length = item, length


class MapOf:
    """A mapping with string keys (exactly `keys` when given) and values matching `value`."""

    def __init__(self, value, keys: Optional[Iterable[str]] = None):
        self.value, self.keys = value, (None if keys is None else frozenset(keys))


def check_schema(value: Any, schema: Any, path: str = "$") -> None:
    if isinstance(schema, dict):
        if type(value) is not dict or set(value) != set(schema):
            raise SchemaMismatch(path)
        for k, sub in schema.items():
            check_schema(value[k], sub, f"{path}.{k}")
    elif isinstance(schema, ListOf):
        if type(value) is not list or (schema.length is not None and len(value) != schema.length):
            raise SchemaMismatch(path)
        for i, v in enumerate(value):
            check_schema(v, schema.item, f"{path}[{i}]")
    elif isinstance(schema, MapOf):
        if type(value) is not dict or any(type(k) is not str for k in value) or \
                (schema.keys is not None and set(value) != schema.keys):
            raise SchemaMismatch(path)
        for k, v in value.items():
            check_schema(v, schema.value, f"{path}.{k}")
    elif schema in (bool, int, str):
        if type(value) is not schema:
            raise SchemaMismatch(path)
    elif callable(schema):
        if not schema(value):
            raise SchemaMismatch(path)
    else:                                                    # pragma: no cover -- schema definition error
        raise TypeError("invalid schema")


# --- shared predicates -------------------------------------------------------------------------------------
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_HEX40 = re.compile(r"^[0-9a-f]{40}$")
_DATE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
_UTC = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")


def hex64(v) -> bool:
    return type(v) is str and _HEX64.match(v) is not None


def hex40(v) -> bool:
    return type(v) is str and _HEX40.match(v) is not None


def text(v) -> bool:
    return type(v) is str and v.strip() != ""


def iso_date(v) -> bool:
    import datetime as dt
    if type(v) is not str or not _DATE.match(v):
        return False
    try:
        dt.date.fromisoformat(v)
        return True
    except ValueError:
        return False


def utc_seconds(v) -> bool:
    return type(v) is str and _UTC.match(v) is not None


def fingerprint(v) -> bool:
    return type(v) is str and v.startswith("sha256:") and hex64(v[7:])


Predicate = Callable[[Any], bool]
