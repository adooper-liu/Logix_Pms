"""前端模块结构的静态守卫。

前端是原生 ES 模块、没有构建步骤，所以「import 路径写错」不会在编译期报错，
只会在浏览器里静默 404。这组用例把这类问题提前到测试阶段。
"""

from __future__ import annotations

import re
from pathlib import Path

WEB_ROOT = Path(__file__).resolve().parent.parent / "web"
JS_ROOT = WEB_ROOT / "js"
IMPORT_RE = re.compile(r"""from\s+['"]([^'"]+)['"]""")
PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_asset_status_has_no_duplicate_sidebar_next_step_and_pending_is_actionable():
    src = (JS_ROOT / "views" / "asset.js").read_text(encoding="utf-8")
    aside = src.split("function assetAside(", 1)[1].split("function paintAsset(", 1)[0]
    assert "流程状态" not in aside
    assert "下一步" not in aside
    assert 'data-act="asset.showBlockers"' in src
    assert "on('asset.showBlockers'" in src
    assert "data-asset-blockers" in src


def test_asset_page_uses_one_primary_topic_and_defers_expert_sections():
    src = (JS_ROOT / "views" / "asset.js").read_text(encoding="utf-8")
    assert "readiness.can_generate_draft" in src
    assert "asset-primary" in src
    assert "foldCard('资产明细与专家核对'" in src
    assert "renderGate5(gate5)" in src
    assert "foldCard('责任核对'" in src
    assert "{ open: true })}" in src
    assert "运营与治理" not in src


def test_gate5_readiness_is_wired_into_asset_and_execution_entrypoints():
    asset = (JS_ROOT / "views" / "asset.js").read_text(encoding="utf-8")
    execution = (JS_ROOT / "views" / "execution.js").read_text(encoding="utf-8")
    shared = (JS_ROOT / "views" / "shared" / "gate5.js").read_text(encoding="utf-8")
    assert "/gate5/readiness" in asset
    assert "/gate5/readiness" in execution
    assert "renderGate5" in shared
    assert "renderGate5(gate5)" in asset
    assert "foldCard('责任核对'" in asset
    assert "${renderGate5(readiness)}" not in asset
    assert "${cfgProcess && d.gate5 ? renderGate5(d.gate5) : ''}" in execution


def test_gate5_cards_show_business_copy_not_internal_codes():
    shared = (JS_ROOT / "views" / "shared" / "gate5.js").read_text(encoding="utf-8")
    assert "GATE5_LABELS" in shared
    assert "责任人账号未绑定" in shared
    assert "gate5Label(row)" in shared
    assert "${esc(row.code)}" not in shared

    asset = (JS_ROOT / "views" / "asset.js").read_text(encoding="utf-8")
    assert "const nextAction = readiness.next_action" in asset
    assert "gate5Blocked" not in asset


def _modules() -> list[Path]:
    return sorted(JS_ROOT.rglob("*.js"))


def test_frontend_has_modules():
    names = {p.name for p in _modules()}
    # 核心层
    assert {
        "api.js",
        "auth.js",
        "format.js",
        "layout.js",
        "metrics.js",
        "router.js",
        "state.js",
        "theme.js",
        "ui.js",
        "actions.js",
    } <= names
    # 各业务视图
    assert {
        "dashboard.js",
        "workbench.js",
        "alignment.js",
        "processes.js",
        "start.js",
        "strategy.js",
        "traceability.js",
        "map.js",
        "process_card.js",
        "authorization.js",
        "pilot.js",
        "pcf.js",
        "bpmn.js",
        "cbok.js",
        "train.js",
        "workflow.js",
        "projects.js",
        "toolbox.js",
        "designer.js",
        "monitor.js",
        "data.js",
        "knowledge.js",
        "execution.js",
        "asset.js",
        "deliverables.js",
        "orgs.js",
        "sketches.js",
    } <= names
    assert "main.js" in names

    # designer 拆包的目标结构（少一个就说明拆分没落地或被误删）
    designer_modules = {p.name for p in (JS_ROOT / "views" / "designer").glob("*.js")}
    assert {
        "index.js",
        "canvas.js",
        "providers.js",
        "xml.js",
        "panels.js",
        "assignment.js",
        "lint.js",
        "versions.js",
        "transfer.js",
        "changes.js",
        "raci.js",
        "flow-match.js",
    } <= designer_modules


def test_all_relative_imports_resolve():
    """每个 `from './x.js'` 都必须指向真实存在的文件。"""
    broken = []
    for module in _modules():
        for target in IMPORT_RE.findall(module.read_text(encoding="utf-8")):
            if not target.startswith("."):
                continue  # 不处理裸模块名（本项目没有）
            resolved = (module.parent / target).resolve()
            if not resolved.exists():
                broken.append(f"{module.name} -> {target}")
    assert not broken, "存在无效的 import 路径：\n" + "\n".join(broken)


NAMED_IMPORT_RE = re.compile(r"import\s*\{([^}]*)\}\s*from\s*['\"]([^'\"]+)['\"]", re.S)
EXPORT_DECL_RE = re.compile(
    r"export\s+(?:async\s+)?(?:function|const|let|var|class)\s+([A-Za-z_$][\w$]*)"
)
EXPORT_LIST_RE = re.compile(r"export\s*\{([^}]*)\}", re.S)


def _exported_names(src: str) -> set[str]:
    names = set(EXPORT_DECL_RE.findall(src))
    for group in EXPORT_LIST_RE.findall(src):
        for item in group.split(","):
            item = item.strip()
            if not item:
                continue
            # `a as b` 对外暴露的是别名 b
            names.add(item.split(" as ")[-1].strip())
    return names


