import importlib.util
from pathlib import Path

import pytest

pytestmark = [
    pytest.mark.gate_develop_pr,
    pytest.mark.gate_develop_push,
    pytest.mark.gate_develop_nightly,
    pytest.mark.gate_release_pr,
    pytest.mark.gate_release,
]

SCRIPT_FILE = Path(__file__).parents[1] / ".github" / "teamscale" / "testwise.py"


@pytest.fixture(scope="module")
def testwise():
    spec = importlib.util.spec_from_file_location("testwise", SCRIPT_FILE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("ctest_name", "expected"),
    [
        ("auto_off.CountsTimerDown_When_UserIsInactive", "auto_off/CountsTimerDown_When_UserIsInactive"),
        ("PowerButtonTest.InitialStateIsReleased", "PowerButtonTest/InitialStateIsReleased"),
        (
            "KeyCombinations/AutoOffActivityTest.DetectsUserActivity/Up key alone is activity",
            "KeyCombinations/AutoOffActivityTest/DetectsUserActivity[Up key alone is activity]",
        ),
        (
            "MainControlKnobTests/MainControlKnobTest.HandleKnobInput/No key pressed, value remains the same",
            "MainControlKnobTests/MainControlKnobTest/HandleKnobInput[No key pressed, value remains the same]",
        ),
        ("plain_ctest_name", "plain_ctest_name"),
    ],
)
def test_teamscale_test_name_uses_suite_and_test_as_path(testwise, ctest_name, expected):
    assert testwise.teamscale_test_name(ctest_name) == expected
