"""Check that built distributions contain all test case files.

Usage: check_dist.py DIST_DIR

Compares the wheels and sdists in DIST_DIR against the files tracked by git
under `petabtests/cases/`.
"""

import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path


def tracked_case_files() -> set[str]:
    """Get the test case files tracked by git."""
    return set(
        subprocess.run(
            ["git", "ls-files", "petabtests/cases"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.splitlines()
    )


def dist_contents(dist_dir: Path) -> dict[str, set[str]]:
    """Get the file lists of all wheels and sdists in `dist_dir`."""
    dists = {}
    for wheel in dist_dir.glob("*.whl"):
        with zipfile.ZipFile(wheel) as zf:
            dists[wheel.name] = set(zf.namelist())
    for sdist in dist_dir.glob("*.tar.gz"):
        with tarfile.open(sdist) as tf:
            # strip the leading `petabtests-<version>/`
            dists[sdist.name] = {
                name.split("/", 1)[-1] for name in tf.getnames()
            }
    return dists


def main() -> int:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    dist_dir = Path(sys.argv[1])

    if not (expected := tracked_case_files()):
        sys.exit("No tracked case files found.")
    if not (dists := dist_contents(dist_dir)):
        sys.exit(f"No wheel or sdist found in {dist_dir}.")

    failed = False
    for name, contents in dists.items():
        if missing := sorted(expected - contents):
            failed = True
            print(f"{len(missing)} case files missing from {name}:")
            print("\n".join(f"  {f}" for f in missing))
        else:
            print(f"{name}: all {len(expected)} case files present")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