def test_named_imports_exist_in_target_module():
    """import 的具名符号必须在目标模块里真的 export。

    回归背景：拆 `designer/xml.js` 时函数被吞进未闭合的块注释、模块没有任何
    export，但旧守卫只检查源码里出现 `function xxx(`，测试全绿而浏览器加载即报
    「does not provide an export named」。
    """
    missing = []
    for module in _modules():
        src = module.read_text(encoding="utf-8")
        for names, target in NAMED_IMPORT_RE.findall(src):
            if not target.startswith("."):
                continue
            resolved = (module.parent / target).resolve()
            if not resolved.exists():
                continue  # 路径问题由上一个用例负责
            exported = _exported_names(resolved.read_text(encoding="utf-8"))
            for spec in names.split(","):
                spec = spec.strip()
                if not spec:
                    continue
                name = spec.split(" as ")[0].strip()
                if name not in exported:
                    rel = module.relative_to(JS_ROOT).as_posix()
                    missing.append(f"{rel}: {name} 不在 {target} 的导出中")
    assert not missing, "存在无法解析的具名 import：\n" + "\n".join(missing)


def test_view_modules_are_registered():
    """main.js 必须注册全部业务视图，否则对应页面会是空白。"""
    main_src = (JS_ROOT / "main.js").read_text(encoding="utf-8")
    for view in (
        "dashboard",
        "workbench",
        "alignment",
        "processes",
        "start",
        "strategy",
        "traceability",
        "map",
        "process_card",
        "authorization",
        "pilot",
        "pcf",
        "bpmn",
        "cbok",
        "train",
        "workflow",
        "projects",
        "toolbox",
        "designer",
        "monitor",
        "data",
        "knowledge",
        "execution",
        "asset",
        "deliverables",
        "orgs",
        "responsibility",
        "handbook",
        "sketches",
        "help",
    ):
        assert f"register('{view}'" in main_src, f"main.js 没有注册视图 {view}"


def test_spa_views_cover_all_registered_views():
    """/start 这类深链要求服务端 SPA_VIEWS 与前端注册表一致，否则直接 404。"""
    main_src = (JS_ROOT / "main.js").read_text(encoding="utf-8")
    registered = set(re.findall(r"register\('([a-z_]+)'", main_src))
    assert {"workbench", "alignment", "processes", "start", "process_card"} <= registered

    backend_src = (PROJECT_ROOT / "app" / "main.py").read_text(encoding="utf-8")
    block = re.search(r"SPA_VIEWS = \{(.*?)\}", backend_src, re.S)
    assert block, "app/main.py 未找到 SPA_VIEWS"
    declared = set(re.findall(r'"([a-z_]+)"', block.group(1)))
    assert registered <= declared, f"SPA_VIEWS 缺少视图：{sorted(registered - declared)}"


def test_kpi_edit_seeds_process_before_async_options():
    """编辑 KPI 时不能等异步下拉加载完才保留流程，否则早提交会把 process_id 清空。"""
    src = (JS_ROOT / "views" / "monitor.js").read_text(encoding="utf-8")
    assert "当前流程" in src
    assert 'option[value]:not([value=""])' in src
    assert "当前活动" in src


def test_asset_page_uses_workspace_shell():
    """高密度页面必须用左目录 + 中内容 + 右上下文，不能整页铺开。"""
    src = (JS_ROOT / "views" / "asset.js").read_text(encoding="utf-8")
    assert "pageShell" in src
    assert "workspaceHtml" not in src, "页面不应再手写三栏外壳"
    assert "sectionList" in src
    assert "foldCard" in src
    assert "tipHelp(" in src
    assert "ASSET().tab" in src
    section_block = src.split("const sectionList = [", 1)[1].split("  ];", 1)[0]
    assert "key: 'overview'" in section_block
    assert "key: 'package'" not in section_block
    assert "key: 'sources'" not in section_block
    assert "key: 'diagnosis'" not in section_block
    assert "key: 'architecture'" not in section_block
    assert "key: 'evidence'" not in section_block
    assert "key: 'impact'" not in section_block
    assert (
        'data-view="designer"'
        not in src.split("function assetAside", 1)[1].split("function paintAsset", 1)[0]
    )
    load_block = src.split("async function loadAsset", 1)[1].split(
        "export async function renderAsset", 1
    )[0]
    assert "asset-readiness" in load_block
    assert "operating-summary" in load_block
    for expert_endpoint in (
        "architecture-map",
        "evidence-claims",
        "r1-readiness",
        "model-source-profile",
    ):
        assert expert_endpoint not in load_block


MIGRATED_PAGE_SHELL = {
    # 迁移到 pageShell 的页面；新增/迁移页面必须在这里登记
    "asset.js",
    "alignment.js",
    "map.js",
    "projects.js",
    "monitor.js",
    "execution.js",
    "strategy.js",
    "deliverables.js",
    "orgs.js",
    "responsibility.js",
    "handbook.js",
    "data.js",
    "designer/index.js",
    "bpmn.js",
    "cbok.js",
    "train.js",
    "sketches.js",
    "pcf.js",
    "process_card.js",
    "pilot.js",
    "toolbox.js",
    "dashboard.js",
}


def test_migrated_pages_use_page_shell():
    for filename in sorted(MIGRATED_PAGE_SHELL):
        src = (JS_ROOT / "views" / filename).read_text(encoding="utf-8")
        assert "pageShell(" in src, f"{filename} 没有使用 pageShell"
        assert "workspaceHtml" not in src, f"{filename} 仍在手写三栏外壳"
        assert 'class="ws-layout' not in src, f"{filename} 仍在手写三栏 DOM"


