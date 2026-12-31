import typing

import pytest
from pydantic import (
    AmqpDsn,
    AnyHttpUrl,
    AnyUrl,
    CockroachDsn,
    DirectoryPath,
    EmailStr,
    FilePath,
    FileUrl,
    HttpUrl,
    IPvAnyAddress,
    IPvAnyInterface,
    IPvAnyNetwork,
    KafkaDsn,
    MongoDsn,
    NameEmail,
    PostgresDsn,
    RedisDsn,
)

from dataclasses_avroschema import AVRO, AVRO_JSON
from dataclasses_avroschema.pydantic import AvroBaseModel


@pytest.mark.parametrize("serialization_type", [AVRO, AVRO_JSON])
@pytest.mark.parametrize(
    "field_type, raw_value",
    [
        (AnyUrl, "https://example.com/a/b?q=1"),
        (AnyHttpUrl, "https://example.com/a"),
        (HttpUrl, "https://example.com/a"),
        (FileUrl, "file:///etc/hostname"),
        (PostgresDsn, "postgres://user:pw@127.0.0.1:5432/db"),
        (CockroachDsn, "cockroachdb://user@127.0.0.1:26257/db?sslmode=disable"),
        (AmqpDsn, "amqp://user:pw@rabbit:5672/vhost"),
        (RedisDsn, "redis://user:pw@localhost:6379/0"),
        (MongoDsn, "mongodb://user:pw@mongo.example.com:27017"),
        (KafkaDsn, "kafka://9092"),
        (NameEmail, "Fred Blogs <fred.blogs@example.com>"),
        (EmailStr, "fred.blogs@example.com"),
        (IPvAnyAddress, "192.168.0.1"),
        (IPvAnyAddress, "::1"),
        (IPvAnyInterface, "192.168.0.1/24"),
        (IPvAnyNetwork, "192.168.0.0/24"),
        (IPvAnyNetwork, "2001:db8::/32"),
    ],
)
def test_string_type_round_trip(
    serialization_type: typing.Literal["avro", "avro-json"],
    field_type: type,
    raw_value: str,
) -> None:
    class Model(AvroBaseModel):
        value: field_type  # type: ignore[valid-type]

    model = Model(value=raw_value)

    assert isinstance(model.asdict()["value"], str)
    assert model.validate_avro() is True

    serialized = model.serialize(serialization_type=serialization_type)
    assert Model.deserialize(serialized, serialization_type=serialization_type) == model


@pytest.mark.parametrize("serialization_type", [AVRO, AVRO_JSON])
def test_file_path_round_trip(serialization_type: typing.Literal["avro", "avro-json"], tmp_path) -> None:
    sample = tmp_path / "sample.txt"
    sample.write_text("x")

    class Model(AvroBaseModel):
        value: FilePath

    model = Model(value=sample)

    assert isinstance(model.asdict()["value"], str)
    assert model.validate_avro() is True

    serialized = model.serialize(serialization_type=serialization_type)
    assert Model.deserialize(serialized, serialization_type=serialization_type) == model


@pytest.mark.parametrize("serialization_type", [AVRO, AVRO_JSON])
def test_directory_path_round_trip(serialization_type: typing.Literal["avro", "avro-json"], tmp_path) -> None:
    class Model(AvroBaseModel):
        value: DirectoryPath

    model = Model(value=tmp_path)

    assert isinstance(model.asdict()["value"], str)
    assert model.validate_avro() is True

    serialized = model.serialize(serialization_type=serialization_type)
    assert Model.deserialize(serialized, serialization_type=serialization_type) == model


@pytest.mark.parametrize("serialization_type", [AVRO, AVRO_JSON])
@pytest.mark.parametrize(
    "field_type, raw_value",
    [
        (AnyUrl, "https://example.com/a"),
        (IPvAnyAddress, "192.168.0.1"),
        (NameEmail, "Fred Blogs <fred.blogs@example.com>"),
    ],
)
def test_string_types_inside_list(
    serialization_type: typing.Literal["avro", "avro-json"], field_type: type, raw_value: str
) -> None:
    class Model(AvroBaseModel):
        values: typing.List[field_type]  # type: ignore[valid-type]

    model = Model(values=[raw_value, raw_value])

    assert all(isinstance(item, str) for item in model.asdict()["values"])

    serialized = model.serialize(serialization_type=serialization_type)
    assert Model.deserialize(serialized, serialization_type=serialization_type) == model


@pytest.mark.parametrize("serialization_type", [AVRO, AVRO_JSON])
@pytest.mark.parametrize(
    "field_type, raw_value",
    [
        (AnyUrl, "https://example.com/a"),
        (IPvAnyAddress, "192.168.0.1"),
        (NameEmail, "Fred Blogs <fred.blogs@example.com>"),
    ],
)
def test_string_types_inside_dict(
    serialization_type: typing.Literal["avro", "avro-json"], field_type: type, raw_value: str
) -> None:
    class Model(AvroBaseModel):
        values: typing.Dict[str, field_type]  # type: ignore[valid-type]

    model = Model(values={"one": raw_value})

    assert isinstance(model.asdict()["values"]["one"], str)

    serialized = model.serialize(serialization_type=serialization_type)
    assert Model.deserialize(serialized, serialization_type=serialization_type) == model


