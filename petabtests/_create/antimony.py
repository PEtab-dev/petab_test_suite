"""Antimony -> SBML"""

import re
from dataclasses import dataclass
from pathlib import Path

__all__ = ["AntimonyModel", "antimony_to_sbml_str"]


def antimony_to_sbml_str(ant_model: str | Path) -> str:
    """Convert Antimony string to SBML model.

    Arguments:
        ant_str:
            Antimony model as string (model, not filename), or Path to file.

    Returns:
        SBML model as string.
    """
    import antimony as ant

    # Unload everything / free memory
    ant.clearPreviousLoads()
    ant.freeAll()

    if isinstance(ant_model, Path):
        status = ant.loadAntimonyFile(str(ant_model))
    else:
        status = ant.loadAntimonyString(ant_model)
    if status < 0:
        raise RuntimeError(
            f"Antimony model could not be loaded: {ant.getLastError()}"
        )

    if (main_module_name := ant.getMainModuleName()) is None:
        raise AssertionError("There is no Antimony module.")

    sbml_str = ant.getSBMLString(main_module_name)
    if not sbml_str:
        raise ValueError("Antimony model could not be converted to SBML.")

    return sbml_str


@dataclass(frozen=True)
class AntimonyModel:
    """An SBML model defined in Antimony, converted when the case is written.

    The libAntimony version comment is removed from the generated SBML, so
    that the generated files don't depend on the local Antimony version.
    """

    #: The Antimony model as string.
    antimony: str

    def to_sbml_str(self) -> str:
        """Convert to an SBML model string."""
        sbml_str, n_subs = re.subn(
            r"^<!-- Created by libAntimony version .* -->\n",
            "",
            antimony_to_sbml_str(self.antimony),
            count=1,
            flags=re.MULTILINE,
        )
        if n_subs != 1:
            raise AssertionError("libAntimony version comment not found.")
        return sbml_str
