import json
from collections import defaultdict

from simple_error_log import ErrorLocation


class DataStoreErrorLocation(ErrorLocation):
    def __init__(self, path: str, klass: str, attribute: str):
        self.path = path
        self.klass = klass
        self.attribute = attribute

    def to_dict(self):
        return {"path": self.path, "klass": self.klass, "attribute": self.attribute}

    def __str__(self):
        return f"[{self.klass}', '{self.attribute}' @ '{self.path}']"


class DecompositionError(Exception):
    def __init__(self, error: DataStoreErrorLocation, message: str):
        self.error = error
        self.message = message

    def __str__(self):
        return f"error decomposing the '.json' file, {self.message}, at {self.error}"


class DataStore:
    """The instances of a USDM JSON file, by class and by id, each with its path
    and its parent.

    An id can be used more than once in a faulty file. Every instance is kept, so
    the path and the parent belong to the instance and not to its id."""

    def __init__(self, filename: str):
        self.filename = filename
        self.data = None
        self._instances: list[dict] = []
        self._by_klass: dict[str, list[dict]] = defaultdict(list)
        self._by_id: dict[str, list[dict]] = defaultdict(list)
        # Keyed on the identity of the instance, which is safe because the store
        # holds on to every one of them.
        self._path: dict[int, str] = {}
        self._parent: dict[int, dict] = {}

    def decompose(self):
        self.data = self._load_data()
        self._check_study_id(self.data)
        self._path[id(self.data)] = "$"
        self._decompose_children(self.data, "$")

    def all_instances(self) -> list[dict]:
        """Every instance in the file, parents before their children."""
        return list(self._instances)

    def instances_by_klass(self, klass: str) -> list[dict]:
        return list(self._by_klass.get(klass, []))

    def instances_by_id(self, id: str) -> list[dict]:
        """Every instance with the id, which is more than one only in a file that
        uses the id twice."""
        return list(self._by_id.get(id, []))

    def instance_by_id(self, id: str) -> dict | None:
        """The instance with the id, or the last one when there are several."""
        instances = self._by_id.get(id)
        return instances[-1] if instances else None

    def path_of(self, instance: dict) -> str:
        """Where the instance is in the file, such as
        ``$.Study.StudyVersion[0]``."""
        return self._path[id(instance)]

    def parent_of(self, instance: dict) -> dict:
        """The instance that directly holds this one. The parent of the Study is
        the wrapper."""
        return self._parent[id(instance)]

    def nearest(self, instance: dict, klasses: str | list[str]) -> dict | None:
        """The instance itself or the nearest one around it, going by class. None
        when there is none of these classes."""
        klasses = [klasses] if isinstance(klasses, str) else klasses
        current = instance
        while current is not self.data:
            if current["instanceType"] in klasses:
                return current
            current = self.parent_of(current)
        return None

    def _decompose_children(self, parent: dict, parent_path: str) -> None:
        for value in parent.values():
            if isinstance(value, dict):
                self._add_instance(value, parent, parent_path)
            elif isinstance(value, list):
                for index, item in enumerate(value):
                    if isinstance(item, dict):
                        self._add_instance(item, parent, parent_path, f"[{index}]")

    def _add_instance(
        self, instance: dict, parent: dict, parent_path: str, index: str = ""
    ) -> None:
        for attribute in ("id", "instanceType"):
            if attribute not in instance:
                location = DataStoreErrorLocation(
                    parent_path, instance.get("instanceType", ""), attribute
                )
                raise DecompositionError(location, f"missing {attribute} attribute")
        path = f"{parent_path}.{instance['instanceType']}{index}"
        self._instances.append(instance)
        self._by_klass[instance["instanceType"]].append(instance)
        self._by_id[instance["id"]].append(instance)
        self._path[id(instance)] = path
        self._parent[id(instance)] = parent
        self._decompose_children(instance, path)

    def _load_data(self) -> dict:
        with open(self.filename, "r", encoding="utf-8") as file:
            return json.load(file)

    def _check_study_id(self, data):
        # Do not want a null study id though it is permitted
        if "study" not in data:
            location = DataStoreErrorLocation("$", "study", "")
            raise DecompositionError(location, "missing study attribute")
        if "id" not in data["study"]:
            location = DataStoreErrorLocation("$.Study", "study", "id")
            raise DecompositionError(location, "missing id attribute")
        data["study"]["id"] = (
            "$root.study.id" if data["study"]["id"] is None else data["study"]["id"]
        )
