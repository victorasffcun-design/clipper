from unittest.mock import patch, MagicMock, mock_open, call

import pytest
import requests as req_lib

from publishing import tiktok, instagram


def test_post_video_returns_post_id():
    mock_init = MagicMock()
    mock_init.raise_for_status = MagicMock()
    mock_init.json.return_value = {
        "data": {
            "publish_id": "pub123",
            "upload_url": "https://upload.tiktok.com/xyz",
        }
    }

    mock_status = MagicMock()
    mock_status.raise_for_status = MagicMock()
    mock_status.json.return_value = {"data": {"status": "PUBLISH_COMPLETE"}}

    mock_upload = MagicMock()
    mock_upload.raise_for_status = MagicMock()

    with patch("publishing.tiktok.requests.post", side_effect=[mock_init, mock_status]), \
         patch("publishing.tiktok.requests.put", return_value=mock_upload), \
         patch("publishing.tiktok.time.sleep"), \
         patch("builtins.open", mock_open(read_data=b"video")):
        post_id = tiktok.post_video("tests/fixtures/sample.mp4", "#games #clip", "games")

    assert post_id == "pub123"


def test_post_reel_returns_post_id():
    mock_container = MagicMock()
    mock_container.raise_for_status = MagicMock()
    mock_container.json.return_value = {"id": "container_123"}

    mock_poll = MagicMock()
    mock_poll.raise_for_status = MagicMock()
    mock_poll.json.return_value = {"status_code": "FINISHED"}

    mock_publish = MagicMock()
    mock_publish.raise_for_status = MagicMock()
    mock_publish.json.return_value = {"id": "post_456"}

    with patch("publishing.instagram.requests.post", side_effect=[mock_container, mock_publish]), \
         patch("publishing.instagram.requests.get", return_value=mock_poll), \
         patch("publishing.instagram.time.sleep"):
        post_id = instagram.post_reel("https://cdn.example.com/video.mp4", "#irl #clip", "irl")

    assert post_id == "post_456"


def test_post_video_raises_on_error():
    mock_resp = MagicMock()
    mock_resp.status_code = 400
    http_error = req_lib.exceptions.HTTPError(response=mock_resp)
    mock_resp.raise_for_status.side_effect = http_error

    with patch("publishing.tiktok.requests.post", return_value=mock_resp), \
         patch("builtins.open", mock_open(read_data=b"video")):
        with pytest.raises(req_lib.exceptions.HTTPError):
            tiktok.post_video("tests/fixtures/sample.mp4", "#games", "games")


def test_post_reel_raises_on_error():
    mock_resp = MagicMock()
    mock_resp.status_code = 400
    http_error = req_lib.exceptions.HTTPError(response=mock_resp)
    mock_resp.raise_for_status.side_effect = http_error

    with patch("publishing.instagram.requests.post", return_value=mock_resp):
        with pytest.raises(req_lib.exceptions.HTTPError):
            instagram.post_reel("https://cdn.example.com/video.mp4", "#irl", "irl")


@patch("publishing.tiktok.time.sleep")
def test_tiktok_retries_on_rate_limit(mock_sleep):
    # First POST: 429
    mock_429 = MagicMock()
    mock_429.status_code = 429
    mock_429.raise_for_status.side_effect = req_lib.exceptions.HTTPError(response=mock_429)

    # Second POST (init after retry): success
    mock_init = MagicMock()
    mock_init.raise_for_status = MagicMock()
    mock_init.json.return_value = {
        "data": {"publish_id": "pub456", "upload_url": "https://upload.tiktok.com/abc"}
    }

    # Third POST (status fetch): success
    mock_status = MagicMock()
    mock_status.raise_for_status = MagicMock()
    mock_status.json.return_value = {"data": {"status": "PUBLISH_COMPLETE"}}

    mock_upload = MagicMock()
    mock_upload.raise_for_status = MagicMock()

    with patch("publishing.tiktok.requests.post", side_effect=[mock_429, mock_init, mock_status]), \
         patch("publishing.tiktok.requests.put", return_value=mock_upload), \
         patch("builtins.open", mock_open(read_data=b"video")):
        post_id = tiktok.post_video("tests/fixtures/sample.mp4", "#games", "games")

    mock_sleep.assert_any_call(3600)
    assert post_id == "pub456"


@patch("publishing.instagram.time.sleep")
def test_instagram_retries_on_rate_limit(mock_sleep):
    # First POST: 429
    mock_429 = MagicMock()
    mock_429.status_code = 429
    mock_429.raise_for_status.side_effect = req_lib.exceptions.HTTPError(response=mock_429)

    # Second POST (container after retry): success
    mock_container = MagicMock()
    mock_container.raise_for_status = MagicMock()
    mock_container.json.return_value = {"id": "container_789"}

    # Third POST (publish): success
    mock_publish = MagicMock()
    mock_publish.raise_for_status = MagicMock()
    mock_publish.json.return_value = {"id": "post_000"}

    # GET poll: returns FINISHED immediately
    mock_poll = MagicMock()
    mock_poll.raise_for_status = MagicMock()
    mock_poll.json.return_value = {"status_code": "FINISHED"}

    with patch("publishing.instagram.requests.post", side_effect=[mock_429, mock_container, mock_publish]), \
         patch("publishing.instagram.requests.get", return_value=mock_poll):
        post_id = instagram.post_reel("https://cdn.example.com/video.mp4", "#irl", "irl")

    mock_sleep.assert_called()
    assert post_id == "post_000"


@patch("publishing.instagram.time.sleep")
def test_instagram_retries_on_rate_limit_400(mock_sleep):
    """Graph API 400 com error code 17 deve ser tratado como rate limit."""
    mock_400 = MagicMock()
    mock_400.status_code = 400
    mock_400.json.return_value = {"error": {"code": 17, "message": "User request limit reached"}}
    mock_400.raise_for_status.side_effect = req_lib.exceptions.HTTPError(response=mock_400)

    # Second POST (container after retry): success
    mock_container = MagicMock()
    mock_container.raise_for_status = MagicMock()
    mock_container.json.return_value = {"id": "container_111"}

    # Third POST (publish): success
    mock_publish = MagicMock()
    mock_publish.raise_for_status = MagicMock()
    mock_publish.json.return_value = {"id": "post_111"}

    # GET poll: returns FINISHED immediately
    mock_poll = MagicMock()
    mock_poll.raise_for_status = MagicMock()
    mock_poll.json.return_value = {"status_code": "FINISHED"}

    with patch("publishing.instagram.requests.post", side_effect=[mock_400, mock_container, mock_publish]), \
         patch("publishing.instagram.requests.get", return_value=mock_poll):
        post_id = instagram.post_reel("https://cdn.example.com/video.mp4", "#irl", "irl")

    mock_sleep.assert_called()
    assert post_id == "post_111"
