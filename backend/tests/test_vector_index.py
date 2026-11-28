from app.services.vector_index import VECTOR_SIZE, _vector


def test_local_vector_is_normalized_and_repeatable():
    first = _vector("Find database connection code")
    second = _vector("Find database connection code")

    assert len(first) == VECTOR_SIZE
    assert first == second
    assert abs(sum(value * value for value in first) ** 0.5 - 1.0) < 1e-9


def test_local_vector_is_empty_for_text_without_tokens():
    assert _vector("--- !!") == [0.0] * VECTOR_SIZE
