from unittest.mock import patch, MagicMock

import pytest

from detection import opus_clip


def test_submit_vod_returns_job_id():
    with patch("detection.opus_clip.requests.post") as mock_post:
        mock_post.return_value.json.return_value = {"job_id": "abc123"}
        mock_post.return_value.raise_for_status = MagicMock()
        job_id = opus_clip.submit_vod("https://twitch.tv/vod/123")
        assert job_id == "abc123"


def test_poll_job_returns_clips():
    mock_response = {"status": "done", "clips": [
        {"start": 10.0, "end": 50.0, "score": 85.0, "title": "Clutch play", "download_url": "https://cdn.opus.pro/clip1.mp4"},
        {"start": 120.0, "end": 155.0, "score": 72.0, "title": "Big moment", "download_url": "https://cdn.opus.pro/clip2.mp4"},
    ]}
    with patch("detection.opus_clip.requests.get") as mock_get:
        mock_get.return_value.json.return_value = mock_response
        mock_get.return_value.raise_for_status = MagicMock()
        clips = opus_clip.poll_job("abc123")
        assert len(clips) == 2
        assert clips[0]["score"] == 85.0


def test_get_clips_filters_by_score_and_duration():
    # clip com score 45 e clip com duração 5s devem ser filtrados
    mock_clips = [
        {"start": 0, "end": 40, "score": 85.0, "title": "OK", "download_url": "url1"},
        {"start": 0, "end": 40, "score": 45.0, "title": "Low score", "download_url": "url2"},
        {"start": 0, "end": 5, "score": 90.0, "title": "Too short", "download_url": "url3"},
    ]
    with patch("detection.opus_clip.poll_job", return_value=mock_clips), \
         patch("detection.opus_clip.submit_vod", return_value="job1"):
        result = opus_clip.get_clips("https://twitch.tv/vod/x")
        assert len(result) == 1
        assert result[0]["title"] == "OK"


def test_get_clips_raises_on_invalid_url():
    with patch("detection.opus_clip.requests.post") as mock_post:
        mock_post.return_value.raise_for_status.side_effect = Exception("404")
        with pytest.raises(Exception):
            opus_clip.get_clips("https://invalid.url")