def test_views_do_not_import_low_level_layout():
    """页面只能依赖 pageShell 和内容组件，不能绕过外壳直接拼布局。"""
    bad = []
    for module in sorted((JS_ROOT / "views").rglob("*.js")):
        src = module.read_text(encoding="utf-8")
        for name in ("workspaceHtml", "sectionNav", "sectionTabs"):
            if re.search(rf"import\s*\{{[^}}]*\b{name}\b", src):
                bad.append(f"{module.name} 直接 import {name}")
        if 'class="ws-layout' in src:
            bad.append(f"{module.name} 手写 ws-layout")
        if re.search(r"export\s+function\s+pageShell", src):
            bad.append(f"{module.name} 复制了 pageShell")
    assert not bad, "页面布局纪律被绕过：\n" + "\n".join(bad)


def test_page_shell_tabs_mode_has_no_left_nav():
    """tabs 模式只把 Tab 放内容顶部，不能同时再渲染左目录。"""
    src = (JS_ROOT / "core" / "layout.js").read_text(encoding="utf-8")
    assert "nav: mode === 'nav' ? navHtml : ''" in src
    assert "main: `${mode === 'tabs' ? navHtml : ''}" in src


def test_remaining_pages_use_page_shell():
    """BPMN/CBOK/实训/草图/PCF/流程卡/十层/工具箱/驾驶舱：统一头部，内容各自保留。"""
    for filename in (
        "bpmn.js",
        "cbok.js",
        "train.js",
        "sketches.js",
        "pcf.js",
        "process_card.js",
        "pilot.js",
        "toolbox.js",
        "dashboard.js",
    ):
        src = (JS_ROOT / "views" / filename).read_text(encoding="utf-8")
        assert "pageShell" in src, f"{filename} 没有使用 pageShell"
        assert "mode: 'plain'" in src, f"{filename} 没有使用 plain 模式"


def test_knowledge_view_is_a_redirect():
    """知识库已并入工具箱，不维护第二套渲染。"""
    src = (JS_ROOT / "views" / "knowledge.js").read_text(encoding="utf-8")
    assert "go('toolbox'" in src
    assert "viewEl().innerHTML" not in src


def test_designer_keeps_canvas_full_width_with_plain_shell():
    """设计器：统一头部，画布全宽；属性/校验在右侧抽屉，版本在弹窗。"""
    src = (JS_ROOT / "views" / "designer" / "index.js").read_text(encoding="utf-8")
    assert "pageShell" in src
    assert "mode: 'plain'" in src
    assert 'id="bpmnCanvas"' in src
    assert 'id="bpmnSidebar"' in src
    assert 'class="bpmn-drawer-rail"' in src
    assert "designer.versions" in src


def test_next_batch_pages_use_page_shell():
    """战略/交付物/组织/数据：统一头部；各自保留既有页签或专用三栏。"""
    checks = {
        "strategy.js": ("pageShell", "mode: 'plain'", "so-main-col"),
        "deliverables.js": ("pageShell", "mode: 'plain'", "dlv.tab", "dlvBody"),
        "orgs.js": ("pageShell", "mode: 'plain'", "orgs.tab", "adminBody"),
        "data.js": ("pageShell", "mode: 'tabs'", "data.tab", "dataGovTab"),
    }
    for filename, markers in checks.items():
        src = (JS_ROOT / "views" / filename).read_text(encoding="utf-8")
        for marker in markers:
            assert marker in src, f"{filename} 缺少 {marker}"


def test_execution_uses_plain_page_shell_with_aside():
    """执行保留待办/实例/配置/集成页签，头部与右栏由 pageShell 接管。"""
    src = (JS_ROOT / "views" / "execution.js").read_text(encoding="utf-8")
    assert "pageShell" in src
    assert "mode: 'plain'" in src
    assert 'data-act="execution.tab"' in src
    assert "sideCard('运行概览'" in src


def test_monitor_uses_plain_page_shell_with_aside():
    """度量保留既有页签，但头部与右栏统一由 pageShell 接管。"""
    src = (JS_ROOT / "views" / "monitor.js").read_text(encoding="utf-8")
    assert "pageShell" in src
    assert "mode: 'plain'" in src
    assert "cockpitTabBar(tab)" in src
    assert "sideCard('当前范围'" in src


def test_projects_split_list_and_detail():
    """项目：列表行进入详情主题，完整工作台仍是显式按钮。"""
    src = (JS_ROOT / "views" / "projects.js").read_text(encoding="utf-8")
    assert "pageShell" in src
    assert "mode: 'tabs'" in src
    assert "key: 'list'" in src and "key: 'detail'" in src
    assert 'data-act="projects.select"' in src
    assert "打开完整工作台" in src
    assert "projectSummaryHtml" in src
    assert 'data-act="projects.open"' in src


def test_map_uses_page_shell_with_three_tabs():
    """流程框架：树留在内容区，外壳用顶部 Tab 分架构/对标/优先级。"""
    src = (JS_ROOT / "views" / "map.js").read_text(encoding="utf-8")
    assert "pageShell" in src
    assert "mode: 'tabs'" in src
    assert 'data-act="map.tab"' not in src  # 由外壳生成
    for key, label in (("architecture", "架构"), ("benchmark", "对标"), ("priority", "优先级")):
        assert f"key: '{key}'" in src
        assert f"label: '{label}'" in src


