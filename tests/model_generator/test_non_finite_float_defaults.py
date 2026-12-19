import dataclasses
import json
import math
import typing

import pytest

from dataclasses_avroschema import AvroModel, ModelGenerator, ModelType


def schema_with_default(avro_type: str, default: typing.Any) -> typing.Dict[str, typing.Any]:
    return {"type": "record", "name": "Floats", "fields": [{"name": "x", "type": avro_type, "default": default}]}


def generate(schema: typing.Dict[str, typing.Any], model_type: str) -> typing.Any:
    result = ModelGenerator().render(schema=schema, model_type=model_type)
    namespace: typing.Dict[str, typing.Any] = {}
    exec(result, namespace)
    return namespace["Floats"]


@pytest.mark.parametrize(
    "model_type", [ModelType.DATACLASS.value, ModelType.PYDANTIC.value, ModelType.AVRODANTIC.value]
)
@pytest.mark.parametrize("avro_type", ["double", "float"])
@pytest.mark.parametrize(
    "default, expected",
    [
        ("NaN", "nan"),
        ("Infinity", "inf"),
        ("-Infinity", "-inf"),
        (float("nan"), "nan"),
        (float("inf"), "inf"),
        (float("-inf"), "-inf"),
    ],
)
def test_non_finite_float_defaults_are_importable(
    model_type: str, avro_type: str, default: typing.Any, expected: str
) -> None:
    schema = schema_with_default(avro_type, default)
    result = ModelGenerator().render(schema=schema, model_type=model_type)

    assert f'float("{expected}")' in result

    instance = generate(schema, model_type)()
    assert instance.x == float(expected) or (expected == "nan" and math.isnan(instance.x))


def test_non_finite_float_round_trip() -> None:
    @dataclasses.dataclass
    class Floats(AvroModel):
        x: float = float("nan")
        y: float = float("inf")
        z: float = float("-inf")

    schema = json.loads(Floats.avro_schema())
    result = ModelGenerator().render(schema=schema)
    namespace: typing.Dict[str, typing.Any] = {}
    exec(result, namespace)
    instance = namespace["Floats"]()

    assert math.isnan(instance.x)
    assert instance.y == float("inf")
    assert instance.z == float("-inf")


def test_finite_float_and_string_defaults_are_unchanged() -> None:
    result = ModelGenerator().render(schema=schema_with_default("double", 1.5))
    assert "x: float = 1.5" in result

    string_schema = schema_with_default("string", "NaN")
    result = ModelGenerator().render(schema=string_schema)
    assert 'x: str = "NaN"' in result
