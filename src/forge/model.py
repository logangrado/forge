"""Printable parts and their assembly placements, in millimetres."""

from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

import yaml
from build123d import Location, Part
from pydantic import BaseModel, ValidationError


@dataclass(frozen=True)
class AssemblyInstance:
    name: str
    location: Location

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name or not isinstance(self.location, Location):
            raise ValueError("Instance requires a name and Location")


@dataclass(frozen=True)
class PrintablePart:
    name: str
    shape: Part
    instances: tuple[AssemblyInstance, ...]

    def __post_init__(self):
        if (
            not isinstance(self.name, str)
            or not self.name
            or not isinstance(self.shape, Part)
            or not self.shape.is_valid
            or not self.shape.solids()
        ):
            raise ValueError("Part requires a name and a valid nonempty Part")
        if (
            not isinstance(self.instances, tuple)
            or not self.instances
            or any(not isinstance(instance, AssemblyInstance) for instance in self.instances)
        ):
            raise ValueError("Part requires at least one valid instance")


@dataclass(frozen=True)
class Model:
    parts: tuple[PrintablePart, ...]

    def __post_init__(self):
        if (
            not isinstance(self.parts, tuple)
            or not self.parts
            or any(not isinstance(part, PrintablePart) for part in self.parts)
        ):
            raise ValueError("Model requires at least one valid part")
        names = [part.name for part in self.parts]
        if len(names) != len(set(names)):
            raise ValueError("Duplicate part name")
        names = [instance.name for part in self.parts for instance in part.instances]
        if len(names) != len(set(names)):
            raise ValueError("Duplicate instance name")


class _UniqueKeyLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        self.flatten_mapping(node)
        keys = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            try:
                duplicate = key in keys
                keys.add(key)
            except TypeError as exc:
                raise yaml.constructor.ConstructorError(
                    "while constructing a mapping", node.start_mark, "unhashable key", key_node.start_mark
                ) from exc
            if duplicate:
                raise yaml.constructor.ConstructorError(
                    "while constructing a mapping", node.start_mark, f"duplicate key {key!r}", key_node.start_mark
                )
        return super().construct_mapping(node, deep=deep)


ConfigType = TypeVar("ConfigType", bound=BaseModel)


def load_config(path: str | Path, schema: type[ConfigType]) -> ConfigType:
    try:
        with Path(path).open() as stream:
            data = yaml.load(stream, Loader=_UniqueKeyLoader)
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"Configuration in {path} must be a mapping")
    try:
        return schema.model_validate(data)
    except ValidationError as exc:
        raise ValueError(f"Invalid configuration in {path}: {exc}") from exc
