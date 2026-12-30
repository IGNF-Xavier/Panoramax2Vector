"""An error raised in a Qt override must fail its test, and say what it is.

PyQt6 (QGIS 4) otherwise ends the whole process on it, without a word.
"""

import sys
import traceback

import pytest


@pytest.fixture(autouse=True)
def qt_errors_fail_the_test():
    errors: list = []

    def keep(kind, value, trace) -> None:
        errors.append("".join(traceback.format_exception(kind, value, trace)))

    previous, sys.excepthook = sys.excepthook, keep
    try:
        yield
    finally:
        sys.excepthook = previous
    if errors:
        pytest.fail("Error in a Qt override:\n" + errors[0], pytrace=False)
