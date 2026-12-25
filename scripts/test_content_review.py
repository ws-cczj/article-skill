import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from content_review import prepare, record, check, reviewed_build
from paper_artifacts import save_json, read_json
from review_claims import seed


class ContentReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for folder in ('draft', 'source', 'review'):
            (self.root / folder).mkdir()
        (self.root / 'source/paper.pdf').write_bytes(b'synthetic source')
        self.data = {'title_zh': '合成测试', 'background': ['背景'],
                     'methods': [], 'conclusions': [{'heading': '结果', 'paragraphs': ['正文'],
                       'figures': [{'number': 1, 'caption': '实际图注'}]}],
                     'innovations': ['贡献'], 'citation': '合成引用'}
        save_json(self.root / 'draft/report.json', self.data)
        self.notes = 'review/content-review.md'
        (self.root / self.notes).write_text('合成测试的复核记录', encoding='utf-8')

    def approve(self):
        prepare(self.root)
        claims = seed(self.data)
        for row in claims['claims']:
            row.update(status='verified', source='合成源第1页', evidence='测试证据',
                       judgment='测试判断', prior_work='测试基线', increment='测试增量', value='测试价值')
        for row in claims['sections']:
            row.update(status='verified', question='合成研究问题', takeaway='合成认识',
                       evidence_use='合成证据支持比较', coherence_review='合成段落回答问题')
        save_json(self.root / 'review/content-claims.json', claims)
        record(self.root, self.notes)

    def test_export_includes_prose_and_captions(self):
        text = prepare(self.root).read_text(encoding='utf-8')
        for value in ['正文', '图1 实际图注', '贡献', '合成引用']:
            self.assertIn(value, text)

    def test_build_without_review_never_calls_builder(self):
        with patch('paper_artifacts.build') as builder:
            with self.assertRaises(OSError):
                reviewed_build(self.root)
            builder.assert_not_called()

    def test_matching_review_calls_existing_builder(self):
        figures = []
        for i in range(5):
            name = f'source/figure{i}.png'
            (self.root/name).write_bytes(f'synthetic figure {i}'.encode())
            figures.append(dict(number=i+1, caption='实际图注', image=name))
        self.data['conclusions'][0]['figures'] = figures
        save_json(self.root/'draft/report.json', self.data)
        self.approve()
        with patch('paper_artifacts.build', return_value='output') as builder:
            self.assertEqual(reviewed_build(self.root), 'output')
            builder.assert_called_once_with(self.root, 'draft/report.json')

    def test_repeated_images_do_not_satisfy_minimum(self):
        from content_review import check_conclusion_figures
        (self.root/'source/same.png').write_bytes(b'same image')
        self.data['conclusions'][0]['figures'] = [{'image':'source/same.png'}] * 5
        with self.assertRaisesRegex(ValueError, '至少5张'):
            check_conclusion_figures(self.root, self.data)

    def test_split_panels_count_once_across_sections(self):
        from content_review import check_conclusion_figures
        figures = []
        for i, source in enumerate(['Fig. 2', 'Fig. 3', 'Fig. 4', 'Fig. 5a–d',
                                    'Figure 5e–h', 'Supplementary Fig. 3']):
            name = f'source/crop{i}.png'
            (self.root / name).write_bytes(f'crop {i}'.encode())
            figures.append(dict(image=name, source_figure=source))
        self.data['conclusions'] = [{'figures': figures[:4]}, {'figures': figures[4:5]}]
        with self.assertRaisesRegex(ValueError, '至少5张'):
            check_conclusion_figures(self.root, self.data)
        figures[3]['source_figure'] = figures[4]['source_figure'] = 'Fig. 5'
        with self.assertRaisesRegex(ValueError, '至少5张'):
            check_conclusion_figures(self.root, self.data)
        self.data['conclusions'][1]['figures'].append(figures[5])
        check_conclusion_figures(self.root, self.data)
        figures[5]['image'] = figures[0]['image']
        with self.assertRaisesRegex(ValueError, '至少5张'):
            check_conclusion_figures(self.root, self.data)

    def test_changed_dependencies_block_build(self):
        for name in ('draft/report.json', 'source/paper.pdf', self.notes, 'review/content-draft.md', 'review/content-claims.json'):
            with self.subTest(name=name):
                self.approve()
                path = self.root / name
                original = path.read_bytes()
                path.write_bytes(original + b' ')
                with patch('paper_artifacts.build') as builder:
                    with self.assertRaises(ValueError):
                        reviewed_build(self.root)
                    builder.assert_not_called()
                path.write_bytes(original)

    def test_change_after_prepare_requires_fresh_review(self):
        prepare(self.root)
        self.data['title_zh'] = '不同的标题'
        save_json(self.root / 'draft/report.json', self.data)
        with self.assertRaises(ValueError):
            record(self.root, self.notes)

    def test_reprepare_clears_approval_and_empty_notes_rejected(self):
        self.approve()
        prepare(self.root)
        with self.assertRaises(OSError):
            check(self.root)
        (self.root / self.notes).write_text(' ', encoding='utf-8')
        with self.assertRaises(ValueError):
            record(self.root, self.notes)

    def test_correct_review_sentence_cannot_hide_wrong_draft(self):
        self.approve()
        claims = read_json(self.root / 'review/content-claims.json')
        claims['claims'][0]['quote'] = '审查者另外写了一句正确的话'
        save_json(self.root / 'review/content-claims.json', claims)
        with self.assertRaisesRegex(ValueError, 'differs from actual draft'):
            record(self.root, self.notes)

    def test_pending_claims_cannot_be_approved(self):
        prepare(self.root)
        with self.assertRaisesRegex(ValueError, 'Unresolved claim'):
            record(self.root, self.notes)


if __name__ == '__main__':
    unittest.main()
