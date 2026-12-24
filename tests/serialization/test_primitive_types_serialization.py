import dataclasses
import json
import math
import typing

from dataclasses_avroschema import AvroModel, types


def test_primitive_types(user_dataclass):
    data = {
        "name": "juan",
        "age": 20,
        "has_pets": True,
        "money": 100.0,
        "encoded": b"hola",
    }

    data_json = {
        "name": "juan",
        "age": 20,
        "has_pets": True,
        "money": 100.0,
        "encoded": "hola",
    }

    user = user_dataclass(**data)

    avro_binary = user.serialize()
    avro_json = user.serialize(serialization_type="avro-json")

    assert user_dataclass.deserialize(avro_binary, create_instance=False) == data
    assert user_dataclass.deserialize(avro_json, serialization_type="avro-json", create_instance=False) == data

    assert user_dataclass.deserialize(avro_binary) == user
    assert user_dataclass.deserialize(avro_json, serialization_type="avro-json") == user

    assert user.to_json() == json.dumps(data_json)


def test_primitive_types_with_defaults():
    @dataclasses.dataclass
    class User(AvroModel):
        name: str = "marcos"
        age: int = 20
        has_pets: bool = False
        money: float = 100.0
        encoded: bytes = b"hola"
        height: types.Int32 = 184

    data = {
        "name": "marcos",
        "age": 20,
        "has_pets": False,
        "money": 100.0,
        "encoded": b"hola",
        "height": 184,
    }
    data_json = {
        "name": "marcos",
        "age": 20,
        "has_pets": False,
        "money": 100.0,
        "encoded": "hola",
        "height": 184,
    }

    user = User()
    avro_binary = user.serialize()
    avro_json = user.serialize(serialization_type="avro-json")

    assert user.deserialize(avro_binary, create_instance=False) == data
    assert user.deserialize(avro_json, serialization_type="avro-json", create_instance=False) == data
    assert user.deserialize(avro_binary) == user
    assert user.deserialize(avro_json, serialization_type="avro-json") == user

    assert user.to_dict() == data
    assert user.to_json() == json.dumps(data_json)

    # check that works with schema evolution
    user = User(name="Juan", age=30)
    avro_json = user.serialize(serialization_type="avro-json")

    data = {
        "name": "Juan",
        "age": 30,
        "has_pets": False,
        "money": 100.0,
        "encoded": b"hola",
        "height": 184,
    }
    data_json = {
        "name": "Juan",
        "age": 30,
        "has_pets": False,
        "money": 100.0,
        "encoded": "hola",
        "height": 184,
    }

    # assert user.deserialize(avro_binary, create_instance=False) == data
    assert user.deserialize(avro_json, serialization_type="avro-json", create_instance=False) == data

    # assert user.deserialize(avro_binary) == user
    assert user.deserialize(avro_json, serialization_type="avro-json") == user
    assert user.to_dict() == data
    assert user.to_json() == json.dumps(data_json)


def test_primitive_types_with_nulls():
    @dataclasses.dataclass
    class User(AvroModel):
        name: typing.Optional[str] = None
        age: int = 20
        has_pets: bool = False
        money: typing.Optional[float] = None
        encoded: typing.Optional[bytes] = None
        height: typing.Optional[types.Int32] = None

    data = {
        "name": None,
        "age": 20,
        "has_pets": False,
        "money": 100.0,
        "encoded": b"hola",
        "height": 184,
    }
    data_json = {
        "name": None,
        "age": 20,
        "has_pets": False,
        "money": 100.0,
        "encoded": "hola",
        "height": 184,
    }

    user = User.parse_obj(data)
    avro_binary = user.serialize()
    avro_json = user.serialize(serialization_type="avro-json")

    assert user.deserialize(avro_binary, create_instance=False) == data
    assert user.deserialize(avro_json, serialization_type="avro-json", create_instance=False) == data

    assert user.deserialize(avro_binary) == user
    assert user.deserialize(avro_json, serialization_type="avro-json") == user

    assert user.to_dict() == data
    assert user.to_json() == json.dumps(data_json)

    data = {
        "name": None,
        "age": 20,
        "has_pets": False,
        "money": None,
        "encoded": None,
        "height": None,
    }

    user = User()
    avro_binary = user.serialize()
    avro_json = user.serialize(serialization_type="avro-json")

    assert user.deserialize(avro_binary, create_instance=False) == data
    assert user.deserialize(avro_json, serialization_type="avro-json", create_instance=False) == data
    assert user.deserialize(avro_binary) == user
    assert user.deserialize(avro_json, serialization_type="avro-json") == user

    assert user.to_dict() == data
    assert user.to_json() == json.dumps(data)


