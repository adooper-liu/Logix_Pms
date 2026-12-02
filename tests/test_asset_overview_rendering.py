"""Execute the actual overview renderer with synthetic, conflicting API results."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def render_overview(asset, gate5):
    if not shutil.which("node"):
        pytest.skip("Node is required for native ES module rendering tests")
    script = r"""
const fs = require('node:fs');
const vm = require('node:vm');
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
const src = fs.readFileSync('web/js/views/asset.js', 'utf8');
const renderer = src.slice(src.indexOf('function overviewHtml('), src.indexOf('function assetAside('));
const ctx = {
  esc: s => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'),
  foldCard: (title, body, options) => `<details${options.open ? ' open' : ''}><summary>${title}</summary>${body}</details>`,
  renderGate5: () => '<div data-gate5-probe>责任核对详情</div>',
  blockerHtml: b => `<div>${b.message}</div>`,
};
vm.createContext(ctx);
vm.runInContext(renderer, ctx);
process.stdout.write(ctx.overviewHtml(input.asset, {next_action: '经营任务', gates: []}, input.asset.blockers, true, input.gate5));
"""
    result = subprocess.run(
        ["node", "-e", script],
        cwd=ROOT,
        input=json.dumps({"asset": asset, "gate5": gate5}),
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=True,
    )
    return result.stdout


def asset_result(can_generate=True, blockers=None, next_action="核对资产指标口径"):
    return {
        "can_generate_draft": can_generate,
        "blockers": blockers or [],
        "next_action": next_action,
        "metrics": {},
    }


def test_asset_counts_offer_six_distinct_resolution_entries():
    html = render_overview(asset_result(), None)
    for kind in ("nodes", "mapping", "responsibility", "forms", "rules", "claims"):
        assert f'data-kind="{kind}"' in html
    assert html.count('data-act="asset.metric"') == 6


def test_gate5_block_does_not_override_asset_next_step_or_draft_eligibility():
    html = render_overview(
        asset_result(blockers=[{"message": "指标口径待核对"}]),
        {
            "status": "BLOCKED",
            "next_actions": ["先绑定某个责任账号"],
        },
    )
    primary = html.split("<details", 1)[0]
    assert "核对资产指标口径" in primary
    assert "1 项资产条件待核对" in primary
    assert "可以生成资产包草稿" in primary
    assert "先绑定某个责任账号" not in primary
    assert "data-gate5-probe" not in primary
    assert "责任核对详情" in html


def test_missing_gate5_does_not_break_asset_overview():
    html = render_overview(
        asset_result(False, [{"message": "模型未发布"}], "先发布资产依据模型"), None
    )
    assert "暂不能生成资产包" in html
    assert "先发布资产依据模型" in html
    assert "data-gate5-probe" not in html


def test_no_asset_blockers_is_not_replaced_by_gate5_blockers():
    html = render_overview(
        asset_result(next_action="生成资产包草稿"),
        {
            "status": "BLOCKED",
            "next_actions": ["先绑定责任账号"],
        },
    )
    primary = html.split("<details", 1)[0]
    assert "没有待核对的资产条件" in primary
    assert "生成资产包草稿" in primary
    assert "责任账号" not in primary
