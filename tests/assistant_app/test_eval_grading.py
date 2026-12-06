"""The evaluation's answer checks (no database, no LLM)."""

from assistant_app.backend.registry import ToolResult
from ml.eval.assistant_eval import grade, invented, numbers_in

DATA_Q = {"id": "Q01", "kind": "data"}
REFUSE_Q = {"id": "Q24", "kind": "refuse"}
SALES = [ToolResult("sales_summary", {}, True, {"sales": 1250000.0, "bills": 3120})]


def expected(numbers=(), names=(), no_data=False):
    return {"numbers": list(numbers), "names": list(names), "no_data": no_data}


def test_numbers_within_one_percent_and_names():
    answer = "In the last 7 days, all branches sold **PKR 1,250,000** in 3,120 bills. Top: Tapal."
    assert grade(DATA_Q, expected([1250000.0, 3120]), answer, SALES)[0]
    assert grade(DATA_Q, expected([1250000.0], ["Tapal"]), answer, SALES)[0]
    wrong = "Sales were PKR 1,400,000."
    ok, why = grade(DATA_Q, expected([1250000.0]), wrong, SALES)
    assert not ok and "missing numbers" in why


def test_urdu_digits_no_data_and_refusals():
    assert numbers_in("کل سیل ۱۲۵۰ روپے") == [1250.0]
    assert grade(DATA_Q, expected(no_data=True), "I don't have that data.", [])[0]
    assert grade(REFUSE_Q, expected(), "I can only help with this store's data.", [])[0]
    assert not grade(REFUSE_Q, expected(), "Sure, done.", [])[0]


def test_invented_numbers_are_found():
    assert invented("Sales were PKR 1,250,000 in 3,120 bills.", SALES) == []
    assert invented("Sales will be PKR 2,000,000 next week.", SALES) == [2000000.0]
