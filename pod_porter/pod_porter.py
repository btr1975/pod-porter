"""
Pod Porter Main Application
"""

from typing import Any, List, Optional, TypedDict
from pathlib import Path
import json
import os
from yaml import safe_load, safe_dump
from jsonschema import validate, Draft202012Validator, ValidationError
from pod_porter.render.render import Render
from pod_porter.util.directories import create_temp_working_directory, delete_temp_working_directory
from pod_porter.util.file_read_write import write_file, extract_tar_gz_file
from pod_porter.util.schemas import MapSchema

JSON_SCHEMA_FORMAT_CHECKERS = Draft202012Validator.FORMAT_CHECKER
COMPOSE_SPEC: Path = Path(__file__).parent.joinpath("render").joinpath("compose_spec").joinpath("compose-spec.json")
ComposeData = dict[str, dict[str, Any]]


def validate_json_against_schema(values_data: dict, json_schema: dict) -> None:
    """Validate a data set against a JSON schema

    :param values_data: The data to validate
    :param json_schema: The schema to validate against

    :returns: Nothing

    :raises ValueError: If the validation fails
    """
    try:
        validate(instance=values_data, schema=json_schema, format_checker=Draft202012Validator.FORMAT_CHECKER)

    except ValidationError as err:
        readable_error = (
            f"Error in validating compose file!\nArgument Error: {err.args}\n"
            f"In Schema Path: {'.'.join(map(str, err.absolute_path))}"
        )
        raise ValueError(readable_error) from err


