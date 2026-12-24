import datetime
import decimal
import enum
import io
import math
import typing
import uuid

import fastavro

from .protocol import ModelProtocol
from .types import JsonDict, SerializationType

DATETIME_STR_FORMAT = "%Y-%m-%dT%H:%M:%S%z"
DATETIME_MICRO_STR_FORMAT = "%Y-%m-%dT%H:%M:%S.%f%z"
DATE_STR_FORMAT = "%Y-%m-%d"
TIME_STR_FORMAT = "%H:%M:%S"
TIME_MICRO_STR_FORMAT = "%H:%M:%S.%f"

AVRO = "avro"
AVRO_JSON = "avro-json"

decimal_context = decimal.Context()

# The avro spec bounds a decimal's `precision` by the size of its payload rather than by
# an absolute value, so a schema can ask for any number of digits. `create_decimal` and
# `scaleb` both cost more as that number grows. This is the largest value accepted from a
# schema; raise it if a use case genuinely needs more digits than this.
MAX_DECIMAL_PRECISION = 1000


def serialize(payload: JsonDict, schema: typing.Dict, serialization_type: SerializationType = "avro") -> bytes:
    """
    Serialize a payload into avro using `fastavro` as backend

    Attributes:
        payload typing.Dict[str, Any]: The payload to serialize
        serialization_type SerializationType: `avro` or `avro-json`

    Returns:
        bytes encoded in avro format

    !!! Example
        ```python
        from dataclasses_avroschema import serialize


        payload = {'event': 'Hello world'}
        schema = {
            'type': 'record',
            'name': 'MyRecord',
            'fields': [
                {'name': 'event', 'type': 'string', 'default': 'Hello World'}
            ]
        }

        event = serialize(payload=payload, schema=schema)
        assert event == b'\x16Hello world'
        ```
    """
    if serialization_type == AVRO:
        file_like_output: typing.Union[io.BytesIO, io.StringIO] = io.BytesIO()

        fastavro.schemaless_writer(file_like_output, schema, payload)

        value = file_like_output.getvalue()
    elif serialization_type == AVRO_JSON:
        file_like_output = io.StringIO()
        if schema.get("type") == "record" and not schema.get("fields"):
            # `fastavro.json_writer` raises an `Internal Parser Exception` when
            # flushing a record without fields, so encode the empty record directly.
            value = b"{}"
        else:
            fastavro.json_writer(file_like_output, schema, [payload])
            value = file_like_output.getvalue().encode("utf-8")
    else:
        raise ValueError(f"Serialization type should be `avro` or `avro-json`, not {serialization_type}")

    file_like_output.flush()

    return value  # type: ignore


def deserialize(
    *,
    data: bytes,
    schema: JsonDict,
    serialization_type: SerializationType = "avro",  # ADd enum
    context: typing.Optional[JsonDict] = None,
    writer_schema: typing.Optional[JsonDict] = None,
) -> JsonDict:
    """
    Deserialize an binary `event` into a python Dict using `fastavro` as backend

    Attributes:
        data bytes: The event to deserialize
        schema: Dict[str, Any]: The schema to use for the deserialization
        serialization_type SerializationType: `avro` or `avro-json`
        context Dict[str, Any] | None: Optional extra context to use.
            Usually in includes an entry with all the extra models defined
            by the end user by name. Example AvroModel.__name__: AvroModel
        writer_schema Dict[str, Any] | None: The schema that was used to write
            the event. If it is not provided it is assumed that the event was
            written with the `schema` provided

    Returns:
        The object dezerialized python Dict

    !!! Example
        ```python
        from dataclasses_avroschema import deserialize


        event = b'\x16Hello world'
        schema = {
            'type': 'record',
            'name': 'MyRecord',
            'fields': [
                {'name': 'event', 'type': 'string', 'default': 'Hello World'}
            ]
        }

        payload = deserialize(data=event, schema=schema)
        assert payload == {'event': 'Hello world'}
        ```
    """

    if serialization_type == AVRO:
        input_stream: typing.Union[io.BytesIO, io.StringIO] = io.BytesIO(data)

        payload = fastavro.schemaless_reader(
            input_stream,
            writer_schema=writer_schema or schema,
            reader_schema=schema,
            return_record_name=True,
            return_record_name_override=True,
        )

    elif serialization_type == AVRO_JSON:
        input_stream = io.StringIO(data.decode())
        # This is an iterator, but not a container
        records = fastavro.json_reader(input_stream, schema)
        # records can have multiple payloads, but in this case we return the first one.
        # Taking it from the iterator rather than building a list first means the rest of
        # the payload is never decoded, so its size does not decide how much memory the
        # call takes.
        payload = next(iter(records))
    else:
        raise ValueError(f"Serialization type should be `avro` or `avro-json`, not {serialization_type}")

    input_stream.flush()

    if context is not None:
        return deserialize_from_context(data=payload, context=context)  # type: ignore
    return payload  # type: ignore


def deserialize_from_context(*, data: typing.Any, context: JsonDict) -> typing.Any:
    """
    Recursively normalize deserialized data: unwrap union tuples
    produced by fastavro's return_record_name=True, and recurse into
    dicts and lists so that all nesting shapes are handled consistently.
    """
    if isinstance(data, dict):
        return {k: deserialize_from_context(data=v, context=context) for k, v in data.items()}
    elif isinstance(data, tuple) and len(data) == 2:
        return sanitize_union(union=data, context=context)
    elif isinstance(data, list):
        return [deserialize_from_context(data=item, context=context) for item in data]
    return data