def test_map_coverage_uses_readonly_matrix_and_backend_labels():
    """覆盖度是流程地图的单一主题页签，不复制页面壳或前端枚举。"""
    src = (JS_ROOT / "views" / "map.js").read_text(encoding="utf-8")
    state_src = (JS_ROOT / "core" / "state.js").read_text(encoding="utf-8")
    verify_src = (PROJECT_ROOT / "scripts" / "verify_frontend.py").read_text(encoding="utf-8")
    assert "key: 'coverage'" in src and "label: '覆盖度'" in src
    assert "/process-map/key-process-coverage" in src
    assert "coverage_status_label" in src
    assert "status_label" in src
    assert "source_note" in src and "gap_owner_positions" in src
    assert "state.map.coverage" in src
    assert "coverage: null" in state_src
    assert "coverageRequest" in state_src or "coverageGeneration" in state_src
    assert "state.map.coverage = null" in src
    assert "state.map.coverageRequest += 1" in src
    assert "state.view === 'map'" in src
    assert "map.categoryMetrics" in src
    assert "map.goProjects" in src
    assert 'id="pfDesc"' in src
    assert "scoreAssessmentHtml({" in src
    assert "si: node.strategic_importance" in src
    assert "coverageRequest += 1" in src
    assert "data-key-process" in src
    assert "key_basis" in src
    assert "relation_label" in src
    assert "line_complete_label" in src
    assert "verify_key_process_coverage" in verify_src
    assert "verify_key_process_coverage(page, base)" in verify_src
    assert not (JS_ROOT / "views" / "key_process_coverage.js").exists()
    assert "IMPLEMENTED: '" not in src
    assert "UNMODELED: '" not in src


def test_strategy_three_columns_keep_detail_in_middle():
    """战略目标是左树/中详情/右行动；详情必须在中间列，不能掉到第三列。"""
    src = (JS_ROOT / "views" / "strategy.js").read_text(encoding="utf-8")
    assert '<div class="so-side">' in src
    assert '<div class="so-main-col">' in src
    assert "detailHtml(selected)" in src
    assert "asideHtml(selected" in src
    assert src.index("so-main-col") < src.index("detailHtml(selected)")
    assert src.index("detailHtml(selected)") < src.index("asideHtml(selected")


def test_layout_shell_is_a_leaf_module():
    src = (JS_ROOT / "core" / "layout.js").read_text(encoding="utf-8")
    assert "export function pageShell" in src
    assert "export function workspaceHtml" in src
    assert "export function sectionNav" in src
    assert "export function sectionTabs" in src
    assert "export function foldCard" in src
    assert not re.search(r"from\s+['\"]\.\./views/", src)


def test_alignment_workbench_wires_requirements_and_enablers():
    """目标与承接：上游要求可登记，四路使能按后端下发状态渲染。"""
    src = (JS_ROOT / "views" / "alignment.js").read_text(encoding="utf-8")
    assert "客户 / 市场要求" in src
    assert 'data-act="alignment.newRequirement"' in src
    assert 'data-act="alignment.submitRequirement"' in src
    assert "enablerCard" in src
    assert "metric_labels" in src, "四路指标标签必须用后端下发"
    assert "四路就绪" in src
    assert "pageShell" in src, "目标与承接必须走统一页面外壳"


def test_workbench_exposes_three_production_entries():
    """工作台只回答从哪开始：流程框架 / 一条流程 / 一个项目。"""
    src = (JS_ROOT / "views" / "workbench.js").read_text(encoding="utf-8")
    for label in ("流程框架", "一条流程", "一个项目", "待我处理", "最近打开"):
        assert label in src, f"工作台缺少「{label}」"
    assert 'data-act="workbench.newNode"' in src
    assert 'data-act="workbench.newProcess"' in src
    assert 'data-act="workbench.newActivity"' in src
    assert 'data-act="workbench.openProcess"' in src
    assert 'data-act="workbench.newProject"' in src
    assert "L4 活动" in src, "工作台没有 L4 活动新建入口"
    assert "frameworkMapHtml" not in src, "工作台不应再铺体系图"


def test_process_list_is_production_table():
    """流程清单只列 L3，提供搜索、缺 Owner 过滤和三个去向。"""
    src = (JS_ROOT / "views" / "processes.js").read_text(encoding="utf-8")
    assert "已纳入目录的 L3 流程" in src
    assert 'data-act="processes.search"' in src
    assert 'data-act="processes.only"' in src
    assert 'data-act="processes.open"' in src
    assert 'data-act="processes.design"' in src
    assert 'data-act="processes.newActivity"' in src
    assert 'data-act="processes.project"' in src


def test_default_view_is_workbench():
    """未指定 hash/路径时固定进生产工作台；体系图/驾驶舱不再抢默认落地。"""
    router_src = (JS_ROOT / "core" / "router.js").read_text(encoding="utf-8")
    assert "export function explicitView()" in router_src

    auth_src = (JS_ROOT / "core" / "auth.js").read_text(encoding="utf-8")
    assert "const explicit = explicitView()" in auth_src
    assert "go('workbench'" in auth_src
    assert "skipOrigin: true" in auth_src
    assert "pilot_ready_count" not in auth_src


def test_navigation_origin_and_mainline_exist():
    """跨页跳转要有来源栈与返回来源；任意页面都能回固定主线。"""
    router_src = (JS_ROOT / "core" / "router.js").read_text(encoding="utf-8")
    assert "export function goBackToOrigin()" in router_src
    assert "navTrail" in router_src

    main_src = (JS_ROOT / "main.js").read_text(encoding="utf-8")
    assert "shell.backToOrigin" in main_src
    assert "shell.mainline" in main_src

    html = (PROJECT_ROOT / "web" / "index.html").read_text(encoding="utf-8")
    assert 'id="originBar"' in html
    assert 'data-act="shell.mainline"' in html


