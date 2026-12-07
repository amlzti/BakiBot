import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))  # tests import flow_harness directly


@pytest.fixture(autouse=True)
def bot_buttons_pass_their_own_guard():
    """After every test: each inline button the bot sent must be one its button guard accepts."""
    from flow_harness import FakeTelegram
    FakeTelegram.rejected_buttons.clear()
    yield
    assert FakeTelegram.rejected_buttons == [], f"bot made buttons it then refuses: {FakeTelegram.rejected_buttons}"