def sanitize_union(*, union: typing.Tuple, context: JsonDict) -> typing.Optional[ModelProtocol]:
    # the first value is the model/record name and the second is its payload
    model_name, model_value = union
    if isinstance(model_value, dict):
        # it can be a dict again so we need to sanitize
        model_value = deserialize_from_context(data=model_value, context=context)

    model_name = model_name.split(".")[-1]
    avro_model: typing.Optional[ModelProtocol] = context.get(model_name)

    if avro_model is not None:
        return avro_model.parse_obj(model_value)

    return model_value


def datetime_to_str(value: datetime.datetime) -> str:
    fmt = DATETIME_MICRO_STR_FORMAT if value.microsecond else DATETIME_STR_FORMAT
    return value.strftime(fmt)


def date_to_str(value: datetime.date) -> str:
    return value.strftime(DATE_STR_FORMAT)


def time_to_str(value: datetime.time) -> str:
    fmt = TIME_MICRO_STR_FORMAT if value.microsecond else TIME_STR_FORMAT
    return value.strftime(fmt)


def decimal_to_str(value: decimal.Decimal, precision: int, scale: int = 0) -> str:
    value_bytes = prepare_bytes_decimal(value, precision, scale)
    return r"\u" + value_bytes.hex()


def max_decimal_bytes(*, precision: int, scale: int) -> int:
    """The most bytes the unscaled value of a decimal with this precision can occupy.

    `prepare_bytes_decimal` multiplies the unscaled value by `10 ** (exp + scale)` before
    encoding it, so up to `scale` further digits can legitimately appear on the wire.
    """
    digits = precision + scale
    bits = math.ceil(digits * math.log2(10)) + 1  # + 1 for the sign bit

    return (bits + 7) // 8


def string_to_decimal(*, value: str, schema: JsonDict) -> decimal.Decimal:
    scale = schema.get("scale", 0)
    precision = schema["precision"]

    if not isinstance(precision, int) or isinstance(precision, bool) or precision <= 0:
        raise ValueError(f"`precision` must be a positive integer, not {precision!r}")

    if precision > MAX_DECIMAL_PRECISION:
        raise ValueError(
            f"`precision` is {precision}, above the maximum of {MAX_DECIMAL_PRECISION} "
            "(`serialization.MAX_DECIMAL_PRECISION`)"
        )

    if not isinstance(scale, int) or isinstance(scale, bool) or not 0 <= scale <= precision:
        raise ValueError(f"`scale` must be an integer between zero and the precision, not {scale!r}")

    # first remove the Unicode character
    value = value.replace(r"\u", "")

    # then concert to bytes
    decimal_bytes = bytes.fromhex(value)

    # A payload longer than the precision allows is not a decimal this schema can describe,
    # and the cost of turning it into one grows with its length.
    max_bytes = max_decimal_bytes(precision=precision, scale=scale)
    if len(decimal_bytes) > max_bytes:
        raise ValueError(
            f"The decimal value is {len(decimal_bytes)} bytes, which does not fit in the "
            f"{precision} digits declared by the schema (at most {max_bytes} bytes)"
        )

    # finally get the decimal.Decimal. The context is local because `decimal_context` is
    # module level: assigning to its `prec` also changed the precision of unrelated decimal
    # work elsewhere in the process.
    context = decimal.Context(prec=precision)
    unscaled_datum = int.from_bytes(decimal_bytes, byteorder="big", signed=True)

    return context.create_decimal(unscaled_datum).scaleb(-scale, context)


# This is an almost complete copy of fastavro's _logical_writers_py.prepare_bytes_decimal
# the only tweak is to pass in scale/precision directly instead of a schema
# This is needed to properly serialize a default decimal.Decimal into the avro schema
def prepare_bytes_decimal(data: decimal.Decimal, precision: int, scale: int = 0) -> bytes:
    """Convert decimal.Decimal to bytes"""
    sign, digits, exp = data.as_tuple()

    if len(digits) > precision:
        raise ValueError("The decimal precision is bigger than allowed by schema")

    delta = int(exp) + scale

    if delta < 0:
        raise ValueError("Scale provided in schema does not match the decimal")

    unscaled_datum = 0
    for digit in digits:
        unscaled_datum = (unscaled_datum * 10) + digit

    unscaled_datum = 10**delta * unscaled_datum

    bytes_req = (unscaled_datum.bit_length() + 8) // 8

    if sign:
        unscaled_datum = -unscaled_datum

    return unscaled_datum.to_bytes(bytes_req, byteorder="big", signed=True)


def serialize_value(*, value: typing.Any) -> typing.Any:
    from .main import AvroModel

    if isinstance(value, bytes):
        value = value.decode()
    elif isinstance(value, datetime.datetime):
        value = datetime_to_str(value)
    elif isinstance(value, datetime.date):
        value = date_to_str(value)
    elif isinstance(value, datetime.time):
        value = time_to_str(value)
    elif isinstance(value, datetime.timedelta):
        value = value.total_seconds()
    elif isinstance(value, (uuid.UUID, decimal.Decimal)):
        value = str(value)
    elif isinstance(value, dict):
        value = to_json(value)
    elif isinstance(value, enum.Enum):
        value = value.value
    elif isinstance(value, (list, tuple)):
        value = type(value)(serialize_value(value=item) for item in value)
    elif isinstance(value, AvroModel):
        value = to_json(value.asdict())

    return value


def to_json(data: JsonDict) -> JsonDict:
    json_data = {}

    for field, value in data.items():
        json_data[field] = serialize_value(value=value)

    return json_data
