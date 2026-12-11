import threading

import pytest

from order_rescue.progress import run_with_progress


def test_progress_is_delivered_on_callers_thread_and_result_returned():
    caller = threading.get_ident()
    seen = []

    def operation(report):
        assert threading.get_ident() != caller
        report("First handoff")
        report("Review complete")
        return 42

    result = run_with_progress(operation, lambda text: seen.append((text, threading.get_ident())))
    assert result == 42
    assert seen == [("First handoff", caller), ("Review complete", caller)]


def test_worker_error_propagates_to_the_ui_error_handler():
    def operation(report):
        raise ValueError("failed")

    with pytest.raises(ValueError, match="failed"):
        run_with_progress(operation, lambda text: None)