def test_help_center_and_page_help_button():
    """统一帮助中心：顶栏 ? 深链本页；catalog 覆盖全部业务视图标题键。"""
    html = (PROJECT_ROOT / "web" / "index.html").read_text(encoding="utf-8")
    assert 'id="pageHelpBtn"' in html
    assert 'data-act="shell.pageHelp"' in html

    main_src = (JS_ROOT / "main.js").read_text(encoding="utf-8")
    assert "shell.pageHelp" in main_src
    assert "openPageHelp" in main_src
    assert "register('help'" in main_src

    catalog = (JS_ROOT / "help" / "catalog.js").read_text(encoding="utf-8")
    assert "HELP_GROUPS" in catalog
    assert "PAGE_TOPIC" in catalog
    assert "glossary" in catalog
    for key in (
        "workbench",
        "alignment",
        "processes",
        "start",
        "orgs",
        "map",
        "authorization",
        "strategy",
        "traceability",
        "projects",
        "workflow",
        "pilot",
        "designer",
        "execution",
        "asset",
        "dashboard",
        "monitor",
        "toolbox",
        "deliverables",
        "data",
        "pcf",
        "bpmn",
        "cbok",
        "train",
        "process_card",
        "sketches",
    ):
        assert f"{key}:" in catalog or f"'{key}'" in catalog or f'"{key}"' in catalog, (
            f"PAGE_TOPIC 缺少视图 {key}"
        )
    # 内容树必须含入门与术语，避免又拆成并列产品文
    assert "intro" in catalog and "positioning" in catalog and "boundaries" in catalog
    assert "principles" in catalog and "scenario-publish-run" in catalog


def test_start_page_counts_framework_boundary_only():
    """开始页只数流程框架边界，不再铺九阶段，也不确认首次上线。"""
    src = (JS_ROOT / "views" / "start.js").read_text(encoding="utf-8")
    assert 'data-act="start.evidence"' in src
    assert "item.view" in src
    assert "next_hint" in src
    assert "start-points" in src
    assert "start-kicker" in src
    assert "start.guidedPcf" in src
    assert "start.openBoundary" not in src
    assert "start.openCoverage" not in src
    assert "框架边界" in src
    assert "start.selectStage" not in src
    assert "tl-step" not in src
    assert "首次上线" not in src
    assert "九个阶段" not in src
    assert "Q1 要什么" not in src
    assert "地图层" not in src
    assert "activeQ" not in src
    assert 'data-view="asset"' in src, "开始使用页缺少流程资产工作台入口"


def test_process_analysis_keeps_six_records():
    """流程分析只列六项已有记录，不把驾驶舱总览当成分析。"""
    cockpit = (JS_ROOT / "core" / "cockpit.js").read_text(encoding="utf-8")
    monitor = (JS_ROOT / "views" / "monitor.js").read_text(encoding="utf-8")
    cbok = (JS_ROOT / "views" / "cbok.js").read_text(encoding="utf-8")
    start = (JS_ROOT / "views" / "start.js").read_text(encoding="utf-8")
    assert "{ key: 'analysis', label: '流程分析'" in cockpit
    for label in ("现状拆解", "瓶颈识别", "根因分析", "价值流分析", "规则与上下文", "绩效基线"):
        assert label in monitor
    assert "lifecycleHtml" in start
    # 生命周期跳转由后端目录唯一维护，行为由test_lifecycle及浏览器专项验证。
    assert "tab=analysis" in cbok
    assert "打开运营驾驶舱" not in cbok.split("id: 'analysis'")[1].split("id: 'design'")[0]


def test_pilot_page_evidence_jumps_like_start():
    """十层按本流程关门，数字仍要能打开对应记录。"""
    src = (JS_ROOT / "views" / "pilot.js").read_text(encoding="utf-8")
    assert 'data-act="pilot.evidence"' in src
    assert "item.view" in src
    assert "这条会不会跑" in src
    assert "pilot.openRpa" in src
    assert "pilot.openTraining" in src
    assert "pilot.openMining" in src
    assert "pilot.openEvent" in src
    assert "pilot.openCase" in src
    assert "pilot.openTech" in src
    assert "本流程" in src


def test_nav_follows_what_each_page_writes():
    """侧栏按页面真正读写的数分组，不按菜单标题。"""
    html = (WEB_ROOT / "index.html").read_text(encoding="utf-8")
    assert "专家模式" not in html
    assert "expert-only" not in html
    views = re.findall(r'<a[^>]*data-view="([^"]+)"', html)
    assert views == [
        "workbench",
        "alignment",
        "map",
        "processes",
        "projects",
        "monitor",
        "execution",
        "authorization",
        "orgs",
        "responsibility",
        "handbook",
        "strategy",
        "traceability",
        "deliverables",
        "asset",
        "designer",
        "data",
        "help",
    ]
    for group in ("生产主线", "运营与治理", "更多"):
        assert group in html, f"侧栏缺少生产分组 {group}"
    assert "把公司流程体系立起来" not in html
    assert "把一条流程建好" not in html
    assert "能力地图" not in html
    assert "capability" not in views


def test_start_page_has_enterprise_framework_map():
    """首页必须是企业管理体系图谱，不是并列功能入口。"""
    src = (JS_ROOT / "views" / "start.js").read_text(encoding="utf-8")
    for layer in (
        "价值与目标",
        "流程架构",
        "流程资产",
        "作业与执行",
        "度量与反馈",
        "治理与支持",
    ):
        assert layer in src, f"首页体系图缺少 {layer}"
    assert "frameworkMapHtml" in src
    assert 'data-act="start.go"' in src
    assert "度量回到目标与资产" in src
    assert "客户 / 市场价值" in src


def test_workload_page_consumes_boundary_note():
    """标准工时边界由后端下发，前端不能自己维护一份政策文案。"""
    monitor_src = (JS_ROOT / "views" / "monitor.js").read_text(encoding="utf-8")
    assert "boundary_note" in monitor_src


def test_select_does_not_act_on_click():
    """原生下拉打开时会先触发 click；在 click 上重渲染会让下拉一闪而过。"""
    ui_src = (JS_ROOT / "core" / "ui.js").read_text(encoding="utf-8")
    assert "if (type === 'click')" in ui_src
    assert "tag === 'SELECT'" in ui_src


