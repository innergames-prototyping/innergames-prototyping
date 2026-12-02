import importlib.util
import subprocess
import sys
from pathlib import Path

from app.extraction.components_file import ComponentsFile
from app.extraction.skill import SKILL

COMPONENTS_FILE = Path(__file__).parents[1] / "app" / "extraction" / "components_file.py"
GENERATE = [
    sys.executable,
    "-m",
    "datamodel_code_generator",
    "--input",
    str(SKILL / "export.schema.json"),
    "--input-file-type",
    "jsonschema",
    "--output-model-type",
    "pydantic_v2.BaseModel",
    "--class-name",
    "ComponentsFile",
    "--extra-fields",
    "forbid",
    "--use-annotated",
    "--collapse-root-models",
    "--enum-field-as-literal",
    "all",
    "--disable-timestamp",
    "--target-python-version",
    "3.13",
    "--use-standard-collections",
    "--use-union-operator",
    "--formatters",
    "builtin",
]
"""Writes `ComponentsFile` from the skill's `export.schema.json`, given `--output <file>`."""


def test_components_file_is_generated_from_the_skills_export_schema(tmp_path):
    generated = tmp_path / "components_file.py"
    subprocess.run([*GENERATE, "--output", str(generated)], check=True, capture_output=True)
    spec = importlib.util.spec_from_file_location("generated_components_file", generated)
    module = importlib.util.module_from_spec(spec)
    # Pydantic resolves the module's annotations through sys.modules.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    # The generator's layout depends on the pyproject.toml it finds, so the models are compared.
    assert module.ComponentsFile.model_json_schema() == ComponentsFile.model_json_schema(), (
        "app/extraction/components_file.py is out of date: run GENERATE in this test with "
        "--output app/extraction/components_file.py"
    )
