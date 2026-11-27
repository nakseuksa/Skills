from pathlib import Path
import re
import shutil
import tempfile
import unittest

from scripts import check_citations as check


class ValidatorTests(unittest.TestCase):
    def test_budgeted_routes_and_real_citations(self):
        errors, loads, citations = check.validate(check.ROOT)
        self.assertEqual(errors, [])
        self.assertEqual(set(loads), set(check.STAGE_KIB))
        self.assertGreater(citations, 0)

    def test_items_come_from_source_not_numeric_ranges(self):
        text = '## 23.7 忠告\n[1] yes\n[3] yes\n## 24.1 概述\n[2] no\n## 25.10 练习\n19. yes'
        self.assertEqual(check.sections(text), {'23.7', '23.7[1]', '23.7[3]', '24.1', '25.10', '25.10[19]'})

    def test_anchors_require_real_headings_not_mentions(self):
        text = '# Title\nmentions #foo\n```\n# fake\n```\n<!-- <a id="bad"></a> -->\n<a id="bar"></a>\n## B\nvalue\n## C\n'
        anchors = check.anchor_sections(text)
        self.assertEqual(set(anchors), {'title', 'bar', 'b', 'c'})
        self.assertEqual(anchors['bar'], len('## B\nvalue\n'))

    def test_negative_validation_in_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in (*check.REQUIRED, check.SOURCE):
                dest = root / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(check.ROOT / name, dest)
            lenses = root / 'references/30-reverse-lenses.md'
            lenses.write_text(
                lenses.read_text(encoding='utf-8').replace('id="RL1-RL5"', 'id="moved"') + '\n' + '大' * 9000,
                encoding='utf-8',
            )
            skill = root / 'SKILL.md'
            skill.write_text(
                skill.read_text(encoding='utf-8') + '\n[broken](./not-there) §23.7[999] P99 RL99\n',
                encoding='utf-8',
            )
            role_doc = root / 'references/20-role-anatomy.md'
            role_doc.write_text(role_doc.read_text(encoding='utf-8') + '\n违反契约（L3）。\n', encoding='utf-8')
            errors = '\n'.join(check.validate(root)[0])
            for msg in (
                '找不到标题或锚点',
                '无效本地路径',
                '无原文条目',
                '未定义的原语编号 P99',
                '未定义的透镜编号 RL99',
                '悬空未定义的编号 L3',
                'S3: 路由为空或加载体积超预算',
            ):
                self.assertIn(msg, errors)
            lenses.unlink()
            self.assertIn('缺少必要文件', check.validate(root)[0][0])

    def test_slim_distribution_validates_with_section_index_without_part4(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in (*check.REQUIRED, check.INDEX):
                dest = root / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(check.ROOT / name, dest)
            errors, loads, citations = check.validate(root)
            self.assertEqual(errors, [])
            self.assertEqual(set(loads), set(check.STAGE_KIB))
            self.assertGreater(citations, 0)

    def test_example_evidence_locations_exist_in_fixtures(self):
        for example in (check.ROOT / 'examples').glob('*.md'):
            text = example.read_text(encoding='utf-8')
            root = check.ROOT / re.search(r'`(examples/fixtures/(?:java|ts))`', text)[1]
            citations = re.findall(r'`([\w./-]+\.(?:java|ts)):L(\d+)(?:-L(\d+))?`', text)
            self.assertTrue(citations, example.name)
            for path, first, last in citations:
                with self.subTest(example=example.name, path=path, first=first):
                    self.assertLessEqual(1, int(first))
                    self.assertLessEqual(int(first), int(last or first))
                    self.assertLessEqual(
                        int(last or first),
                        len((root / path).read_text(encoding='utf-8').splitlines()),
                    )
