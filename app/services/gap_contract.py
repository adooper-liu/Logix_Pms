"""Business explanations of existing binding rules; never a second readiness engine."""

from app.schemas.asset_graph import GapAffectedOut, GapContextOut, GapEntryOut, ReadinessBlockerOut

# Each completion describes the existing predicate, not additional business requirements.
DEFINITIONS = {
    "BINDING_GOAL_INCOMPLETE": (
        "活动目标口径未齐",
        "为受影响活动补齐目标值、非空计量口径和指标方向。",
        "每个受影响活动至少有一个活动级指标；所有关联活动指标均有目标值、非空计量口径和有效方向。",
        "monitor",
        "kpi",
        "去维护活动指标",
    ),
    "BINDING_TEAM_INCOMPLETE": (
        "活动责任绑定未齐",
        "核对活动/节点的唯一负责角色、有效成员岗位，以及节点负责人岗位。流程级事项不能代替活动责任。",
        "活动已建模；每个节点有有效负责人岗位，且有唯一节点级或活动级 A；相关角色成员有效、归于同一有效岗位，无责任冲突。",
        "designer",
        "binding",
        "去核对责任绑定",
    ),
    "BINDING_RESOURCE_INCOMPLETE": (
        "活动资源依据未齐",
        "核对适用岗位的已验证标准工时、节点专属记录载体、判断节点启用规则和原资源引用。设计估算不代替验证工时。",
        "活动各节点有适用岗位的已验证标准工时和专属记录载体，判断节点有启用规则，所有引用资源有效。",
        "monitor",
        "workload",
        "去核对工作量资源",
    ),
    "BINDING_METHOD_INCOMPLETE": (
        "活动作业标准与控制依据未齐",
        "补齐活动适用的生效 SOP/制度及控制依据；可引用标准控制点、有效控制证据或模型控制关系。",
        "受影响活动有直接适用的生效 SOP/制度，且有标准控制点、已支持/裁决的有效控制证据或模型控制关系之一。",
        "designer",
        "binding",
        "去核对标准与控制",
    ),
    "BINDINGS_NOT_CONFIRMED": (
        "模型绑定依据待核对",
        "核对引用是否变化或失效；需要变更时建立新工作版，补齐来源后重新固定，并按发布规则办理。",
        "指定模型版本的绑定快照存在，相关来源有效，且与当前引用内容一致。新版本的确认不会冒充旧版本已修复。",
        "designer",
        "binding",
        "去核对模型绑定依据",
    ),
    "BINDING_SCOPE_EMPTY": (
        "没有可核对的活动范围",
        "核对当前模型及其活动映射。",
        "指定模型有可核对的活动与节点。",
        "designer",
        "model",
        "去核对模型范围",
    ),
    "NODE_ACTIVITY_UNMAPPED": (
        "模型节点活动映射未齐",
        "核对节点和本流程正式 L4 活动的关系及冲突。",
        "受影响节点映射到本流程有效 L4 活动，且没有映射冲突。",
        "designer",
        "model",
        "去核对活动映射",
    ),
    "BINDING_ACTIVITY_UNMODELED": (
        "流程活动尚未建模",
        "在模型中实现受影响 L4 活动，并明确节点与活动的关系。",
        "受影响活动在指定模型中有对应节点。",
        "designer",
        "model",
        "去补活动建模",
    ),
    "MODEL_NOT_VERSIONED": (
        "模型版本未发布",
        "当前流程没有可作为资产依据的已发布模型版本。",
        "指定流程存在已发布且可追溯的模型版本。",
        "designer",
        "model",
        "去发布模型",
    ),
    "EVIDENCE_CONFLICT": (
        "证据主张存在未裁决冲突",
        "核对冲突主张的来源和适用范围，并记录有权治理结论。",
        "相关冲突组已裁决，或主张状态已不再构成未决冲突。",
        "monitor",
        "analysis",
        "去分析并裁决证据",
    ),
    "EVIDENCE_EXPIRED": (
        "证据主张已过期",
        "续证或重新采集受影响证据，不能继续沿用过期主张。",
        "受影响证据在当前日期有效，或已被新的有效证据替代。",
        "monitor",
        "analysis",
        "去分析并更新证据",
    ),
}


def describe_gap(
    code,
    message,
    targets,
    *,
    process_id,
    model_version_id,
    profile,
    activities=(),
    nodes=(),
    reason=None,
):
    """Decorate an existing failed predicate without changing its result or order."""
    title, action, completion, view, tab, entry_label = DEFINITIONS[code]
    context = GapContextOut(
        process_id=process_id,
        model_version_id=model_version_id,
        profile=profile,
        activity_ids=sorted({a.activity_id for a in activities}),
        node_keys=sorted({n.node_key for n in nodes}),
    )
    params = {
        "process": process_id,
        "tab": tab,
        "gap": code,
        "gap_model": model_version_id,
        "gap_profile": profile,
    }
    if len(context.activity_ids) == 1:
        params["activity"] = context.activity_ids[0]
    # Do not auto-position a same-named node in a different design version.
    affected = [
        GapAffectedOut(
            activity_id=a.activity_id,
            activity_code=a.activity_code,
            activity_name=a.activity_name,
            node_keys=a.node_keys,
        )
        for a in activities
    ]
    return ReadinessBlockerOut(
        code=code,
        message=message,
        targets=list(targets),
        title=title,
        reason=reason or message,
        action=action,
        entry=GapEntryOut(view=view, label=entry_label, params=params),
        completion=completion,
        context=context,
        affected=affected,
    )
