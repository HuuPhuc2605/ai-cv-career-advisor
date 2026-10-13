from unittest.mock import Mock
import pytest
from app.core.worker_health import check_parser_workers


@pytest.mark.parametrize("replies", [{}, {"other": [{"name": "celery"}]}])
def test_other_or_absent_worker_cannot_make_parser_ready(replies):
    app = Mock()
    app.control.inspect.return_value.active_queues.return_value = replies
    with pytest.raises(RuntimeError):
        check_parser_workers(app, "document-parser.jobs", 5)


def test_worker_consuming_parser_queue_is_ready():
    app = Mock()
    app.control.inspect.return_value.active_queues.return_value = {
        "parser": [{"name": "document-parser.jobs"}]}
    check_parser_workers(app, "document-parser.jobs", 5)
