import enum
import json
import typing
from dataclasses import dataclass

import pytest

from dataclasses_avroschema import AvroModel, main
from dataclasses_avroschema.utils import get_items_type
from tests.serialization.test_serialization import CLASSES_DATA_BINARY


@pytest.mark.parametrize(
    "klass, data, avro_binary, avro_json, instance_json, python_dict",
    CLASSES_DATA_BINARY,
)
def test_to_dict_to_json(klass, data, avro_binary, avro_json, instance_json, python_dict):
    instance = klass(**data)

    assert instance.to_dict() == instance.asdict() == python_dict
    assert instance.to_json() == json.dumps(instance_json)
    assert instance == klass.parse_obj(data)
    assert instance == klass.parse_obj(json.loads(json.dumps(instance_json)))


def test_get_items_type_for_annotated_optional_array():
    item_type = typing.Union[int, str]
    annotation = typing.Annotated[typing.Optional[typing.List[item_type]], "items"]

    assert get_items_type(annotation, (list,)) == item_type
    assert get_items_type(annotation, (dict,)) is None


def test_dacite_config():
    @dataclass
    class Car(AvroModel):
        total: int

    @dataclass
    class Bus(AvroModel):
        driver: str
        total: int

    @dataclass
    class Trip(AvroModel):
        transport: typing.Union[Car, Bus]

    data = {"driver": "Marcos", "total": 10}
    bus = Bus.parse_obj(data=data)

    serialized_val = Trip(transport=bus).serialize()

    # It matches a Car object because it is the first element in the `Union`
    # In order to match the proper element use `strict_unions_match` (check next test)
    assert Trip.deserialize(serialized_val, create_instance=False) == {"transport": {"driver": "Marcos", "total": 10}}
    instance = Trip.deserialize(serialized_val)
    assert instance.transport == bus


def test_custom_dacite_config():
    class Color(str, enum.Enum):
        BLUE = "BLUE"
        RED = "RED"

    @dataclass
    class Car(AvroModel):
        total: int

    @dataclass
    class Bus(AvroModel):
        driver: str
        total: int
        color: Color
        routes: typing.Tuple[str]

    @dataclass
    class Trip(AvroModel):
        transport: typing.Union[Car, Bus]

        class Meta:
            dacite_config = {
                "strict_unions_match": True,
                "strict": True,
                "cast": [],  # this should not override the default cast behavior
            }

    data = {
        "driver": "Marcos",
        "total": 10,
        "color": Color.RED,
        "routes": ["route 53", "routes 51"],
    }
    bus = Bus.parse_obj(data=data)

    serialized_val = Trip(transport=bus).serialize()
    assert Trip.deserialize(serialized_val, create_instance=False) == {
        "transport": {
            "color": Color.RED,
            "driver": "Marcos",
            "routes": ("route 53", "routes 51"),
            "total": 10,
        }
    }
    instance = Trip.deserialize(serialized_val)
    assert instance.transport == bus

    dacite_config = main._dacite_config_cache[Trip]
    assert dacite_config.strict_unions_match
    assert dacite_config.strict
    assert dacite_config.cast != []
