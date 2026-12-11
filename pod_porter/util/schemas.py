"""
Specific Data Schemas for the Pod Porter Application
"""

from typing import Literal
import json
import re
from dataclasses import dataclass

import yaml


@dataclass
class _BaseSchema:
    """Base dataclass schema."""

    def dict(self) -> dict:
        """Get a dict representation of the Dataclass

        :returns: A dict representation of the Dataclass
        """
        return self.__dict__

    def json(self, pretty: bool = False) -> str:
        """Get a JSON representation of the Dataclass

        :param pretty: Get pretty JSON

        :returns: A JSON representation of the Dataclass
        """
        if pretty:
            indent = 4

        else:
            indent = None

        return json.dumps(self.dict(), indent=indent)

    def yaml(self) -> str:
        """Get a YAML representation of the Dataclass

        :returns: A YAML representation of the Dataclass
        """
        return yaml.safe_dump(self.dict(), indent=2)

    @staticmethod
    def validate_string(name: str, value: str) -> None:
        """Validate a string

        :param value: Value to validate
        :param name: Name of the value

        :returns: Nothing; it validates the value

        :raises TypeError: If the value is not a string
        """
        if not isinstance(value, str):
            raise TypeError(f"{name} must be a string, but received {type(value)}")

    @staticmethod
    def validate_string_no_spaces(name: str, value: str) -> None:
        """Validate a string to have no spaces

        :param value: Value to validate
        :param name: Name of the value

        :returns: Nothing; it validates the value

        :raises ValueError: If the value contains spaces
        """
        regex = re.compile(r"^\S+$")

        if not regex.match(value):
            raise ValueError(f"{name} must not contain spaces")

    @staticmethod
    def validate_string_no_spaces_begin_end(name: str, value: str) -> None:
        """Validate a string to have no spaces at the beginning or end

        :param value: Value to validate
        :param name: Name of the value

        :returns: Nothing; it validates the value

        :raises ValueError: If the value starts or ends with spaces
        """
        regex = re.compile(r"^\S.*\S$")

        if not regex.match(value):
            raise ValueError(f"{name} must not contain spaces at the beginning or end")

    @staticmethod
    def validate_api_version(name: str, value: str) -> None:
        """Validate the api version

        :param value: Value to validate
        :param name: Name of the value

        :returns: Nothing; it validates the value

        :raises ValueError: If the API version is unsupported
        """
        allowed_versions = ["v1"]

        if value not in allowed_versions:
            raise ValueError(f"{name} must be one of {allowed_versions}")

    @staticmethod
    def validate_semantic_version(name: str, value: str) -> None:
        """Validate a string is a semantic version

        :param value: Value to validate
        :param name: Name of the value

        :returns: Nothing; it validates the value

        :raises ValueError: If the value is not a semantic version
        """
        regex = re.compile(r"^\d+\.\d+\.\d+$")

        if not regex.match(value):
            raise ValueError(f"{name} must be a semantic version")


@dataclass
class MapSchema(_BaseSchema):
    """Map.yaml Schema

    :cvar api_version: Name of the inventory
    :cvar name: Name of the inventory
    :cvar description: Description of the inventory
    :cvar version: Version of the inventory
    :cvar app_version: Application version of the inventory

    :returns: Nothing; it defines the map schema
    """

    api_version: Literal["v1"]
    name: str
    description: str
    version: str
    app_version: str

    def __post_init__(self) -> None:
        """Validate the map schema fields.

        :returns: Nothing; it validates the schema fields

        :raises TypeError: If a field has an invalid type
        :raises ValueError: If a field has an invalid value
        """
        self.validate_api_version("api_version", self.api_version)
        self.validate_string_no_spaces("name", self.name)
        self.validate_string_no_spaces_begin_end("description", self.description)
        self.validate_semantic_version("version", self.version)
        self.validate_string_no_spaces("app_version", self.app_version)
