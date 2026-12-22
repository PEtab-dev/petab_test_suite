"""Creation of the test cases.

Not part of the public API.
Test case definitions (``petabtests/cases/*/*/NNNN/NNNN.py``) import from
here.
"""

from pathlib import Path

from .antimony import AntimonyModel, antimony_to_sbml_str
from .case import PetabV1TestCase, PetabV2TestCase
from .generate import clear, create_all, create_case
from .model import analytical_a, analytical_b

__all__ = [
    "DEFAULT_PYSB_FILE",
    "DEFAULT_SBML_FILE",
    "AntimonyModel",
    "PetabV1TestCase",
    "PetabV2TestCase",
    "analytical_a",
    "analytical_b",
    "antimony_to_sbml_str",
    "clear",
    "create_all",
    "create_case",
]

#: The default SBML model: a conversion reaction `A <=> B`.
DEFAULT_SBML_FILE = Path(__file__).parent / "conversion.xml"
#: The default PySB model: a conversion reaction `A <=> B`.
DEFAULT_PYSB_FILE = Path(__file__).parent / "conversion_pysb.py"
