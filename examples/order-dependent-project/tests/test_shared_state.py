"""Deliberately order-dependent tests used to demonstrate randomized detection."""

_SHARED_STATE_READY = False


def test_01_prepare_shared_state() -> None:
    global _SHARED_STATE_READY
    _SHARED_STATE_READY = True


def test_02_consume_shared_state() -> None:
    assert _SHARED_STATE_READY, "shared state was not initialized by the earlier test"
