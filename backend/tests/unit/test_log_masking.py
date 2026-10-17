from app.main import _loggable_path


def test_share_link_tokens_are_masked_in_logs():
    assert _loggable_path("/shared/abc123secret") == "/shared/<token>"
    assert _loggable_path("/shared/abc123secret/extra") == "/shared/<token>/extra"


def test_other_paths_are_logged_unchanged():
    assert _loggable_path("/ml/predictions") == "/ml/predictions"
    assert _loggable_path("/study-plans/shared/x") == "/study-plans/shared/x"
