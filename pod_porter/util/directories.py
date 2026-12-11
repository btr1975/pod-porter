"""
utilities for directories
"""

from pathlib import Path
import tempfile
import shutil
from uuid import uuid4


def create_temp_working_directory() -> str:
    """Create a temporary working directory

    :returns: The path to the temporary working directory

    :raises OSError: If the temporary working directory cannot be created
    """
    working_directory = Path(tempfile.gettempdir()).joinpath(str(uuid4()))
    working_directory.mkdir(exist_ok=True)

    return working_directory.as_posix()


def delete_temp_working_directory(working_directory: str) -> None:
    """Delete the temporary working directory

    :param working_directory: The path to the temporary working

    :returns: Nothing; it deletes the directory

    :raises OSError: If the temporary working directory cannot be deleted
    """
    shutil.rmtree(working_directory)
