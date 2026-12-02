"""Synthetic gap contracts: same source, version and completion at every entry."""

from uuid import uuid4

import pytest
from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.monitor import KpiDefinition
from app.models.process import ProcessArch, ProcessModelVersion
from app.services import binding_readiness


@pytest.fixture
def gap_case(client):
    with SessionLocal() as db:
        suffix = uuid4().hex[:8]
        process = ProcessArch(code=f"GAP-{suffix}", name="合成流程", level=3)
        activity = ProcessArch(code=f"GAPA-{suffix}", name="合成活动", level=4, parent=process)
        db.add_all([process, activity])
        db.flush()
        version = ProcessModelVersion(
            process_id=process.id,
            version=1,
            status="PUBLISHED",
            snapshot={
                "nodes": [
                    {
                        "node_key": "work",
                        "name": "合成作业",
                        "node_type": "TASK",
                        "process_arch_id": activity.id,
                    }
                ],
                "edges": [],
            },
        )
        db.add(version)
        db.flush()
        yield db, process, activity, version
        db.rollback()


def test_five_gaps_have_typed_context_and_distinct_real_entries(gap_case):
    db, process, activity, version = gap_case
    gate = binding_readiness.binding_gate(
        db, process.id, profile="PERFORMANCE", model_version_id=version.id
    )
    expected = {
        "BINDING_GOAL_INCOMPLETE": ("monitor", "kpi"),
        "BINDING_TEAM_INCOMPLETE": ("designer", "binding"),
        "BINDING_RESOURCE_INCOMPLETE": ("monitor", "workload"),
        "BINDING_METHOD_INCOMPLETE": ("designer", "binding"),
        "BINDINGS_NOT_CONFIRMED": ("designer", "binding"),
    }
    by_code = {b.code: b.model_dump() for b in gate.blockers}
    for code, (view, tab) in expected.items():
        item = by_code[code]
        assert all(item[field] for field in ("title", "reason", "action", "completion"))
        assert item["entry"]["view"] == view
        assert item["entry"]["params"]["tab"] == tab
        assert item["context"]["process_id"] == process.id
        assert item["context"]["model_version_id"] == version.id
        assert item["context"]["profile"] == "PERFORMANCE"
        if code != "BINDINGS_NOT_CONFIRMED":
            assert item["context"]["activity_ids"] == [activity.id]
            assert item["affected"][0]["activity_name"] == "合成活动"
            assert item["affected"][0]["node_keys"] == ["work"]


def test_recheck_uses_same_rule_and_closes_only_the_fixed_gap(gap_case):
    db, process, activity, version = gap_case
    before = binding_readiness.gap_status(
        db,
        process.id,
        "BINDING_GOAL_INCOMPLETE",
        model_version_id=version.id,
        profile="PERFORMANCE",
    )
    assert before["resolved"] is False
    db.add(
        KpiDefinition(
            code=f"K-{process.code}",
            name="合成指标",
            dimension="EFFICIENCY",
            activity_id=activity.id,
            process_id=process.id,
            target_value=0,
            direction="LOWER_BETTER",
            measurement={"source_kind": "MANUAL"},
        )
    )
    db.flush()
    after = binding_readiness.gap_status(
        db,
        process.id,
        "BINDING_GOAL_INCOMPLETE",
        model_version_id=version.id,
        profile="PERFORMANCE",
    )
    assert after["resolved"] is True
    assert after["model_version_id"] == version.id
    assert "BINDING_TEAM_INCOMPLETE" in after["remaining_codes"]
    assert db.scalar(select(ProcessModelVersion.id).where(ProcessModelVersion.id == version.id))


def test_recheck_rejects_other_process_model_and_unknown_code(gap_case):
    from fastapi import HTTPException

    db, process, _activity, version = gap_case
    other = ProcessArch(code=f"OTHER-{process.code}", name="其他流程", level=3)
    db.add(other)
    db.flush()
    with pytest.raises(HTTPException):
        binding_readiness.gap_status(
            db,
            other.id,
            "BINDING_GOAL_INCOMPLETE",
            model_version_id=version.id,
            profile="PERFORMANCE",
        )
    with pytest.raises(HTTPException):
        binding_readiness.gap_status(
            db, process.id, "UNKNOWN_GAP", model_version_id=version.id, profile="PERFORMANCE"
        )