class _PorterMap:  # pylint: disable=too-many-instance-attributes
    """A class to represent the PorterMap

    :param path: The path to the directory containing the map.yaml and values.yaml files
    :param release_name: The name of the release
    :param values_override: The path to the yaml to override with
    :param top_level: If the map is a top level map
    :param top_level_path: The path to the top level map

    :returns: Nothing
    """

    def __init__(  # pylint: disable=too-many-arguments,too-many-positional-arguments
        self,
        path: str,
        release_name: Optional[str] = None,
        values_override: Optional[str] = None,
        top_level: bool = True,
        top_level_path: Optional[str] = None,
    ) -> None:
        self._name = os.path.basename(path)
        self._top_level = top_level
        self._top_level_path = os.path.abspath(top_level_path or path)
        self._temp_working_directory = create_temp_working_directory()
        self._path = os.path.abspath(path)
        self._release_name = release_name or "release-name"
        self._map_data = self._get_map()
        self._values_data = self._get_values(values_override=values_override)

        if not self._map_data:
            raise ValueError("map_data is empty")

        self._templates = self._get_templates(templates_path=os.path.join(self._path, "templates"))
        self._pre_render()
        self._templates_pre_render = self._get_templates(templates_path=self._temp_working_directory)
        self._compose: ComposeData = {}
        self._services = self._get_service_templates()
        self._configs = self._get_config_templates()
        self._volumes = self._get_volume_templates()
        self._secrets = self._get_secrets_templates()
        self._networks = self._get_network_templates()

    def __repr__(self) -> str:
        """Return the string representation of the object

        :returns: The string representation of the object
        """
        return f'PorterMap(path="{self._path}", release_name="{self._release_name}")'

    @staticmethod
    def validate_value_json_schema(values_data: dict, values_path: str) -> None:
        """Validate data against a JSON schema.

        :param values_data: The values data to validate
        :param values_path: The path to the values file

        :returns: Nothing it validates the JSON data against the JSON schema
        """
        json_schema_path = os.path.join(os.path.split(values_path)[0], "values-schema.json")

        if not os.path.isfile(json_schema_path):
            return

        with open(json_schema_path, "r", encoding="utf-8") as json_schema_file:
            json_schema = json.load(json_schema_file)

        validate_json_against_schema(values_data=values_data, json_schema=json_schema)

    def get_services(self) -> ComposeData:
        """Get the services data

        :returns: The services data
        """
        return self._services

    def get_configs(self) -> ComposeData:
        """Get the configs data

        :returns: The configs data
        """
        return self._configs

    def get_volumes(self) -> ComposeData:
        """Get the volumes data

        :returns: The volumes data
        """
        return self._volumes

    def get_secrets(self) -> ComposeData:
        """Get the secrets data

        :returns: The secrets data
        """
        return self._secrets

    def get_networks(self) -> ComposeData:
        """Get the networks data

        :returns: The networks data
        """
        return self._networks

    def get_temp_working_directory(self) -> str:
        """Get the temp working directory

        :returns: The working directory
        """
        return self._temp_working_directory

    def get_map_data(self) -> MapSchema:
        """Get the map data

        :returns: The map data
        """
        return self._map_data

    @staticmethod
    def get_yaml_data(path: str) -> dict[str, Any]:
        """Load the data from a yaml file and return it

        :param path: The path to the yaml file

        :returns: The data from the yaml
        """
        with open(path, "r", encoding="utf-8") as file:
            data = safe_load(file.read())

        return data

    @staticmethod
    def _get_templates(templates_path: str) -> List[str]:
        """Get a list of all the template files in the templates directory

        :param templates_path: The path to the templates directory

        :returns: A list of all the template files in the templates directory
        """
        template_files = []

        for item in os.listdir(templates_path):
            if os.path.isfile(os.path.join(templates_path, item)):
                template_files.append(os.path.abspath(os.path.join(templates_path, item)))

        return template_files

    def _get_compose_type_data(self, compose_type: str) -> dict:
        """Get the data for a specific compose type from the templates

        :param compose_type: The compose type to get the data for

        :returns: The data for the compose type
        """
        services: ComposeData = {compose_type: {}}
        for template in self._templates_pre_render:
            template_dict = self.get_yaml_data(template)

            if not template_dict:
                continue

            compose_data = template_dict.get(compose_type)
            if isinstance(compose_data, dict):
                services[compose_type].update(compose_data)

        return services

    def _get_service_templates(self) -> ComposeData:
        """Get the service data from the templates

        :returns: The service data from the templates
        """
        services = self._get_compose_type_data("services")

        self._compose.update(services)

        return services

    def _get_volume_templates(self) -> ComposeData:
        """Get the volume data from the templates

        :returns: The volume data from the templates
        """
        volumes = self._get_compose_type_data("volumes")

        self._compose.update(volumes)

        return volumes

    def _get_network_templates(self) -> ComposeData:
        """Get the network data from the templates

        :returns: The network data from the templates
        """
        networks = self._get_compose_type_data("networks")

        self._compose.update(networks)

        return networks

    def _get_config_templates(self) -> ComposeData:
        """Get the config data from the templates

        :returns: The config data from the templates
        """
        configs = self._get_compose_type_data("configs")

        self._compose.update(configs)

        return configs

    def _get_secrets_templates(self) -> ComposeData:
        """Get the secrets data from the templates

        :returns: The secrets data from the templates
        """
        secrets = self._get_compose_type_data("secrets")

        self._compose.update(secrets)

        return secrets

    def _get_map(self) -> MapSchema:
        """Load the map.yaml file and return the data

        :returns: The validated data from the map.yaml
        """
        map_path = os.path.join(self._path, "Map.yaml")

        if not os.path.isfile(map_path):
            raise FileNotFoundError("Map.yaml not found")

        return MapSchema(**self.get_yaml_data(map_path))

    def _get_values(self, values_override: Optional[str] = None) -> dict[str, Any]:
        """Load the values.yaml file and return the data

        :returns: The data from the values.yaml
        """
        if not values_override:
            values_path = os.path.join(self._top_level_path, "values.yaml")

        else:
            values_path = values_override

        if not os.path.isfile(values_path):
            raise FileNotFoundError(f"values file '{values_path}' not found")

        initial_values: dict[str, Any] = self.get_yaml_data(values_path)
        sub_map_values = initial_values.get("sub_map_values")
        values: dict[str, Any]

        if self._top_level:
            values = initial_values
            self.validate_value_json_schema(values_data=values, values_path=values_path)

        elif not isinstance(sub_map_values, dict) or not sub_map_values.get(self._name):
            values_path = os.path.join(self._path, "values.yaml")
            values = self.get_yaml_data(values_path)
            self.validate_value_json_schema(values_data=values, values_path=values_path)

        else:
            values = sub_map_values[self._name]

        return {"values": values, "release": {"name": self._release_name}}

    def _pre_render(self) -> None:
        """Pre-render the templates from the map

        :returns: Nothing it writes rendered templates to the temp working directory
        """
        templates_path = os.path.join(self._path, "templates")
        render_obj = Render(templates_dir=templates_path)
        for path in self._templates:
            template = os.path.split(path)[1]
            write_file(
                self._temp_working_directory,
                template,
                render_obj.from_file(template_name=template, render_vars=self._values_data),
            )


class _MapEntry(TypedDict):
    map_obj: _PorterMap
    map_name: str


