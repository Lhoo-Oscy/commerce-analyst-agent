from copy import deepcopy
from commerce_agent.evaluate import grade
from commerce_agent.schemas import Metric
from commerce_agent.oracle import PandasOracle
from commerce_agent.queries import reference_sql
from commerce_agent.sql_guard import QueryEngine


def record(settings, july):
    target = july.model_copy(update={"metrics": [Metric.GMV, Metric.AOV], "categories": ["electronics"]})
    actual_spec = target.model_copy(update={"dimension": "category"})
    evidence = QueryEngine(settings.warehouse).run(reference_sql(actual_spec), actual_spec)
    evidence["id"] = "q1"
    run = {"status": "completed", "evidence": [evidence], "report": {"rejected_citations": []}}
    case = {"action": "analyze", "spec": target.model_dump(mode="json")}
    return run, case


def test_single_fixed_category_is_equivalent_to_filtered_total(settings, july):
    run, case = record(settings, july)
    assert grade(run, case, PandasOracle(settings.warehouse))[0]


def test_equivalence_does_not_accept_wrong_amount_or_duplicate_rows(settings, july):
    run, case = record(settings, july)
    wrong = deepcopy(run)
    wrong["evidence"][0]["rows"][0]["gmv"] += 1
    assert not grade(wrong, case, PandasOracle(settings.warehouse))[0]
    duplicate = deepcopy(run)
    duplicate["evidence"][0]["rows"].append(deepcopy(duplicate["evidence"][0]["rows"][0]))
    assert not grade(duplicate, case, PandasOracle(settings.warehouse))[0]


def test_compound_case_requires_correct_results_for_every_dimension(settings, july):
    category = july.model_copy(update={"dimension": "category"})
    state = july.model_copy(update={"dimension": "state", "metrics": [Metric.ORDERS]})
    case = {"action": "analyze", "specs": [spec.model_dump(mode="json") for spec in (category, state)]}
    engine = QueryEngine(settings.warehouse)
    oracle = PandasOracle(settings.warehouse)
    category_result = engine.run(reference_sql(category), category)
    state_result = engine.run(reference_sql(state), state)
    run = {"status": "completed", "evidence": [category_result]}
    assert not grade(run, case, oracle)[0]

    wrong_state = deepcopy(state_result)
    wrong_state["rows"][0]["orders"] += 1
    run["evidence"].append(wrong_state)
    assert not grade(run, case, oracle)[0]

    run["evidence"].append(state_result)
    assert grade(run, case, oracle)[0]


def test_compound_case_cannot_use_a_group_for_the_requested_total(settings, july):
    run, legacy_case = record(settings, july)
    category = run["evidence"][0]["spec"]
    case = {"action": "analyze", "specs": [legacy_case["spec"], category]}
    assert not grade(run, case, PandasOracle(settings.warehouse))[0]
