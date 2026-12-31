"""Dynamic sibling registry for the frozen 17-ID flagship architecture."""
from __future__ import annotations

import copy
import importlib
import json
import math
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
        except (OSError, ValueError, OverflowError) as exc:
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
            self._validate_record_contract(record)
            self._records[name] = copy.deepcopy(record)

    @staticmethod
    def _finite_number(value):
        """Accept only finite int/float metadata representable as float64.

        Booleans and integers outside the float64 range are rejected instead
        of leaking ``OverflowError`` or being rounded to an inaccurate float.
        """
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return False
        try:
            return math.isfinite(float(value))
        except (TypeError, ValueError, OverflowError):
            return False

    def _validate_record_contract(self, record):
        """Reject incomplete v1 records during discovery, before module import."""
        name = record['id']
        for field in ('working_color_space', 'edge_behavior', 'limits'):
            if not isinstance(record.get(field), str) or not record[field].strip():
                raise ValueError(f'invalid or missing {field}: {name}')
        self._validate_parameters(name, record.get('parameters'))
        tolerance = record.get('cpu_tolerance')
        required = {'rtol', 'atol', 'png_code_max'}
        if not isinstance(tolerance, dict) or set(tolerance) != required:
            raise ValueError(f'invalid or missing cpu_tolerance: {name}')
        for key, value in tolerance.items():
            if (not self._finite_number(value) or value < 0 or
                    (key == 'png_code_max' and not isinstance(value, int))):
                raise ValueError(f'invalid cpu_tolerance.{key}: {name}')

    def _validate_parameters(self, name, parameters):
        if not isinstance(parameters, dict) or not parameters:
            raise ValueError(f'invalid or missing parameters: {name}')
        for parameter, schema in parameters.items():
            if (not isinstance(parameter, str) or not parameter.strip() or
                    not isinstance(schema, dict) or not schema or
                    not isinstance(schema.get('type'), str) or not schema['type'].strip()):
                raise ValueError(f'invalid parameter schema: {name}.{parameter}')
            for bound in ('min', 'max', 'min_exclusive', 'max_exclusive'):
                if bound in schema and not self._finite_number(schema[bound]):
                    raise ValueError(f'invalid parameter bound: {name}.{parameter}.{bound}')
            if 'min' in schema and 'max' in schema and schema['min'] > schema['max']:
                raise ValueError(f'inverted parameter bounds: {name}.{parameter}')
            if 'enum' in schema and (not isinstance(schema['enum'], list) or not schema['enum']):
                raise ValueError(f'invalid parameter enum: {name}.{parameter}')
            for flag in ('required', 'nonzero_luminance'):
                if flag in schema and not isinstance(schema[flag], bool):
                    raise ValueError(f'invalid parameter flag: {name}.{parameter}.{flag}')
            if 'default' in schema:
                self._validate_parameter_default(name, parameter, schema)
            try:
                json.dumps(schema, allow_nan=False)
            except (TypeError, ValueError, OverflowError) as exc:
                raise ValueError(f'invalid parameter schema values: {name}.{parameter}') from exc

    def _validate_parameter_default(self, name, parameter, schema):
        default = schema['default']
        kind = schema['type']
        if kind in ('number', 'integer'):
            if (not self._finite_number(default) or
                    (kind == 'integer' and not isinstance(default, int))):
                raise ValueError(f'invalid parameter default: {name}.{parameter}')
            bounds = (('min', lambda value, bound: value >= bound),
                      ('max', lambda value, bound: value <= bound),
                      ('min_exclusive', lambda value, bound: value > bound),
                      ('max_exclusive', lambda value, bound: value < bound))
            for bound, valid in bounds:
                if bound in schema and not valid(default, schema[bound]):
                    raise ValueError(f'parameter default outside bounds: {name}.{parameter}')
        if 'enum' in schema and not any(default == candidate and type(default) is type(candidate)
                                      for candidate in schema['enum']):
            raise ValueError(f'parameter default outside enum: {name}.{parameter}')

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
        except (KeyError, TypeError) as exc:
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
