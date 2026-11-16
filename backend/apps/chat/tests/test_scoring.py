from apps.chat.scoring import blur_sigma, connection_score, is_valid_audio, is_valid_text, unlock_layer


def test_score_formula():
    assert connection_score(10, 3, 2) == 10 * 1 + 3 * 2 + 2 * 3


def test_layers():
    assert unlock_layer(0) == 1
    assert unlock_layer(19.9) == 1
    assert unlock_layer(20) == 2
    assert unlock_layer(60) == 3
    assert unlock_layer(60, mutual_layer4_consent=True) == 4
    assert unlock_layer(59, mutual_layer4_consent=True) == 2


def test_sigma():
    assert blur_sigma(0) == 24
    assert blur_sigma(20) == 24
    assert blur_sigma(40) == 12
    assert blur_sigma(60) == 0
    assert blur_sigma(100) == 0


def test_validity_thresholds():
    assert not is_valid_text("ciao")
    assert is_valid_text("ciao come va")
    assert not is_valid_text("x" * 161)
    assert not is_valid_audio(2.9) and is_valid_audio(3) and is_valid_audio(20) and not is_valid_audio(21)
