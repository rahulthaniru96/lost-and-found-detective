import pytest

from app.supervisor import GENERIC_QUESTION, decide, status_for, twin_question


def c(points, **attrs):
    return {"points": points, "attributes": attrs}


@pytest.mark.parametrize(
    ("points", "decision"),
    [
        ([], "abstain"),
        ([54, 10], "abstain"),  # just below 55
        ([55, 10], "medium"),
        ([70, 66], "twin_alert"),  # margin 4 < 5
        ([70, 65], "medium"),  # margin exactly 5: not a twin
        ([75, 70], "medium"),  # margin 5: not twin, not high
        ([75, 71], "twin_alert"),
        ([75, 65], "high"),  # margin exactly 10
        ([75, 66], "medium"),  # margin 9
        ([74, 50], "medium"),  # top just under 75
        ([90], "high"),  # single candidate: margin = top
    ],
)
def test_every_branch_and_boundary(points, decision):
    result = decide([c(p) for p in points])
    assert result.decision == decision
    assert result.band == {"abstain": "low", "high": "high"}.get(decision, "medium")


def test_unchecked_scores_never_reach_high():
    result = decide([c(90)], checked=False)
    assert result.decision == "medium" and result.note


def test_twin_question_uses_differing_public_attribute():
    result = decide([c(80, color="black", brand="HP"), c(78, color="grey", brand="HP")])
    assert result.decision == "twin_alert" and "black" in result.question and "grey" in result.question
    assert twin_question({"color": "black"}, {"color": "Black"}) == GENERIC_QUESTION


@pytest.mark.parametrize(
    ("points", "status"), [(70, "matched"), (69, "possible"), (40, "possible"), (39, "dropped")]
)
def test_status_mapping(points, status):
    assert status_for(points) == status
