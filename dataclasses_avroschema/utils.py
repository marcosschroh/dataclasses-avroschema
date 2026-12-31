import dataclasses
import enum
import typing
from collections import abc
from datetime import datetime, timezone
from functools import lru_cache
from types import UnionType

import typing_extensions
from typing_extensions import Annotated, get_args, get_origin

from .types import FieldInfo, JsonDict
from .version import is_python_314_or_newer

if typing.TYPE_CHECKING:
    from .protocol import ModelProtocol  # pragma: no cover

try:
    # only in python 3.14+
    import annotationlib  # type: ignore # pragma: no cover
except ImportError:
    ...  # pragma: no cover

if typing.TYPE_CHECKING:
    from dataclasses_avroschema import AvroModel  # pragma: no cover


try:
    import pydantic  # pragma: no cover
except ImportError:  # type: ignore # pragma: no cover
    pydantic = None  # type: ignore # pragma: no cover


try:
    import faust  # pragma: no cover
except ImportError:  # type: ignore # pragma: no cover
    faust = None  # type: ignore # pragma: no cover


@lru_cache(maxsize=None)
def _get_typing_objects_by_name_of(name: str) -> tuple[typing.Any, ...]:
    """Get the member named `name` from both `typing` and `typing-extensions` (if it exists)."""
    result = tuple(getattr(module, name) for module in (typing, typing_extensions) if hasattr(module, name))
    if not result:
        raise ValueError(f"Neither `typing` nor `typing_extensions` has an object called {name!r}")
    return result


def _is_typing_name(obj: object, name: str) -> bool:
    """Return whether `obj` is the member of the typing modules (includes the `typing-extensions` one) named `name`."""
    # Using `any()` is slower:
    for thing in _get_typing_objects_by_name_of(name):
        if obj is thing:
            return True
    return False


def get_klass_annotations(klass: typing.Type["ModelProtocol"]) -> typing.Dict[str, typing.Type]:
    if is_python_314_or_newer():
        return annotationlib.get_annotations(klass)
    return klass.__annotations__


@lru_cache(maxsize=None)
def is_pydantic_model(klass: typing.Type["ModelProtocol"]) -> bool:
    if pydantic is not None:
        return issubclass(klass, pydantic.BaseModel)
    return False


@lru_cache(maxsize=None)
def is_faust_record(klass: typing.Type["ModelProtocol"]) -> bool:
    if faust is not None:
        return issubclass(klass, faust.Record)
    return False


def is_union(a_type: typing.Type) -> bool:
    """
    Given a python type, return True if is typing.Union, otherwise False

    Arguments:
        a_type (typing.Any): python type

    Returns:
        bool
    """
    if UnionType is None:
        return (
            isinstance(a_type, typing._GenericAlias) and a_type.__origin__ is typing.Union  # type: ignore
        )
    return (
        isinstance(a_type, typing._GenericAlias) and a_type.__origin__ is typing.Union or isinstance(a_type, UnionType)  # type: ignore
    )


def is_self_referenced(a_type: typing.Type, parent: typing.Type["ModelProtocol"]) -> bool:
    """
    Given a python type, return True if is self referenced, meaning
    that is instance of typing.ForwardRef, otherwise False.

    Containers and unions of a self reference, for example typing.List["User"],
    are not a self reference: their items are.

    Arguments:
        a_type (typing.Any): python type
        parent (typing.Any) python type

    Returns:
        bool

    Example:
        class User(...)
            a_type_with_type: typing.Type["User"]] = None
            a_type: "User" = None

        is_self_referenced(a_type) # True
    """
    return (
        (
            get_origin(a_type) is type
            and a_type.__args__
            and isinstance(a_type.__args__[0], typing.ForwardRef)
            and a_type.__args__[0].__forward_arg__ == parent.__name__
        )
        or a_type == parent
        or (isinstance(a_type, typing.ForwardRef) and a_type.__forward_arg__ == parent.__name__)
    )


def is_annotated(a_type: typing.Type) -> bool:
    """
    Given a python type, return True if is typing.Annotated, otherwise False

    Arguments:
        a_type (typing.Any): python type

    Returns:
        bool
    """
    return _is_typing_name(get_origin(a_type), name="Annotated")


def rebuild_annotation(a_type: typing.Type, field_info: FieldInfo) -> typing.Type:
    return Annotated[a_type, field_info]  # type: ignore[return-value]


def get_items_type(a_type: typing.Any, collections: typing.Tuple[type, ...]) -> typing.Any:
    """
    Follow the collections that contain a value and return the annotated type of that value

    Arguments:
        a_type (typing.Any): annotation of the field
        collections (typing.Tuple[type, ...]): `dict`, `list` or `tuple`, the outermost first

    Returns:
        typing.Any: `None` if the annotation does not describe the collections

    Example:
        get_items_type(typing.Optional[typing.List[int]], (list,)) # int
    """
    if is_annotated(a_type):
        a_type = get_args(a_type)[0]

    if not collections:
        return a_type

    if is_union(a_type):
        # an avro union can have only one array and one map
        for union_type in get_args(a_type):
            items_type = get_items_type(union_type, collections)
            if items_type is not None:
                return items_type
        return None

    origin, args = get_origin(a_type), get_args(a_type)
    is_map = collections[0] is dict
    if not isinstance(origin, type) or not args or issubclass(origin, abc.Mapping) is not is_map:
        return None
    return get_items_type(args[1 if is_map else 0], collections[1:])