def test_knowledge_view_wires_pagination():
    """知识库标题写「N 条」，就必须把 page 传下去并提供翻页入口。

    回归背景：page_size 固定 50 且不传 page，第 51 条以后永远看不到。
    分页组件在合并后移到了 views/shared/knowledge_resources.js。
    """
    src = (JS_ROOT / "views" / "knowledge.js").read_text(encoding="utf-8")
    shared = (JS_ROOT / "views" / "shared" / "knowledge_resources.js").read_text(encoding="utf-8")
    assert "'page=' +" in shared, "资源查询没有把 page 传给后端"
    assert "上一页" in shared and "下一页" in shared, "资源区块没有渲染翻页按钮"
    assert "setKPage" in src, "knowledge.js 没有翻页动作"


def test_knowledge_resources_are_merged_into_toolbox():
    """知识库已并入工具箱：资源卡片、管理侧栏和 ①/② 手风琴都要在 toolbox 里出现。"""
    toolbox = (JS_ROOT / "views" / "toolbox.js").read_text(encoding="utf-8")
    assert "resourceCard" in toolbox, "工具箱没有复用知识资源卡片"
    assert "resourceManagerCards" in toolbox, "工具箱没有保留知识管理侧栏"
    assert 'data-act="toolbox.section"' in toolbox, "工具箱没有 ①/② 手风琴"
    assert 'data-section="resources"' in toolbox, "工具箱没有「全部资源」区块"
    assert "knowledge.setType" in toolbox, "工具箱没有复用资源类型筛选"


def test_actions_registry_is_a_leaf():
    """actions.js 不能 import 视图，否则视图↔注册表会成环。"""
    src = (JS_ROOT / "core" / "actions.js").read_text(encoding="utf-8")
    assert "registerActions" in src and "actionKeys" in src
    assert not re.search(r"from\s+['\"]\.\./views/", src), "actions.js 不得 import 视图"
    assert not re.search(r"from\s+['\"]\./views/", src), "actions.js 不得 import 视图"


def test_ui_delegation_covers_multiple_event_types():
    """只监听 click 会漏掉筛选器的 change/input 和表单 submit。"""
    src = (JS_ROOT / "core" / "ui.js").read_text(encoding="utf-8")
    for event in ("click", "change", "input", "submit", "keydown"):
        assert f"'{event}'" in src, f"委托根缺少 {event} 事件"
    assert "data-act" in src and "export function on(" in src
    assert "confirmDialog" in src and "promptDialog" in src


def test_data_act_is_only_on_interactive_elements():
    """data-act 不允许挂在 div/span 上，否则键盘不可用。"""
    bad = []
    for module in _modules():
        src = module.read_text(encoding="utf-8")
        for match in re.finditer(r"<(div|span)\b[^>]*\bdata-act=", src):
            bad.append(f"{module.name}: {match.group(0)[:80]}")
    assert not bad, "data-act 只能挂在 button/a 上：\n" + "\n".join(bad)


def test_data_act_keys_are_namespaced():
    keys = set()
    for module in (JS_ROOT / "views").rglob("*.js"):
        src = module.read_text(encoding="utf-8")
        keys |= set(re.findall(r'data-act="([^"]+)"', src))
    pattern = re.compile(r"^[a-z][a-z0-9_]*\.[A-Za-z][A-Za-z0-9_]*$")
    # 跳过模板拼接片段（如 data-act="` + act + `"），只校验字面量键
    invalid = sorted(
        key
        for key in keys
        if not pattern.match(key) and "${" not in key and "`" not in key and " + " not in key
    )
    assert not invalid, f"data-act 键必须带视图前缀：{invalid}"


def test_native_dialogs_do_not_grow():
    """Phase 1A 不改存量视图；用基线数量防止新代码继续引入原生弹窗。"""
    hits = []
    for module in (JS_ROOT / "views").rglob("*.js"):
        src = module.read_text(encoding="utf-8")
        hits.extend(re.findall(r"\b(confirm|prompt|alert)\(", src))
    assert len(hits) == 0, f"视图内仍有原生 confirm/prompt/alert：{len(hits)} 处"


INLINE_HANDLER_RE = re.compile(
    r"\bon(click|change|input|submit|keydown|keyup|blur|focus|toggle)\s*=\s*[\"']"
)


def test_no_inline_event_handlers():
    """行为必须写在 JS 里；模板只允许 data-act。"""
    bad = []
    modules = list(JS_ROOT.rglob("*.js")) + [WEB_ROOT / "index.html"]
    for module in modules:
        for line_no, line in enumerate(module.read_text(encoding="utf-8").splitlines(), 1):
            if INLINE_HANDLER_RE.search(line):
                bad.append(f"{module.relative_to(WEB_ROOT)}:{line_no}")
    assert not bad, "仍有内联事件处理器：\n" + "\n".join(bad)


def test_views_do_not_import_other_views():
    """视图之间只允许 import views/shared/ 或 core/，不允许直接 import 另一个视图。"""
    bad = []
    for module in sorted((JS_ROOT / "views").glob("*.js")):
        src = module.read_text(encoding="utf-8")
        for target in re.findall(r"from\s+['\"]\./([^'\"]+)['\"]", src):
            if target.startswith("shared/") or "/" in target:
                continue
            if target.endswith(".js"):
                bad.append(f"{module.name} -> {target}")
    assert not bad, "视图之间仍有直接 import：\n" + "\n".join(bad)


def test_view_action_keys_are_namespaced_and_unique():
    action_re = re.compile(r"export\s+const\s+actions\s*=\s*\{(.*?)\};", re.S)
    key_re = re.compile(r"['\"]([^'\"]+)['\"]\s*:")
    owners: dict[str, str] = {}
    name_re = re.compile(r"^[a-z][a-z0-9]*\.[A-Za-z][A-Za-z0-9_]*$")
    for module in sorted((JS_ROOT / "views").glob("*.js")):
        match = action_re.search(module.read_text(encoding="utf-8"))
        if not match:
            continue
        for key in key_re.findall(match.group(1)):
            assert name_re.match(key), f"{module.name} 的 action 未带视图前缀：{key}"
            assert key not in owners, f"action 重名：{key}（{owners[key]} / {module.name}）"
            owners[key] = module.name


