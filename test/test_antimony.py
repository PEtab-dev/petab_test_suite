import tempfile
from pathlib import Path

import libsbml

from petabtests._create import antimony_to_sbml_str


def test_antimony_file_to_sbml_str():
    ant_model = """
        model test
          S1 -> S2; k1*S1
          k1 = 0.1
          S1 = 10
        end
        """

    with tempfile.TemporaryDirectory() as tmpdirname:
        ant_file = Path(tmpdirname, "test.ant")
        ant_file.write_text(ant_model)
        sbml_str = antimony_to_sbml_str(ant_model)

    assert sbml_str == antimony_to_sbml_str(ant_model)
    assert sbml_str.startswith("<?xml ")

    sbml_doc = libsbml.readSBMLFromString(sbml_str)
    sbml_model = sbml_doc.getModel()
    assert sbml_model.getNumSpecies() == 2
    assert sbml_model.getNumReactions() == 1
    assert sbml_model.getNumParameters() == 1


def test_antimony_model():
    """`AntimonyModel` gives SBML without the libAntimony version comment."""
    from petabtests._create import AntimonyModel

    ant_model = "model test\n  S1 -> S2; k1*S1\n  k1 = 0.1\n  S1 = 10\nend\n"
    sbml_str = AntimonyModel(ant_model).to_sbml_str()
    assert "Created by libAntimony" in antimony_to_sbml_str(ant_model)
    assert "Created by libAntimony" not in sbml_str
    assert libsbml.readSBMLFromString(sbml_str).getModel().getNumSpecies() == 2
