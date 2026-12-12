from adpulse.metrics.calculator import evaluate_secondary_operator


def test_secondary_operators_and_boundaries():
    assert evaluate_secondary_operator(10.0, "<=", 10.0) is True
    assert evaluate_secondary_operator(10.01, "<=", 10.0) is False
    assert evaluate_secondary_operator(85.0, ">=", 85.0) is True
    assert evaluate_secondary_operator(84.99, ">=", 85.0) is False
    assert evaluate_secondary_operator(5.0, "<", 5.0) is False
    assert evaluate_secondary_operator(5.0, ">", 5.0) is False
    assert evaluate_secondary_operator(5.0, "==", 5.0) is True