def test_window_surface_is_minimal():
    src = (JS_ROOT / "main.js").read_text(encoding="utf-8")
    match = re.search(r"Object\.assign\(window,\s*\{([^}]*)\}", src)
    assert match, "main.js 缺少 window 操作面声明"
    surface = match.group(1)
    names = {part.strip() for part in surface.split(",") if part.strip()}
    assert names == {"go", "closeModal", "state", "actions"}, (
        f"window 对外操作面应收窄为 go / closeModal / state / actions，当前：{sorted(names)}"
    )
    assert "registerActions(" in src, "main.js 没有注册视图 actions"


def test_core_does_not_import_views():
    bad = []
    for module in sorted((JS_ROOT / "core").rglob("*.js")):
        src = module.read_text(encoding="utf-8")
        if re.search(r"from\s+['\"]\.\./views/", src):
            bad.append(module.name)
    assert not bad, f"core 反向 import 视图：{bad}"


def test_js_block_comments_are_balanced():
    """块注释必须闭合，且不允许出现游离的 `* ... */` 行。

    回归背景：拆 `designer.js` 时把注释开头搬进了 `designer/xml.js`、结尾留在原地，
    浏览器报 `Unexpected token '*'`；这种错误 Python 测试若不扫源码就完全看不见。
    """
    bad = []
    for module in _modules():
        in_block = False
        for line_no, line in enumerate(module.read_text(encoding="utf-8").splitlines(), 1):
            if not in_block and re.match(r"^\s*\*", line):
                bad.append(f"{module.relative_to(JS_ROOT)}:{line_no} 游离的注释行")
            cursor = 0
            while cursor < len(line):
                if in_block:
                    end = line.find("*/", cursor)
                    if end < 0:
                        break
                    in_block = False
                    cursor = end + 2
                else:
                    start = line.find("/*", cursor)
                    if start < 0:
                        break
                    in_block = True
                    cursor = start + 2
        if in_block:
            bad.append(f"{module.relative_to(JS_ROOT)} 文件结束时仍有未闭合的块注释")
    assert not bad, "JS 注释结构异常：\n" + "\n".join(bad)


def test_designer_xml_module_is_pure():
    """BPMN XML 手术必须保持纯函数，方便单测与复用。"""
    xml_src = (JS_ROOT / "views" / "designer" / "xml.js").read_text(encoding="utf-8")
    for forbidden in ("fetch(", "state.", "toast(", "document.", "openModal(", "closeModal("):
        assert forbidden not in xml_src, f"designer/xml.js 不应依赖 {forbidden}"
    for symbol in (
        "appendBpmnLane",
        "restoreLanes",
        "ensureFlowRefs",
        "orthogonalizePath",
        "layoutHorizontalSwimlanes",
    ):
        assert f"function {symbol}(" in xml_src, f"designer/xml.js 缺少 {symbol}"


def test_designer_shell_is_thin_and_wires_submodules():
    """designer.js 只做薄壳；实现全部在 ./designer/ 里，且由 index 统一组装。"""
    shell = (JS_ROOT / "views" / "designer.js").read_text(encoding="utf-8")
    assert "from './designer/index.js'" in shell, "designer.js 没有委托给 designer/index.js"
    assert "function paintDesigner(" not in shell, "designer.js 仍有页面渲染逻辑"

    index_src = (JS_ROOT / "views" / "designer" / "index.js").read_text(encoding="utf-8")
    assert "export function renderDesigner(" in index_src
    assert "export const actions" in index_src
    for factory in (
        "createCanvas",
        "createPanels",
        "createAssignment",
        "createLint",
        "createVersions",
        "createTransfer",
        "createChanges",
        "createRaci",
    ):
        assert f"{factory}(ctx)" in index_src, f"index.js 没有组装 {factory}"
    for hook in (
        "renderSelection",
        "runLint",
        "renderBpmnAssignment",
        "hydrateBpmnNodeExtras",
        "saveNow",
        "closeSidebar",
    ):
        assert hook in index_src, f"ctx 没有注入 {hook}"


def test_designer_module_sizes_are_bounded():
    """拆分不是把一个大文件摊成九个，单个模块必须有内聚上限。"""
    subdir = JS_ROOT / "views" / "designer"
    oversized = []
    for module in sorted(subdir.glob("*.js")):
        lines = len(module.read_text(encoding="utf-8").splitlines())
        limit = 760 if module.name == "panels.js" else 700
        if lines > limit:
            oversized.append(f"{module.name}: {lines} 行（上限 {limit}）")
    assert not oversized, "designer 子模块超过行数上限，应继续按职责拆分：\n" + "\n".join(oversized)

    shell_lines = len((JS_ROOT / "views" / "designer.js").read_text(encoding="utf-8").splitlines())
    assert shell_lines <= 30, f"designer.js 应保持薄壳，当前 {shell_lines} 行"


def test_designer_submodules_do_not_import_each_other():
    """子模块只通过 ctx 协作；互相 import 会重新长成一张网。

    xml.js / flow-match.js（纯函数）和 providers.js（bpmn-js 扩展点）不持有状态，可以共享；
    其余模块一律不得互相 import。
    """
    subdir = JS_ROOT / "views" / "designer"
    forbidden = {
        "canvas.js",
        "panels.js",
        "assignment.js",
        "lint.js",
        "versions.js",
        "transfer.js",
        "changes.js",
        "raci.js",
        "index.js",
    }
    bad = []
    for module in sorted(subdir.glob("*.js")):
        if module.name == "index.js":
            continue
        for target in IMPORT_RE.findall(module.read_text(encoding="utf-8")):
            if target.startswith(".") and Path(target).name in forbidden:
                bad.append(f"{module.name} -> {target}")
    assert not bad, "designer 子模块不得互相 import：\n" + "\n".join(bad)


