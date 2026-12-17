"""Validates ML responses against packages/contracts/ml.yaml.

API_CONTRACTS §9, API_TEST_PLAN §4.
"""

from functools import cache
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

CONTRACT_PATH = Path(__file__).resolve().parents[4] / "packages" / "contracts" / "ml.yaml"
CONTRACT_URI = "urn:codesentinel:contracts:ml.yaml"
JSON_MEDIA = "application/json"


@cache
def load_contract() -> dict[str, Any]:
    document: dict[str, Any] = yaml.safe_load(CONTRACT_PATH.read_text(encoding="utf-8"))
    return document


def _escape(segment: str) -> str:
    return segment.replace("~", "~0").replace("/", "~1")


def _resolve(pointer: str) -> Any:
    node: Any = load_contract()
    for part in pointer.split("/")[1:]:
        node = node[part.replace("~1", "/").replace("~0", "~")]
    return node


def _deref(pointer: str) -> str:
    ref = _resolve(pointer).get("$ref")
    return _deref(ref[1:]) if isinstance(ref, str) and ref.startswith("#") else pointer


def documented_operations() -> set[tuple[str, str]]:
    methods = {"get", "post", "put", "patch", "delete"}
    return {
        (method, path)
        for path, item in load_contract()["paths"].items()
        for method in item
        if method in methods
    }


def response_schema_pointer(method: str, path: str, status: int) -> str:
    responses = f"/paths/{_escape(path)}/{method}/responses"
    if str(status) not in _resolve(responses):
        raise AssertionError(f"ml.yaml documents no {status} for {method.upper()} {path}")
    response = _deref(f"{responses}/{status}")
    return f"{response}/content/{_escape(JSON_MEDIA)}/schema"


@cache
def _validator(pointer: str) -> Draft202012Validator:
    resource: Resource[Any] = DRAFT202012.create_resource(load_contract())
    registry: Registry[Any] = Registry().with_resource(CONTRACT_URI, resource)
    return Draft202012Validator({"$ref": f"{CONTRACT_URI}#{pointer}"}, registry=registry)


def schema_errors(pointer: str, body: object) -> list[str]:
    return [
        f"/{'/'.join(str(part) for part in error.absolute_path)} {error.message}"
        for error in _validator(pointer).iter_errors(body)
    ]


def response_errors(method: str, path: str, status: int, body: object) -> list[str]:
    return schema_errors(response_schema_pointer(method, path, status), body)


def component_errors(name: str, body: object) -> list[str]:
    return schema_errors(f"/components/schemas/{_escape(name)}", body)