def test_float32_primitive_type():
    @dataclasses.dataclass
    class User(AvroModel):
        height: typing.Optional[types.Float32] = None

    data = {"height": 178.3}

    user = User(**data)
    avro_binary = user.serialize()
    avro_json = user.serialize(serialization_type="avro-json")

    # Floating point error expected
    res = user.deserialize(avro_binary, create_instance=False)
    assert isinstance(res, dict)
    assert res["height"] != data["height"]
    assert math.isclose(res["height"], data["height"], abs_tol=1e-5)

    res = user.deserialize(avro_json, serialization_type="avro-json", create_instance=False)
    assert isinstance(res, dict)
    assert res["height"] == data["height"]

    # Floating point error expected
    res = user.deserialize(avro_binary)

    assert isinstance(res, User)
    assert res.height != user.height
    assert res.height is not None and user.height is not None and math.isclose(res.height, user.height, abs_tol=1e-5)

    res = user.deserialize(avro_json, serialization_type="avro-json")
    assert isinstance(res, User)
    assert res.height == user.height

    res = user.to_dict()
    assert res["height"] == data["height"]

    empty_data = {"height": None}

    user = User()
    avro_binary = user.serialize()
    avro_json = user.serialize(serialization_type="avro-json")

    assert user.deserialize(avro_binary, create_instance=False) == empty_data
    assert user.deserialize(avro_json, serialization_type="avro-json", create_instance=False) == empty_data
    assert user.deserialize(avro_binary) == user
    assert user.deserialize(avro_json, serialization_type="avro-json") == user

    assert user.to_dict() == empty_data


def test_non_finite_float_serialization():
    @dataclasses.dataclass
    class Floats(AvroModel):
        a_nan: float
        an_inf: float
        a_neg_inf: float
        a_float32_nan: types.Float32
        a_float32_inf: types.Float32
        a_float32_neg_inf: types.Float32
        a_finite: float = 1.5

    user = Floats(
        a_nan=float("nan"),
        an_inf=float("inf"),
        a_neg_inf=float("-inf"),
        a_float32_nan=float("nan"),
        a_float32_inf=float("inf"),
        a_float32_neg_inf=float("-inf"),
    )

    avro_binary = user.serialize()
    avro_json = user.serialize(serialization_type="avro-json")

    assert json.loads(avro_json)["a_nan"] == "NaN"
    assert json.loads(avro_json)["an_inf"] == "Infinity"
    assert json.loads(avro_json)["a_neg_inf"] == "-Infinity"

    for result in (
        Floats.deserialize(avro_binary),
        Floats.deserialize(avro_json, serialization_type="avro-json"),
    ):
        assert isinstance(result, Floats)
        assert math.isnan(result.a_nan)
        assert result.an_inf == float("inf")
        assert result.a_neg_inf == float("-inf")
        assert math.isnan(result.a_float32_nan)
        assert result.a_float32_inf == float("inf")
        assert result.a_float32_neg_inf == float("-inf")
        assert result.a_finite == 1.5

    for result_dict in (
        Floats.deserialize(avro_binary, create_instance=False),
        Floats.deserialize(avro_json, serialization_type="avro-json", create_instance=False),
    ):
        assert isinstance(result_dict, dict)
        assert math.isnan(result_dict["a_nan"])
        assert result_dict["an_inf"] == float("inf")
        assert result_dict["a_neg_inf"] == float("-inf")


def test_non_finite_float_defaults_serialization():
    @dataclasses.dataclass
    class Floats(AvroModel):
        a_nan: float = float("nan")
        an_inf: float = float("inf")
        a_neg_inf: float = float("-inf")

    avro_binary = Floats().serialize()
    avro_json = Floats().serialize(serialization_type="avro-json")

    for result in (
        Floats.deserialize(avro_binary),
        Floats.deserialize(avro_json, serialization_type="avro-json"),
    ):
        assert math.isnan(result.a_nan)
        assert result.an_inf == float("inf")
        assert result.a_neg_inf == float("-inf")
