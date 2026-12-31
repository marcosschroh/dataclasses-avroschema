import dataclasses
import json

import pytest

from dataclasses_avroschema import ModelGenerator, ModelType

first = {"type": "record", "name": "First", "namespace": "com.example", "fields": [{"name": "a", "type": "string"}]}
second = {"type": "record", "name": "Second", "namespace": "com.example", "fields": [{"name": "b", "type": "long"}]}


@pytest.mark.parametrize("model_type", [item.value for item in ModelType])
def test_reused_generator_does_not_keep_earlier_classes(model_type: str) -> None:
    model_generator = ModelGenerator()

    model_generator.render(schema=first, model_type=model_type)
    result = model_generator.render(schema=second, model_type=model_type)

    assert result == ModelGenerator().render(schema=second, model_type=model_type)


def test_shared_named_schemas_keep_referenced_classes() -> None:
    model_generator = ModelGenerator()
    named_schemas: dict = {}
    third = {"type": "record", "name": "Third", "namespace": "com.example", "fields": [{"name": "c", "type": "First"}]}

    model_generator.render_module(schemas=[first], named_schemas=named_schemas, model_type=ModelType.DATACLASS.value)
    result = model_generator.render_module(
        schemas=[third], named_schemas=named_schemas, model_type=ModelType.DATACLASS.value
    )

    assert "class First" in result
    assert "class Third" in result


def test_render_dataclass_decorator_options() -> None:
    generator = ModelGenerator()
    code = generator.render(
        schema=first,
        model_type=ModelType.DATACLASS.value,
        decorator_params={"frozen": True, "kw_only": True},
    )
    namespace: dict = {}
    exec(code, namespace)
    cls = namespace["First"]
    instance = cls(a="example")
    with pytest.raises(dataclasses.FrozenInstanceError):
        instance.a = "changed"
    with pytest.raises(TypeError):
        cls("example")
    assert cls.deserialize(instance.serialize()) == instance
    default_code = generator.render(schema=first, model_type=ModelType.DATACLASS.value)
    assert default_code == ModelGenerator().render(schema=first, model_type=ModelType.DATACLASS.value)


def test_render_module_decorator_options_apply_to_all_records() -> None:
    schema = {
        "type": "record",
        "name": "Parent",
        "fields": [{"name": "child", "type": {"type": "record", "name": "Child", "fields": []}}],
    }
    result = ModelGenerator().render_module(
        schemas=[schema], model_type=ModelType.DATACLASS.value, decorator_params={"frozen": True, "repr": False}
    )
    namespace: dict = {}
    exec(result, namespace)
    for name in ("Child", "Parent"):
        assert namespace[name].__dataclass_params__.frozen is True
        assert namespace[name].__dataclass_params__.repr is False


def test_render_files_dataclass_decorator_options(tmp_path) -> None:
    path = tmp_path / "first.avsc"
    path.write_text(json.dumps(first))
    code = ModelGenerator.render_files([path], model_type=ModelType.DATACLASS.value, decorator_params={"frozen": True})
    assert "@dataclasses.dataclass(frozen=True)" in code


@pytest.mark.parametrize("options", [{"missing": True}, {"frozen": 1}, {"cls": True}])
def test_invalid_decorator_options_are_rejected(options) -> None:
    with pytest.raises(ValueError, match="dataclass decorator option"):
        ModelGenerator().render(schema=first, model_type=ModelType.DATACLASS.value, decorator_params=options)


@pytest.mark.parametrize("model_type", [ModelType.PYDANTIC.value, ModelType.AVRODANTIC.value])
def test_dataclass_decorator_options_rejected_for_other_model_types(model_type: str) -> None:
    with pytest.raises(ValueError, match="dataclass model type"):
        ModelGenerator().render(schema=first, model_type=model_type, decorator_params={"frozen": True})
