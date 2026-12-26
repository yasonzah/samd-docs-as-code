"""The demonstration and openapi/openapi.yaml describe the same operations."""
import samd
from cuffnote.api import create_app


def test_code_and_description_have_the_same_operations():
    described = {name for name, _ in samd.operations(samd.load()["openapi"])}
    implemented = {name for name, _ in samd.operations(create_app().openapi())}
    assert implemented == described
