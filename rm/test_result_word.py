from rm.voters import result_word

def test_word_follows_the_shown_return():
    assert result_word(0.1, -0.5) == "won"          # small positive return, negative usd: still "won"
    assert result_word(-0.3, 2.0) == "lost"
    assert result_word(0.04, 1.0) == "even" and result_word(-0.04, -1.0) == "even" and result_word(0.0) == "even"
    assert result_word(None, 3.0) == "won" and result_word(None, -3.0) == "lost" and result_word(None) is None
