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
