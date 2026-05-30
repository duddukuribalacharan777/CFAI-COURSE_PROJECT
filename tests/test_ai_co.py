from services.ai_co import generate_co_showcase


def test_generate_co_showcase_has_all_cos():
    report = generate_co_showcase()

    assert set(report.keys()) == {"CO1", "CO2", "CO3", "CO4", "CO5"}


def test_co2_search_results_present():
    report = generate_co_showcase()
    results = report["CO2"]["algorithm_results"]

    assert {"BFS", "DFS", "UCS", "Greedy", "A*"}.issubset(set(results.keys()))
    assert report["CO2"]["heuristic_report"]["admissible"] is True
    assert report["CO2"]["heuristic_report"]["consistent"] is True


def test_co5_uncertainty_outputs_valid():
    report = generate_co_showcase()
    bayes = report["CO5"]["bayesian_network_query"]

    assert 0 <= bayes["exact_inference"] <= 1
    assert 0 <= bayes["sampling_estimate"] <= 1
    assert len(report["CO5"]["markov_tracking"]) == 4
