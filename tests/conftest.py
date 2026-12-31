"""An error raised in a Qt override must fail its test, and say what it is.

PyQt6 (QGIS 4) otherwise ends the whole process on it, without a word.
"""

import gc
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


@pytest.fixture(autouse=True)
def widgets_left_by_a_test_go_on_the_main_thread():
    """A test leaves its canvas and panel to the garbage collector.

    Collected while a task runs, they would be destroyed on its thread, which Qt
    does not survive (access violation under QGIS 4.4).
    """
    yield
    gc.collect()
