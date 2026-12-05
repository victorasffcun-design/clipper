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
