import argparse
import logging
import os
import re
from glob import glob
from pathlib import Path

from git.repo.base import Repo
from semantic_release.cli.commands.version import apply_version_to_source_files
from semantic_release.errors import InvalidConfiguration
from semantic_release.version.declaration import TomlVersionDeclaration
from semantic_release.version.declarations.enum import VersionStampType
from semantic_release.version.version import Version

logging.basicConfig(format="%(message)s", level=logging.INFO)


def main(version: tuple[str, str, str], repo_wd: str = "."):
    """
    Update the version in child projects' pyproject.toml

    Args:
        version (tuple[str, str, str]): version. e.g. (1, 10, 10) means v1.10.10
        repo_wd (str): repository working directory/root directory.
    """
    logger = logging.getLogger(__name__)
    logger.setLevel(logging.INFO)

    repo = Repo(repo_wd, search_parent_directories=True)
    new_version = Version(int(version[0]), int(version[1]), int(version[2]))

    version_declarations = []
    for project_path in glob("projects/*"):
        try:
            pyproject_toml_path = os.path.join(project_path, "pyproject.toml")
            vd = TomlVersionDeclaration(
                path=pyproject_toml_path,
                search_text="project.version",
                stamp_format=VersionStampType.NUMBER_FORMAT,
            )
        except ValueError as exc:
            # log.exception("Invalid TOML declaration %r", decl)
            raise InvalidConfiguration(
                f"Invalid TOML declaration {project_path}"
            ) from exc

        version_declarations.append(vd)

    files_with_new_version_written = apply_version_to_source_files(
        repo_dir=Path(repo.working_dir),
        version_declarations=version_declarations,
        version=new_version,
        noop=False,
    )

    logging.info("Version Updated For %s", ",".join(files_with_new_version_written))

    repo.git.add(files_with_new_version_written)


if __name__ == "__main__":

    def check_version_format(arg_value, pat=re.compile(r"\d+\.\d+\.\d+")):
        if not pat.match(arg_value):
            raise argparse.ArgumentTypeError(
                "invalid version format, must be X.Y.Z where X, Y, Z are numbers (e.g., 1.2.3)"
            )
        return arg_value

    parser = argparse.ArgumentParser(description="Update version for all projects")
    parser.add_argument(
        "--version",
        type=check_version_format,
        help="version to be released, e.g. 1.3.10",
        required=True,
    )

    version = parser.parse_args().version.split(".")
    main(version)
