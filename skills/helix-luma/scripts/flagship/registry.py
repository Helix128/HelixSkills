"""Dynamic sibling registry for the frozen 17-ID flagship architecture."""
from __future__ import annotations

import copy
import importlib
import json
import re
from pathlib import Path

# This is the complete version-1 architecture, not a claim that every module
# is installed. Discovery only accepts records implemented by sibling modules.
FAMILY_MODULES = {
    'optics': ('flagship.optics.halation', 'flagship.optics.bloom'),
    'color': ('flagship.color.grade', 'flagship.color.selective'),
    'bokeh': ('flagship.bokeh.lens', 'flagship.bokeh.depth'),
    'texture': ('flagship.texture.grain', 'flagship.texture.paper'),
    'print': ('flagship.print.duotone', 'flagship.print.riso', 'flagship.print.halftone'),
    'relight': ('flagship.relight.pool', 'flagship.relight.surface'),
    'stylize': ('flagship.stylize.paint',),
    'procedural': ('flagship.procedural.sdf', 'flagship.procedural.flow', 'flagship.procedural.noise'),
}
OPERATION_MODULES = {
    operation: f'{family}.py'
    for family, operations in FAMILY_MODULES.items()
    for operation in operations
}
DEPENDENCIES = ('Pillow>=10.1', 'numpy>=1.24')
_ID = re.compile(r'^flagship\.([a-z]+)\.([a-z]+)$')


class Registry:
    """Load and validate sibling JSON records and their Python callables.

    A custom root and module_loader make malformed catalogs testable without
    changing the installed skill. No existing external catalog is consulted.
    """

    def __init__(self, root=None, module_loader=None):
        self.root = Path(root) if root is not None else Path(__file__).resolve().parent
        self._load = module_loader or self._import_sibling
        self._records = {}
        self._operations = {}
        catalog = self.root / 'catalog'
        if not catalog.is_dir():
            raise ValueError('flagship catalog directory is missing')
        for path in sorted(catalog.glob('*.json')):
            self._read_records(path)
        if not self._records:
            raise ValueError('no flagship operation records found')
        self._validate_dependencies()
        self._load_modules()

    @staticmethod
    def _import_sibling(module):
        return importlib.import_module(f'.{module[:-3]}', package=__package__)

    def _read_records(self, path):
        try:
            payload = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f'invalid flagship catalog: {path.name}') from exc
        entries = payload if isinstance(payload, list) else [payload]
        if not entries or any(not isinstance(record, dict) for record in entries):
            raise ValueError(f'invalid flagship catalog records: {path.name}')
        for record in entries:
            name = record.get('id')
            if not isinstance(name, str) or name not in OPERATION_MODULES:
                raise ValueError(f'unknown or missing flagship operation ID: {name}')
            if name in self._records:
                raise ValueError(f'duplicate flagship operation ID: {name}')
            match = _ID.fullmatch(name)
            family = match.group(1)
            if (record.get('schema_version') != 1 or
                    isinstance(record.get('schema_version'), bool) or
                    record.get('algorithm_version') != 1 or
                    isinstance(record.get('algorithm_version'), bool) or
                    record.get('family') != family or
                    record.get('module') != OPERATION_MODULES[name] or
                    record.get('module') != f'{path.stem}.py'):
                raise ValueError(f'inconsistent flagship record: {name}')
            if (record.get('alpha_behavior') not in ('preserve', 'filter', 'synthesize') or
                    record.get('determinism') not in ('none', 'PCG64', 'hash2') or
                    record.get('visual_review_required') is not True):
                raise ValueError(f'incomplete flagship record: {name}')
            self._records[name] = copy.deepcopy(record)

    def _validate_dependencies(self):
        for record in self._records.values():
            dependencies = record.get('dependencies')
            if not isinstance(dependencies, list) or tuple(dependencies) != DEPENDENCIES:
                raise ValueError(f'inconsistent flagship dependencies: {record["id"]}')

    def _load_modules(self):
        modules = {}
        for name, record in self._records.items():
            module_name = record['module']
            if not (self.root / module_name).is_file():
                raise ValueError(f'missing flagship sibling module: {module_name}')
            if module_name not in modules:
                try:
                    module = self._load(module_name)
                except (ImportError, AttributeError) as exc:
                    raise ValueError(f'cannot import flagship module: {module_name}') from exc
                operations = getattr(module, 'OPERATIONS', None)
                if not isinstance(operations, dict):
                    raise ValueError(f'flagship module has no OPERATIONS mapping: {module_name}')
                modules[module_name] = operations
            expected = {key for key, value in self._records.items() if value['module'] == module_name}
            if set(modules[module_name]) != expected:
                raise ValueError(f'flagship module/record mismatch: {module_name}')
            function = modules[module_name][name]
            if not callable(function):
                raise ValueError(f'flagship operation is not callable: {name}')
            self._operations[name] = function

    def record(self, name):
        """Return a defensive copy of a discovered operation record."""
        try:
            return copy.deepcopy(self._records[name])
        except KeyError as exc:
            raise ValueError(f'unsupported flagship operation: {name}') from exc

    def validate(self, op):
        """Validate an operation object and version, returning its record."""
        if not isinstance(op, dict) or not isinstance(op.get('op'), str):
            raise ValueError('operation must have a name')
        name = op['op']
        if not name.startswith('flagship.'):
            raise ValueError('registry only accepts flagship.* operations')
        record = self.record(name)
        version = op.get('version', 1)
        if isinstance(version, bool) or not isinstance(version, int) or version != record['algorithm_version']:
            raise ValueError(f'unsupported {name} algorithm version: {version}')
        return record

    def apply(self, data, op, root):
        """Validate and execute one discovered operation through its stable ID."""
        self.validate(op)
        return self._operations[op['op']](data, op, root)

    def records(self):
        return copy.deepcopy(self._records)


def records():
    """Discover current sibling records without consulting the legacy catalog."""
    return Registry().records()


def validate(op):
    return Registry().validate(op)


def apply(data, op, root):
    return Registry().apply(data, op, root)
