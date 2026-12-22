"""Read bounded, plain YAML data from a single catalog file."""

from collections.abc import Hashable
from pathlib import Path

import yaml
from yaml.nodes import MappingNode, ScalarNode
from yaml.tokens import AliasToken, AnchorToken

MAX_FILE_BYTES = 64 * 1024


class ParseError(ValueError):
    def __init__(self, message: str, field: str = "") -> None:
        super().__init__(message)
        self.field = field


# The same safe subset, parsed by libyaml when PyYAML was built with it.
_SafeLoader: type[yaml.SafeLoader] = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


class CatalogLoader(_SafeLoader):  # type: ignore[misc,valid-type]
    def construct_mapping(
        self, node: MappingNode, deep: bool = False
    ) -> dict[Hashable, object]:
        keys: set[str] = set()
        for key, _ in node.value:
            if not isinstance(key, ScalarNode) or key.tag != "tag:yaml.org,2002:str":
                raise ParseError("YAML mapping keys must be strings")
            if key.value in keys:
                raise ParseError(f"duplicate YAML key {key.value!r}", key.value)
            keys.add(key.value)
        built: dict[Hashable, object] = super().construct_mapping(node, deep=deep)
        return built


def parse_yaml(path: Path) -> object:
    with path.open("rb") as stream:
        content = stream.read(MAX_FILE_BYTES + 1)
    return parse_yaml_bytes(content)


def parse_yaml_bytes(content: bytes) -> object:
    """Parse bounded UTF-8 YAML data, rejecting duplicate keys and aliases."""
    if len(content) > MAX_FILE_BYTES:
        raise ParseError(f"YAML file exceeds {MAX_FILE_BYTES} bytes")
    try:
        source = content.decode("utf-8")
        for token in yaml.scan(source, Loader=CatalogLoader):
            if isinstance(token, (AliasToken, AnchorToken)):
                raise ParseError("YAML anchors and aliases are unsupported")
        return yaml.load(source, Loader=CatalogLoader)
    except yaml.MarkedYAMLError as error:
        mark = error.problem_mark
        location = f" at line {mark.line + 1}, column {mark.column + 1}" if mark else ""
        raise ParseError(f"invalid or unsupported YAML{location}") from error
    except (UnicodeError, yaml.YAMLError, RecursionError) as error:
        raise ParseError("invalid UTF-8 YAML or excessive nesting") from error