def test_view_exports_do_not_collide():
    """视图导出的函数会被 Object.assign(window, ...) 合并；重名会静默覆盖。

    真实事故：pcf.js 和 map.js 都导出 togglePcfNode，后者覆盖前者，
    向导里的 checkbox 因此点了没反应。这里提前拦住同类问题。
    """
    owners: dict[str, str] = {}
    export_re = re.compile(r"export\s*\{([^}]*)\}", re.S)
    for module in sorted((JS_ROOT / "views").glob("*.js")):
        for match in export_re.finditer(module.read_text(encoding="utf-8")):
            for raw in match.group(1).split(","):
                name = raw.strip().split(" as ")[-1].strip()
                if not name:
                    continue
                assert name not in owners, (
                    f"{name} 同时由 {owners[name]} 和 {module.name} 导出；"
                    "main.js 会把它们挂到 window，后者会覆盖前者"
                )
                owners[name] = module.name


def test_every_view_module_exports_a_renderer():
    renderers = {
        "dashboard.js": "renderDashboard",
        "workbench.js": "renderWorkbench",
        "alignment.js": "renderAlignment",
        "processes.js": "renderProcesses",
        "start.js": "renderStart",
        "strategy.js": "renderStrategy",
        "map.js": "renderMap",
        "process_card.js": "renderProcessCard",
        "authorization.js": "renderAuthorization",
        "pilot.js": "renderPilot",
        "pcf.js": "renderPcf",
        "bpmn.js": "renderBpmn",
        "cbok.js": "renderCbok",
        "train.js": "renderTrain",
        "workflow.js": "renderWorkflow",
        "projects.js": "renderProjects",
        "toolbox.js": "renderToolbox",
        "designer.js": "renderDesigner",
        "monitor.js": "renderMonitor",
        "data.js": "renderData",
        "knowledge.js": "renderKnowledge",
        "execution.js": "renderExecution",
        "deliverables.js": "renderDeliverables",
        "orgs.js": "renderOrgs",
        "sketches.js": "renderSketches",
    }
    for filename, symbol in renderers.items():
        src = (JS_ROOT / "views" / filename).read_text(encoding="utf-8")
        if filename == "designer.js":
            # designer 是薄壳，实现与导出都在 ./designer/index.js
            assert "from './designer/index.js'" in src, "designer.js 没有委托给子模块"
            index_src = (JS_ROOT / "views" / "designer" / "index.js").read_text(encoding="utf-8")
            assert re.search(r"\bexport function renderDesigner\b", index_src), (
                "designer/index.js 没有导出 renderDesigner"
            )
            continue
        assert re.search(rf"\bconst {symbol}\b", src), f"{filename} 缺少 {symbol}"
        assert re.search(rf"export \{{[^}}]*\b{symbol}\b", src), f"{filename} 没有导出 {symbol}"


def test_stylesheets_exist_and_are_referenced():
    html = (WEB_ROOT / "index.html").read_text(encoding="utf-8")
    for name in ("base.css", "components.css", "views.css"):
        assert (WEB_ROOT / "css" / name).exists(), f"缺少 {name}"
        assert f"/static/css/{name}" in html, f"index.html 没有引用 {name}"
    # 不能再引用拆分前的旧文件
    assert "/static/styles.css" not in html
    assert "/static/app.js" not in html
    assert "/static/views.js" not in html


def test_metric_help_keys_are_registered():
    """视图里引用的指标口径 key 必须在 core/metrics.js 注册，否则提示会静默消失。"""
    metrics_src = (JS_ROOT / "core" / "metrics.js").read_text(encoding="utf-8")
    registered = set(re.findall(r"^  ([a-z_]+):\s*\{", metrics_src, re.MULTILINE))
    used: set[str] = set()
    for module in (JS_ROOT / "views").rglob("*.js"):
        used |= set(re.findall(r"metricHelp\('([a-z_]+)'", module.read_text(encoding="utf-8")))
    missing = sorted(used - registered)
    assert not missing, f"以下指标未在 metrics.js 注册：{missing}"


def test_components_have_no_hardcoded_colors():
    """颜色只能出现在主题令牌层；组件和视图一律用 var(--token)。"""
    hex_re = re.compile(r"#[0-9a-fA-F]{3,8}\b")
    for name in ("components.css", "views.css"):
        src = (WEB_ROOT / "css" / name).read_text(encoding="utf-8")
        colors = hex_re.findall(src)
        assert not colors, f"{name} 仍存在硬编码颜色：{sorted(set(colors))[:8]}"

    base = (WEB_ROOT / "css" / "base.css").read_text(encoding="utf-8")
    assert '[data-theme="slate"]' in base, "base.css 缺少主题覆盖示例"
    assert "--brand:" in base and "--panel:" in base, "base.css 缺少基础主题令牌"


def test_workflow_claim_form_uses_backend_labels_and_root_gate():
    """证据类型由后端下发；根因门证据必须显式绑定条件，不能只靠自由文本。"""
    src = (JS_ROOT / "views" / "workflow.js").read_text(encoding="utf-8")
    assert "evidence_type_labels" in src, "证据类型没有使用后端下发的标签"
    assert '<select id="ecType">' in src, "证据类型不是受控下拉框"
    assert "ecRootGate" in src and "gate_condition_id" in src, "证据登记没有绑定根因门条件"
    assert "evidence_type_label" in src, "主张列表没有展示后端证据类型标签"