def standardize_custom_type(
    *,
    field_name: str,
    value: typing.Any,
    model: "ModelProtocol",
    base_class: typing.Type["ModelProtocol"],
    include_type: bool = True,
    collections: typing.Tuple[type, ...] = (),
) -> typing.Any:
    if isinstance(value, dict):
        return {
            k: standardize_custom_type(
                field_name=field_name,
                value=v,
                model=model,
                base_class=base_class,
                include_type=include_type,
                collections=(*collections, dict),
            )
            for k, v in value.items()
        }
    elif isinstance(value, list):
        return [
            standardize_custom_type(
                field_name=field_name,
                value=v,
                model=model,
                base_class=base_class,
                include_type=include_type,
                collections=(*collections, list),
            )
            for v in value
        ]
    elif isinstance(value, tuple):
        items = tuple(
            standardize_custom_type(
                field_name=field_name,
                value=v,
                model=model,
                base_class=base_class,
                include_type=include_type,
                collections=(*collections, tuple),
            )
            for v in value
        )
        # `fastavro` takes a tuple inside an union as `(type name, value)`, then use a list to serialize
        return list(items) if include_type else items
    elif isinstance(value, enum.Enum):
        return value.value
    elif isinstance(value, base_class):
        if is_faust_record(type(value)):  # type: ignore[arg-type]
            # we need to do a trick because we can not overrride asdict from faust..
            # once the function interface is introduced we can remove this check
            asdict = value.standardize_type(include_type=include_type)  # type: ignore
        else:
            asdict = value.asdict()

        # A copy, because `get_klass_annotations` hands back the class's own
        # `__annotations__` and the updates below would otherwise be written into it.
        annotations = dict(get_klass_annotations(model.__class__))
        # This is a hack to get the annotations from the parent class
        # https://github.com/marcosschroh/dataclasses-avroschema/issues/800
        #
        # The field can also be inherited from a plain mixin, which the check above misses
        # when the model subclasses the base class directly, so the hints are resolved on
        # a miss as well rather than letting the lookup raise `KeyError`.
        if model.__class__.mro()[1] != base_class or field_name not in annotations:
            annotations.update(typing.get_type_hints(model.__class__))

        value_type = get_items_type(annotations[field_name], collections)
        if not include_type or not is_union(value_type):
            return asdict

        if collections:
            # `get_fullname` is based on the class name, so inside a collection it is used
            # only if the schema has a record with that name. Otherwise fastavro picks the record.
            model_metadata = SchemaMetadata.create(getattr(model, "Meta", type))
            value_metadata = SchemaMetadata.create(getattr(value, "Meta", type))
            has_other_name = model_metadata.get_alias_nested_items(field_name) or value_metadata.schema_name
            if type(value) not in get_args(value_type) or has_other_name:
                return asdict

        return (value.get_fullname(), asdict)

    return value


@dataclasses.dataclass
class SchemaMetadata:
    schema_name: typing.Optional[str] = None
    schema_doc: typing.Union[bool, str] = True
    namespace: typing.Optional[str] = None
    aliases: typing.Optional[typing.List[str]] = None
    alias_nested_items: typing.Dict[str, str] = dataclasses.field(default_factory=dict)
    dacite_config: typing.Optional[JsonDict] = None
    field_order: typing.Optional[typing.List[str]] = None
    exclude: typing.List[str] = dataclasses.field(default_factory=list)
    convert_literal_to_enum: bool = False

    @classmethod
    def create(cls: typing.Type["SchemaMetadata"], klass: type) -> "SchemaMetadata":
        return cls(
            schema_name=getattr(klass, "schema_name", None),
            schema_doc=getattr(klass, "schema_doc", True),
            namespace=getattr(klass, "namespace", None),
            aliases=getattr(klass, "aliases", None),
            alias_nested_items=getattr(klass, "alias_nested_items", {}),
            dacite_config=getattr(klass, "dacite_config", None),
            field_order=getattr(klass, "field_order", None),
            exclude=getattr(klass, "exclude", []),
            convert_literal_to_enum=getattr(klass, "convert_literal_to_enum", False),
        )

    def get_alias_nested_items(self, name: str) -> typing.Optional[str]:
        return self.alias_nested_items.get(name)


@dataclasses.dataclass
class FieldMetadata:
    default: typing.Any
    aliases: typing.List[str] = dataclasses.field(default_factory=list)
    doc: typing.Optional[str] = None
    namespace: typing.Optional[str] = None
    schema_name: typing.Optional[str] = None

    @classmethod
    def create(cls: typing.Type["FieldMetadata"], klass: typing.Optional[type]) -> "FieldMetadata":
        return cls(
            aliases=getattr(klass, "aliases", []),
            doc=getattr(klass, "doc", None),
            namespace=getattr(klass, "namespace", None),
            default=getattr(klass, "default", dataclasses.MISSING),
            schema_name=getattr(klass, "schema_name", None),
        )

    def to_dict(self) -> typing.Dict[str, typing.Union[typing.List[str], str]]:
        dict_repr = {key: value for key, value in vars(self).items() if value and key != "default"}

        if self.default is not dataclasses.MISSING:
            dict_repr["default"] = self.default

        return dict_repr


class UserDefinedType(typing.NamedTuple):
    name: str
    model: typing.Type["AvroModel"]


epoch: datetime = datetime(1970, 1, 1, tzinfo=timezone.utc)
epoch_naive: datetime = datetime(1970, 1, 1)
