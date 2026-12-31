import ipaddress
import json
import pathlib
from typing import Any, Dict, Type

from fastavro.validation import validate

from dataclasses_avroschema import AvroModel, serialization
from dataclasses_avroschema.types import JsonDict
from dataclasses_avroschema.utils import standardize_custom_type

from .parser import PydanticParser

try:
    from pydantic import AnyUrl, BaseModel, ConfigDict, MongoDsn, NameEmail, PostgresDsn  # pragma: no cover
except ImportError as ex:  # pragma: no cover
    raise Exception("pydantic must be installed in order to use AvroBaseModel") from ex  # pragma: no cover


# The pydantic types that the field mapper represents as an avro string, but whose values
# are objects: the url types, the multi host DSNs, NameEmail, paths and the ipaddress types.
# fastavro only accepts str for a string field, so they are converted before serialization.
# SecretStr is not converted on purpose: its string form is the masked value, never the secret.
PYDANTIC_STRING_VALUE_TYPES = (
    AnyUrl,
    PostgresDsn,
    MongoDsn,
    NameEmail,
    pathlib.PurePath,
    ipaddress.IPv4Address,
    ipaddress.IPv6Address,
    ipaddress.IPv4Interface,
    ipaddress.IPv6Interface,
    ipaddress.IPv4Network,
    ipaddress.IPv6Network,
)


class AvroBaseModel(BaseModel, AvroModel):  # type: ignore
    # Deserialized payloads use the python field names, so models that declare a
    # pydantic field alias must also accept those names when validating.
    model_config = ConfigDict(validate_by_name=True, validate_by_alias=True)

    @classmethod
    def json_schema(cls: Type["AvroBaseModel"], *args: Any, **kwargs: Any) -> str:
        return json.dumps(cls.model_json_schema(*args, **kwargs))

    def _convert_pydantic_string_values(self, value: Any, encoders: Dict[Any, Any]) -> Any:
        if isinstance(value, dict):
            return {key: self._convert_pydantic_string_values(item, encoders) for key, item in value.items()}
        if isinstance(value, list):
            return [self._convert_pydantic_string_values(item, encoders) for item in value]
        if isinstance(value, tuple):
            return tuple(self._convert_pydantic_string_values(item, encoders) for item in value)
        if isinstance(value, PYDANTIC_STRING_VALUE_TYPES):
            # pydantic also uses an encoder that is registered for a parent class
            encode_method = next((encoders[cls] for cls in type(value).__mro__ if cls in encoders), str)
            return encode_method(value)
        return value

    def _standardize_type(self) -> Dict[str, Any]:
        """
        Standardization factory that converts data according to the
        user-defined pydantic json_encoders prior to passing values
        to the standard type conversion factory
        """
        encoders = self.model_config.get("json_encoders") or {}
        data = dict(self)

        for k, v in data.items():
            v_type = type(v)
            if v_type in encoders:
                encode_method = encoders[v_type]
                data[k] = encode_method(v)
            else:
                data[k] = self._convert_pydantic_string_values(v, encoders)
        return data

    def asdict(self) -> JsonDict:
        """
        Returns this model in dictionary form. This method differs from
        pydantic's dict by converting all values to their Avro representation.
        It also doesn't provide the exclude, include, by_alias, etc.
        parameters that dict provides.
        """
        return {
            field_name: standardize_custom_type(
                field_name=field_name, value=field_value, model=self, base_class=AvroBaseModel
            )
            for field_name, field_value in self._standardize_type().items()
        }

    @classmethod
    def parse_obj(cls: Type["AvroBaseModel"], data: Dict) -> "AvroBaseModel":
        return cls.model_validate(obj=data)

    def to_dict(self) -> JsonDict:
        return self.model_dump()

    def serialize(self, serialization_type: serialization.SerializationType = "avro") -> bytes:
        """
        Overrides the base AvroModel's serialize method to inject this
        class's standardization factory method
        """
        schema = self.avro_schema_to_python()

        return serialization.serialize(
            self.asdict(),
            schema,
            serialization_type=serialization_type,
        )

    def validate_avro(self) -> bool:
        """
        Validate that instance matches the avro schema
        """
        schema = self.avro_schema_to_python()
        return validate(self.asdict(), schema)

    @classmethod
    def fake(cls: Type["AvroBaseModel"], **data: Any) -> "AvroBaseModel":
        """
        Creates a fake instance of the model.

        Attributes:
            data: Dict[str, Any] represent the user values to use in the instance
        """
        # only generate fakes for fields that were not provided in data
        payload = {field.name: field.fake() for field in cls.get_fields() if field.name not in data.keys()}
        payload.update(data)

        return cls.model_validate(payload)

    @classmethod
    def _generate_parser(cls: Type["AvroBaseModel"]) -> PydanticParser:
        return PydanticParser(type=cls, parent=cls._parent or cls)