@pytest.mark.parametrize("serialization_type", [AVRO, AVRO_JSON])
def test_string_types_inside_tuple(serialization_type: typing.Literal["avro", "avro-json"]) -> None:
    class Model(AvroBaseModel):
        values: typing.Tuple[AnyUrl, AnyUrl]

    raw = AnyUrl("https://example.com/a")
    model = Model(values=(raw, raw))

    assert all(isinstance(item, str) for item in model.asdict()["values"])

    serialized = model.serialize(serialization_type=serialization_type)
    assert Model.deserialize(serialized, serialization_type=serialization_type) == model


@pytest.mark.parametrize("serialization_type", [AVRO, AVRO_JSON])
@pytest.mark.parametrize(
    "field_type, raw_value",
    [
        (AnyUrl, "https://example.com/a"),
        (IPvAnyAddress, "192.168.0.1"),
        (NameEmail, "Fred Blogs <fred.blogs@example.com>"),
    ],
)
def test_string_types_optional(
    serialization_type: typing.Literal["avro", "avro-json"], field_type: type, raw_value: str
) -> None:
    class Model(AvroBaseModel):
        value: typing.Optional[field_type] = None  # type: ignore[valid-type]

    model = Model(value=raw_value)

    assert isinstance(model.asdict()["value"], str)

    serialized = model.serialize(serialization_type=serialization_type)
    assert Model.deserialize(serialized, serialization_type=serialization_type) == model

    empty = Model()
    serialized = empty.serialize(serialization_type=serialization_type)
    assert Model.deserialize(serialized, serialization_type=serialization_type) == empty


@pytest.mark.parametrize("serialization_type", [AVRO, AVRO_JSON])
def test_string_type_in_union(serialization_type: typing.Literal["avro", "avro-json"]) -> None:
    class Model(AvroBaseModel):
        value: typing.Union[AnyUrl, int]

    model = Model(value=AnyUrl("https://example.com/a"))

    assert isinstance(model.asdict()["value"], str)

    serialized = model.serialize(serialization_type=serialization_type)
    assert Model.deserialize(serialized, serialization_type=serialization_type) == model

    other = Model(value=3)
    serialized = other.serialize(serialization_type=serialization_type)
    assert Model.deserialize(serialized, serialization_type=serialization_type) == other


@pytest.mark.parametrize("serialization_type", [AVRO, AVRO_JSON])
def test_string_type_inside_nested_model(serialization_type: typing.Literal["avro", "avro-json"]) -> None:
    class Inner(AvroBaseModel):
        url: AnyUrl

    class Outer(AvroBaseModel):
        inner: Inner
        inners: typing.List[Inner]

    model = Outer(inner=Inner(url=AnyUrl("https://example.com/a")), inners=[Inner(url=AnyUrl("https://example.com/b"))])

    assert isinstance(model.asdict()["inner"]["url"], str)
    assert isinstance(model.asdict()["inners"][0]["url"], str)

    serialized = model.serialize(serialization_type=serialization_type)
    assert Outer.deserialize(serialized, serialization_type=serialization_type) == model


@pytest.mark.parametrize("serialization_type", [AVRO, AVRO_JSON])
def test_file_path_inside_list(serialization_type: typing.Literal["avro", "avro-json"], tmp_path) -> None:
    sample = tmp_path / "sample.txt"
    sample.write_text("x")

    class Model(AvroBaseModel):
        values: typing.List[FilePath]

    model = Model(values=[sample])

    assert isinstance(model.asdict()["values"][0], str)

    serialized = model.serialize(serialization_type=serialization_type)
    assert Model.deserialize(serialized, serialization_type=serialization_type) == model


@pytest.mark.parametrize("serialization_type", [AVRO, AVRO_JSON])
def test_json_encoders_win_over_string_conversion(serialization_type: typing.Literal["avro", "avro-json"]) -> None:
    class Model(AvroBaseModel):
        model_config = {"json_encoders": {AnyUrl: lambda url: "custom-encoded"}}
        value: AnyUrl

    model = Model(value=AnyUrl("https://example.com/a"))

    assert model.asdict()["value"] == "custom-encoded"

    serialized = model.serialize(serialization_type=serialization_type)
    assert serialized is not None


@pytest.mark.parametrize("serialization_type", [AVRO, AVRO_JSON])
def test_json_encoders_win_inside_containers(serialization_type: typing.Literal["avro", "avro-json"]) -> None:
    class Model(AvroBaseModel):
        model_config = {"json_encoders": {PostgresDsn: lambda dsn: f"postgres://{dsn.hosts()[0]['host']}"}}
        values: typing.List[PostgresDsn]
        by_name: typing.Dict[str, PostgresDsn]

    dsn = PostgresDsn("postgres://user:hidden@db.example.com:5432/app")
    model = Model(values=[dsn], by_name={"main": dsn})

    assert model.asdict() == {
        "values": ["postgres://db.example.com"],
        "by_name": {"main": "postgres://db.example.com"},
    }

    serialized = model.serialize(serialization_type=serialization_type)
    assert b"hidden" not in serialized


@pytest.mark.parametrize("serialization_type", [AVRO, AVRO_JSON])
def test_json_encoder_of_parent_class(serialization_type: typing.Literal["avro", "avro-json"]) -> None:
    class Model(AvroBaseModel):
        model_config = {"json_encoders": {AnyUrl: lambda url: f"https://{url.host}"}}
        value: HttpUrl
        values: typing.List[HttpUrl]

    url = HttpUrl("https://user:hidden@example.com/a")
    model = Model(value=url, values=[url])

    assert model.asdict() == {"value": "https://example.com", "values": ["https://example.com"]}
    assert b"hidden" not in model.serialize(serialization_type=serialization_type)
