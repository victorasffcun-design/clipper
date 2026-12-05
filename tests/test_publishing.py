from unittest.mock import patch, MagicMock, mock_open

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

    mock_publish = MagicMock()
    mock_publish.raise_for_status = MagicMock()
    mock_publish.json.return_value = {"data": {"post_id": "tt_123"}}

    mock_upload = MagicMock()
    mock_upload.raise_for_status = MagicMock()

    with patch("publishing.tiktok.requests.post", side_effect=[mock_init, mock_publish]), \
         patch("publishing.tiktok.requests.put", return_value=mock_upload), \
         patch("builtins.open", mock_open(read_data=b"video")):
        post_id = tiktok.post_video("tests/fixtures/sample.mp4", "#games #clip", "games")

    assert isinstance(post_id, str)
    assert post_id != ""


def test_post_reel_returns_post_id():
    mock_container = MagicMock()
    mock_container.raise_for_status = MagicMock()
    mock_container.json.return_value = {"id": "container_123"}

    mock_publish = MagicMock()
    mock_publish.raise_for_status = MagicMock()
    mock_publish.json.return_value = {"id": "post_456"}

    with patch("publishing.instagram.requests.post", side_effect=[mock_container, mock_publish]):
        post_id = instagram.post_reel("tests/fixtures/sample.mp4", "#irl #clip", "irl")

    assert isinstance(post_id, str)
    assert post_id != ""


def test_post_video_raises_on_error():
    mock_resp = MagicMock()
    mock_resp.status_code = 400
    http_error = req_lib.exceptions.HTTPError(response=mock_resp)
    mock_resp.raise_for_status.side_effect = http_error

    with patch("publishing.tiktok.requests.post", return_value=mock_resp):
        with pytest.raises(req_lib.exceptions.HTTPError):
            tiktok.post_video("tests/fixtures/sample.mp4", "#games", "games")


def test_post_reel_raises_on_error():
    mock_resp = MagicMock()
    mock_resp.status_code = 400
    http_error = req_lib.exceptions.HTTPError(response=mock_resp)
    mock_resp.raise_for_status.side_effect = http_error

    with patch("publishing.instagram.requests.post", return_value=mock_resp):
        with pytest.raises(req_lib.exceptions.HTTPError):
            instagram.post_reel("tests/fixtures/sample.mp4", "#irl", "irl")
