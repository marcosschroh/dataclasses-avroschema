import dataclasses
import math
import typing

import pytest

from dataclasses_avroschema import AvroField, types
from dataclasses_avroschema.fields import field_utils, mapper

from . import consts

PYTHON_IMMUTABLE_TYPES = mapper.IMMUTABLE_FIELDS_CLASSES.keys()


@pytest.mark.parametrize("primitive_type", PYTHON_IMMUTABLE_TYPES)
def test_primitive_types(primitive_type):
    name = "a_field"
    field = AvroField(name, primitive_type, default=dataclasses.MISSING)

    assert {"name": name, "type": field.avro_type} == field.to_dict()


@pytest.mark.parametrize("primitive_type", PYTHON_IMMUTABLE_TYPES)
def test_primitive_types_with_default_value_none(primitive_type):
    name = "a_field"
    field = AvroField(name, primitive_type, default=None)

    if field.avro_type == field_utils.NULL:
        avro_type = field_utils.NULL
    else:
        avro_type = [field_utils.NULL, field.avro_type]

    assert {"name": name, "type": avro_type, "default": None} == field.to_dict()


@pytest.mark.parametrize("primitive_type,default", consts.PRIMITIVE_TYPES_AND_DEFAULTS)
def test_primitive_types_with_default_value(primitive_type, default):
    name = "a_field"
    field = AvroField(name, primitive_type, default=default)

    if field.avro_type == field_utils.BYTES:
        default = default.decode()

    assert {
        "name": name,
        "type": field.avro_type,
        "default": default,
    } == field.to_dict()


@pytest.mark.parametrize("primitive_type", [float, types.Float32])
@pytest.mark.parametrize("default", [float("nan"), float("inf"), float("-inf")])
def test_float_types_with_non_finite_default_value(primitive_type, default):
    name = "a_field"
    field = AvroField(name, primitive_type, default=default)
    field_with_default_factory = AvroField(name, primitive_type, default_factory=lambda: default)

    for result in (field.to_dict(), field_with_default_factory.to_dict()):
        assert result["name"] == name
        assert result["type"] == field.avro_type
        if math.isnan(default):
            assert math.isnan(result["default"])
        else:
            assert result["default"] == default


@pytest.mark.parametrize("primitive_type,default", consts.PRIMITIVE_TYPES_AND_DEFAULTS)
def test_primitive_types_with_default_factory_value(primitive_type, default):
    name = "a_field"
    field = AvroField(name, primitive_type, default_factory=lambda: default)

    result = field.to_dict()
    if field.avro_type == field_utils.BYTES:
        default = default.decode()

    assert {"name": name, "type": field.avro_type, "default": default} == result


def test_bytes_default_with_non_utf8_bytes():
    name = "a_field"
    field = AvroField(name, bytes, default=b"\xff\x00")

    assert {"name": name, "type": field_utils.BYTES, "default": "\xff\x00"} == field.to_dict()


@pytest.mark.parametrize("primitive_type,default", consts.PRIMITIVE_TYPES_AND_DEFAULTS)
def test_primitive_types_with_exclude_default_value(primitive_type, default):
    name = "a_field"

    field = AvroField(name, primitive_type, default=default, metadata={"exclude_default": True})
    field_with_default_factory = AvroField(
        name,
        primitive_type,
        default_factory=lambda: default,
        metadata={"exclude_default": True},
    )

    assert {"name": name, "type": field.avro_type} == field.to_dict() == field_with_default_factory.to_dict()


@pytest.mark.parametrize("primitive_type,invalid_default", consts.PRIMITIVE_TYPES_AND_INVALID_DEFAULTS)
def test_invalid_default_values(primitive_type, invalid_default):
    name = "a_field"
    field = AvroField(name, primitive_type, default=invalid_default)

    if primitive_type is None:
        primitive_type = type(None)

    msg = f'Invalid default type {type(invalid_default)} for field "{name}". Default should be {primitive_type}'
    with pytest.raises(AssertionError, match=msg):
        field.to_dict()


def test_invalid_type():
    name = "a_field"
    msg = f"Type {typing.Any} for field {name} is unknown. Please check the valid types at https://marcosschroh.github.io/dataclasses-avroschema/fields_specification/#avro-field-and-python-types-summary"  # noqa
    with pytest.raises(ValueError, match=msg):
        AvroField(name, typing.Any)
