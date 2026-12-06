import runner as runner_module

from db import store


def test_save_and_retrieve_clip(tmp_db):
    clip_id = store.save_clip("https://twitch.tv/vod/123", "games", 85.0)
    assert isinstance(clip_id, int)
    assert clip_id > 0


def test_update_status(tmp_db):
    clip_id = store.save_clip("https://twitch.tv/vod/456", "irl", 72.0)
    store.update_clip_status(clip_id, "approved")
    pending = store.list_pending()
    assert any(c["id"] == clip_id for c in pending)


def test_save_post(tmp_db):
    clip_id = store.save_clip("https://twitch.tv/vod/789", "ufc", 90.0)
    store.save_post(clip_id, "tiktok", "tt_post_abc123")
    # não lança exceção


# ---------------------------------------------------------------------------
# Runner pipeline tests (Task 6)
# ---------------------------------------------------------------------------


def test_full_pipeline_happy_path(full_pipeline_mocks):
    """Happy-path completo: 1 clip aprovado → retorna post_ids como strings."""
    post_ids = runner_module.process_vod("https://twitch.tv/vod/999", "games")
    assert len(post_ids) >= 1
    assert all(isinstance(p, str) for p in post_ids)


def test_pipeline_full_run(full_pipeline_mocks):
    """Full happy-path: save_post deve ser chamado 2× (tiktok + instagram)."""
    post_ids = runner_module.process_vod("https://twitch.tv/vod/999", "games")
    assert len(post_ids) == 2
    assert full_pipeline_mocks.save_post.call_count == 2


def test_pipeline_rejects_clip(full_pipeline_mocks):
    """Clip rejeitado: post_video NÃO deve ser chamado; status = 'rejected'."""
    full_pipeline_mocks.send_for_review.return_value = "rejected"
    post_ids = runner_module.process_vod("https://twitch.tv/vod/999", "games")
    assert post_ids == []
    full_pipeline_mocks.post_video.assert_not_called()
    statuses = [call.args[1] for call in full_pipeline_mocks.update_clip_status.call_args_list]
    assert "rejected" in statuses


def test_pipeline_error_handling(full_pipeline_mocks):
    """Erro em post_video → TikTok marcado 'failed'; Instagram tenta independentemente."""
    full_pipeline_mocks.post_video.side_effect = Exception("TikTok API error")
    post_ids = runner_module.process_vod("https://twitch.tv/vod/999", "games")
    # TikTok failure placeholder present; Instagram may still succeed
    assert any("tiktok_failed" in p for p in post_ids)
    statuses = [call.args[1] for call in full_pipeline_mocks.update_clip_status.call_args_list]
    assert "failed" in statuses


def test_pipeline_skips_clip_below_min_duration(full_pipeline_mocks):
    """ffprobe retorna duração < 15s → post_video NÃO chamado; status 'failed'."""
    full_pipeline_mocks.opus_clip.set_clips([
        {
            "start": 0,
            "end": 10,
            "score": 95.0,
            "title": "Test Clip",
            "download_url": "http://cdn/clip.mp4",
        }
    ])
    full_pipeline_mocks.get_duration.return_value = 10.0
    post_ids = runner_module.process_vod("https://twitch.tv/vod/short", "games")
    assert post_ids == []
    full_pipeline_mocks.post_video.assert_not_called()
    statuses = [call.args[1] for call in full_pipeline_mocks.update_clip_status.call_args_list]
    assert "failed" in statuses
