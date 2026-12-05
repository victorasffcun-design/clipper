from review import telegram_bot


def test_send_for_review_returns_approved_on_button(mock_bot):
    """Usuário clica Aprovar → retorna 'approved'."""
    mock_bot.simulate_callback("approve")
    result = telegram_bot.send_for_review(
        1, "tests/fixtures/sample.mp4", "Clutch play", 85.0, "games"
    )
    assert result == "approved"


def test_send_for_review_returns_rejected_on_button(mock_bot):
    """Usuário clica Rejeitar → retorna 'rejected'."""
    mock_bot.simulate_callback("reject")
    result = telegram_bot.send_for_review(
        1, "tests/fixtures/sample.mp4", "Meh moment", 62.0, "irl"
    )
    assert result == "rejected"


def test_send_for_review_returns_approved_on_timeout(mock_bot):
    """Sem resposta dentro do timeout → auto-aprova."""
    mock_bot.simulate_timeout()
    result = telegram_bot.send_for_review(
        1, "tests/fixtures/sample.mp4", "Live moment", 78.0, "ufc", timeout_s=1
    )
    assert result == "approved"


def test_expired_callback_does_not_crash(mock_bot):
    """Callback que chega com clip_id errado (late) não lança exceção."""
    mock_bot.simulate_late_callback()
    # Não lança — apenas verifica que a chamada ao método não estoura