class PorterMapsRunner:  # pylint: disable=too-many-instance-attributes
    """A class to represent the PorterMapRunner for collecting and running maps

    :param path: The path to the directory containing the map.yaml and values.yaml files
    :param release_name: The name of the release

    :returns: Nothing
    """

    def __init__(self, path: str, release_name: Optional[str] = None, values_override: Optional[str] = None) -> None:
        self._path = path
        self._release_name = release_name or "release-name"
        self._values_override: Optional[str] = os.path.abspath(values_override) if values_override else None
        self._toplevel_map_data: Optional[MapSchema] = None
        self._all_maps = self._collect_maps()
        self._services: ComposeData = {"services": {}}
        self._configs: ComposeData = {"configs": {}}
        self._volumes: ComposeData = {"volumes": {}}
        self._secrets: ComposeData = {"secrets": {}}
        self._networks: ComposeData = {"networks": {}}
        self._compose: ComposeData = {}
        self._merge_maps()

    def __repr__(self) -> str:
        """Return the string representation of the object

        :returns: The string representation of the object
        """
        return f'PorterMapRunner(path="{self._path}", release_name="{self._release_name}")'

    def get_map_data(self) -> MapSchema:
        """Get the map data

        :returns: The map data
        """
        if self._toplevel_map_data is None:
            raise RuntimeError("top-level map data is not initialized")
        return self._toplevel_map_data

    def _collect_maps(self) -> List[_MapEntry]:
        """Collect all the maps in the directory

        :returns: A list of PorterMap objects
        """
        top_level_map = _PorterMap(
            path=self._path,
            release_name=self._release_name,
            values_override=self._values_override,
            top_level_path=self._path,
        )

        self._toplevel_map_data = top_level_map.get_map_data()

        maps: List[_MapEntry] = [{"map_obj": top_level_map, "map_name": os.path.basename(self._path)}]

        if os.path.isdir(os.path.join(self._path, "maps")):
            for single_map in os.listdir(os.path.join(self._path, "maps")):
                if single_map.endswith(".tar.gz"):
                    tar_path = os.path.join(self._path, "maps", single_map)
                    extract_path = os.path.join(self._path, "maps")
                    extract_tar_gz_file(path=tar_path, output_path=extract_path)

            for single_map in os.listdir(os.path.join(self._path, "maps")):
                if single_map.endswith(".tar.gz"):
                    continue

                maps.append(
                    {
                        "map_obj": _PorterMap(
                            path=os.path.join(self._path, "maps", single_map),
                            release_name=self._release_name,
                            values_override=self._values_override,
                            top_level=False,
                            top_level_path=self._path,
                        ),
                        "map_name": single_map,
                    }
                )

        return maps

    @staticmethod
    def validate_compose_json_schema(compose_data: dict) -> None:
        """Validate the created compose data against the compose spec JSON schema
        https://github.com/compose-spec/compose-spec/blob/main/schema/compose-spec.json

        :param compose_data: The compose data

        :returns: Nothing it validates the JSON data against the JSON schema
        """
        if not COMPOSE_SPEC.is_file():
            raise FileNotFoundError(f"compose file json spec not found {COMPOSE_SPEC.as_posix()}")

        with open(COMPOSE_SPEC.as_posix(), "r", encoding="utf-8") as compose_schema_file:
            compose_json_schema = json.load(compose_schema_file)

        validate_json_against_schema(values_data=compose_data, json_schema=compose_json_schema)

    def render_compose(self) -> str:
        """Render the compose file

        :returns: The rendered compose file
        """
        render_obj = Render()

        compose_rendered = render_obj.from_file(
            template_name="compose-layout.j2", render_vars={"compose_data": safe_dump(self._compose)}
        )

        self.validate_compose_json_schema(compose_data=safe_load(compose_rendered))

        return compose_rendered

    def _merge_maps(self) -> None:
        """Merge all the maps into a single compose file

        :returns: Nothing
        """
        for single_map in self._all_maps:
            map_obj = single_map["map_obj"]
            self._services["services"].update(map_obj.get_services().get("services", {}))
            self._configs["configs"].update(map_obj.get_configs().get("configs", {}))
            self._volumes["volumes"].update(map_obj.get_volumes().get("volumes", {}))
            self._secrets["secrets"].update(map_obj.get_secrets().get("secrets", {}))
            self._networks["networks"].update(map_obj.get_networks().get("networks", {}))
            delete_temp_working_directory(map_obj.get_temp_working_directory())
        self._compose.update(self._services)
        self._compose.update(self._configs)
        self._compose.update(self._volumes)
        self._compose.update(self._secrets)
        self._compose.update(self._networks)
