"""蓝图状态校验器单测：覆盖空模板、合法进度、编号跳号/删除、推翻缺原因及第 0 节统计失配。"""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from validate_blueprint import validate_blueprint


class BlueprintValidatorTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.template = (ROOT / 'resources/blueprint-template.md').read_text(encoding='utf-8')

    def write_bp(self, text: str) -> Path:
        p = self.tmp / 'ood-blueprint-v2.md'
        p.write_text(text, encoding='utf-8')
        return p

    def test_blank_template_passes(self):
        self.assertEqual(validate_blueprint(ROOT / 'resources/blueprint-template.md'), [])

    def test_populated_valid_blueprint_and_java21(self):
        text = (
            self.template
            .replace('language: null', 'language: java21')
            .replace('entry: null', 'entry: refactor')
            .replace('tier: null', 'tier: standard')
            .replace('current_activity: T', 'current_activity: A3')
            .replace('return_to: null', 'return_to: {activity: A4, component: ordering}')
            .replace('updated: null', 'updated: 2026-11-27')
            .replace(
                '有效决策：0；待验证假设：0；未决问题：0；已推翻决策：0。',
                '有效决策：1；待验证假设：1；未决问题：0；已推翻决策：1。'
            )
            .replace(
                '| 编号 | 活动 / 焦点 | 已确认决策 | 理由 / 证据 / 出处 | 否决的备选 | 状态 | 推翻原因、触发活动 / 后继 |\n|---|---|---|---|---|---|---|',
                '| 编号 | 活动 / 焦点 | 已确认决策 | 理由 / 证据 / 出处 | 否决的备选 | 状态 | 推翻原因、触发活动 / 后继 |\n'
                '|---|---|---|---|---|---|---|\n'
                '| D-001 | A2/ordering | 双边直接互调 | 初版简化 | 事件驱动 | 已推翻 | A4 发现并发竞态，后继 D-002 |\n'
                '| D-002 | A3/ordering | 引入预占状态机 | L9 `[§24.3.7.1]` | 合并单事务 | 有效 | - |'
            )
            .replace(
                '| 编号 | 活动 / 焦点 | 假设及依据 | 如何验证 / 若错的影响 | 状态 / 结论 |\n|---|---|---|---|---|',
                '| 编号 | 活动 / 焦点 | 假设及依据 | 如何验证 / 若错的影响 | 状态 / 结论 |\n'
                '|---|---|---|---|---|\n'
                '| A-001 | A3/ordering | 预占超时固定 15 分钟 | 问产品确认 | 待验证 |'
            )
            .replace(
                '| 编号 | 活动 / 焦点 | 问题 | 阻塞什么 | 状态 / 结论 |\n|---|---|---|---|---|',
                '| 编号 | 活动 / 焦点 | 问题 | 阻塞什么 | 状态 / 结论 |\n'
                '|---|---|---|---|---|\n'
                '| Q-001 | A3/ordering | 降级是否解绑管家 | 权益不变式 | 已关闭：解绑但保留历史记录 |'
            )
        )
        self.assertEqual(validate_blueprint(self.write_bp(text)), [])

    def test_counter_mismatch_and_skipped_id_detected(self):
        text = (
            self.template
            .replace('updated: null', 'updated: 2026-11-27')
            .replace(
                '| 编号 | 活动 / 焦点 | 已确认决策 | 理由 / 证据 / 出处 | 否决的备选 | 状态 | 推翻原因、触发活动 / 后继 |\n|---|---|---|---|---|---|---|',
                '| 编号 | 活动 / 焦点 | 已确认决策 | 理由 / 证据 / 出处 | 否决的备选 | 状态 | 推翻原因、触发活动 / 后继 |\n'
                '|---|---|---|---|---|---|---|\n'
                '| D-002 | A3/ordering | 跳号决策 | 依据 | 备选 | 已推翻 | - |'
            )
        )
        issues = validate_blueprint(self.write_bp(text))
        self.assertTrue(any("应连续不删行记为 'D-001'" in e for e in issues))
        self.assertTrue(any('状态为已推翻时' in e for e in issues))
        self.assertTrue(any('第 0 节统计与第 11–13 节不一致' in e for e in issues))


if __name__ == '__main__':
    unittest.main()
