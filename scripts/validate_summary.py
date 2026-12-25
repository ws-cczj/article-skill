"""Check report structure and image presence; never certify scientific content."""
from __future__ import annotations
import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

SECTION_NAMES = {
    'background': ('研究背景',),
    'methods': ('研究方法',),
    'conclusions': ('主要结论',),
    'innovations': ('创新点',),
    'citation': ('引用格式',),
}


def indirect_narration(text: str) -> bool:
    """Catch self-reference in the third person without blocking 本文研究 or 本文提出."""
    return bool(re.search(
        r'(?:这篇|该篇|本篇|该|这项)(?:综述|论文)|本综述|该研究表明|作者(?:在|采用|利用|认为|构建)'
        r'|(?:^|[。！？\n])\s*综述(?:还|把|将|中|从|通过|提出|指出|认为|总结|比较|分析|介绍|归纳|采用|梳理)',
        text))


def method_meta_narration(text: str) -> bool:
    """Reject process narration in methods, especially for review/perspective papers."""
    patterns = (
        r'本文\s*(?:属于|是|为)\s*(?:一篇)?(?:Perspective|perspective|综述|论文|文章)',
        r'本文\s*(?:不|未)\s*(?:创建|产生|分析|开展|进行).{0,24}(?:实验|数据)',
        r'本文\s*(?:围绕|依托|根据).{0,24}(?:组织|梳理|归纳|比较|回顾).{0,24}(?:证据|研究|文献)',
        r'(?:原文|文中)\s*(?:引用的|还通过|通过).{0,24}(?:实验|数据|证据|计算|样例|估算)',
        r'文中\s*(?:还)?\s*通过.{0,24}(?:计算|样例|参数|估算)',
    )
    return any(re.search(pattern, text, re.I) for pattern in patterns)


def reject_summary_tables(data):
    for section in ('methods', 'conclusions'):
        for item in data.get(section, []):
            if isinstance(item, dict) and 'table' in item:
                raise ValueError('成稿不使用表格，请将原表中的关键比较写成连续正文后移除 table 字段')


def parenthetical_figure_reference(text: str) -> bool:
    # Standalone citation parentheses; retain normal subpanel labels such as 图2(a).
    return bool(re.search(r'[（(]\s*(?:见\s*)?(?:图|Fig(?:ure)?\.?)\s*\d+[^。；;\n）)]*[）)]',text,re.I))


def bare_panel_descriptions(text: str) -> bool:
    """Catch label-only captions, not scientific completeness or all label styles."""
    parts=re.split(r'[（(][a-z]\d*[）)]',text,flags=re.I)
    return any(re.fullmatch(r'[\sA-Za-z0-9_+%°.,，。;；:：/–—−-]*',part) for part in parts[1:])

@dataclass
class Paragraph:
    text: str
    style: str = ''
    images: int = 0
    missing_images: int = 0
    in_table: bool = False

@dataclass
class Block:
    title: str
    paragraphs: list[Paragraph]


def heading_level(p: Paragraph) -> int | None:
    match = re.fullmatch(r'(?:Heading\s*|标题\s*)([1-9])', p.style, re.I)
    if match:
        return int(match[1])
    match = re.match(r'^(#{1,6})\s+', p.text)
    return len(match[1]) if match else None


def clean_heading(text: str) -> str:
    text = re.sub(r'^#{1,6}\s+', '', text).strip().strip('*').strip()
    text = re.sub(r'^(?:[一二三四五六七八九十]+[、.．]|\d+[、.．])\s*', '', text)
    return text.rstrip('：:').strip()


def section_key(p: Paragraph) -> str | None:
    # Match the entire heading, never a keyword occurring inside ordinary prose.
    title = clean_heading(p.text)
    return next((key for key, names in SECTION_NAMES.items() if title in names), None)


def figure_ids(text: str) -> set[str]:
    ids = set()
    for kind, number in re.findall(r'(图|表|Fig(?:ure)?\.?|Table)[\s№#]*(\d+(?:[-–.]\d+)*)', text, re.I):
        prefix = 'table' if kind.lower() in ('表', 'table') else 'figure'
        ids.add(f'{prefix}:{number.replace(chr(8211), "-")}')
    return ids


def caption_ids(p: Paragraph) -> set[str]:
    if p.style and p.style not in ('Caption','题注'):
        return set()
    if re.match(r'^\s*(?:图|Fig(?:ure)?\.?)\s*\d+(?:[-–.]\d+)*(?=\s|[:：])', p.text, re.I):
        # A caption may mention other figures later; count its leading ID only.
        match = re.match(r'^\s*((?:图|Fig(?:ure)?\.?)\s*\d+(?:[-–.]\d+)*)', p.text, re.I)
        return figure_ids(match[1])
    return set()


def read_paragraphs(path: Path) -> list[Paragraph]:
    if path.suffix.lower() == '.docx':
        from docx import Document
        from docx.oxml.ns import qn
        from docx.text.paragraph import Paragraph as WordParagraph
        doc = Document(path)
        paragraphs = []
        # Body paragraphs include DrawingML inline/anchor and legacy VML objects.
        for node in doc.element.body.xpath('.//w:p'):
            p = WordParagraph(node, doc._body)
            objects = p._p.xpath('.//a:blip | .//*[local-name()="imagedata" and namespace-uri()="urn:schemas-microsoft-com:vml"]')
            missing = 0
            for obj in objects:
                rid = obj.get(qn('r:embed')) or obj.get(qn('r:id')) or obj.get(qn('r:link'))
                rel = doc.part.rels.get(rid)
                if rel is None or rel.is_external:
                    missing += 1
                elif not rel.target_part.blob:
                    missing += 1
            paragraphs.append(Paragraph(p.text.strip(), p.style.name, len(objects), missing,
                                        bool(node.xpath('ancestor::w:tbl'))))
        return paragraphs
    if path.suffix.lower() not in ('.md', '.txt'):
        raise ValueError('仅支持 DOCX、Markdown 或纯文本；PDF请检查生成它的DOCX')
    result = []
    for chunk in re.split(r'\n\s*\n', path.read_text(encoding='utf-8')):
        # Separate adjacent headings and list items, retain wrapped prose as one paragraph.
        lines = chunk.strip().splitlines()
        if not lines:
            continue
        units = lines if any(re.match(r'^\s*(?:#{1,6}\s|[-*+]\s|\d+[.)、]\s*)', x) for x in lines) else [' '.join(lines)]
        for line in units:
            targets = re.findall(r'!\[[^\]]*\]\(([^)]+)\)', line)
            missing = 0
            for target in targets:
                target = target.strip().strip('<>')
                if re.match(r'^[a-z]+://', target, re.I) or not (path.parent / target).is_file():
                    missing += 1
            result.append(Paragraph(line.strip(), '', len(targets), missing))
    return result


def detect_blocks(paragraphs: list[Paragraph]) -> list[Block]:
    starts = [i for i, p in enumerate(paragraphs) if heading_level(p) == 1 and section_key(p) is None]
    if not starts:
        return [Block('document', paragraphs)] if paragraphs else []
    return [Block(paragraphs[i].text, paragraphs[i:starts[n+1] if n+1 < len(starts) else len(paragraphs)]) for n, i in enumerate(starts)]


def find_section_range(block: Block, names: tuple[str, ...]) -> tuple[int, int] | None:
    indices = [i for i, p in enumerate(block.paragraphs) if section_key(p)]
    for n, i in enumerate(indices):
        if clean_heading(block.paragraphs[i].text) in names:
            return i+1, indices[n+1] if n+1 < len(indices) else len(block.paragraphs)
    return None


def section_paragraphs(block: Block, key: str) -> list[Paragraph]:
    span = find_section_range(block, SECTION_NAMES[key])
    return block.paragraphs[span[0]:span[1]] if span else []


def section_text(block: Block, names: tuple[str, ...]) -> str:
    span = find_section_range(block, names)
    return '\n'.join(p.text for p in block.paragraphs[span[0]:span[1]]) if span else ''


def validate_block(block: Block, minimum_figures: int, innovation_count: int = 3) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    sections = [section_key(p) for p in block.paragraphs if section_key(p)]
    if sections != list(SECTION_NAMES):
        errors.append('五个章节必须各出现一次且顺序正确：研究背景、研究方法、主要结论、创新点、引用格式')
    if any(p.in_table for p in block.paragraphs):
        errors.append('成稿不使用表格，请把比较写入正文')
    if any(indirect_narration(p.text) for p in block.paragraphs if not heading_level(p)):
        errors.append('正文含第三人称转述，请直接写明研究对象、方法或发现')
    methods = [p for p in section_paragraphs(block, 'methods') if p.text and heading_level(p) is None]
    if any(method_meta_narration(p.text) for p in methods):
        errors.append('研究方法含过程性元叙述，请直接说明对象、方法、指标和证据用途')
    title = next((p for p in block.paragraphs if p.text.strip()), None)
    if title is None or heading_level(title) != 1 or section_key(title):
        errors.append('每篇论文题目须为 Heading 1 或 Markdown # 标题')
    for p in block.paragraphs:
        level = heading_level(p)
        if section_key(p) and level != 2:
            errors.append(f'章节须用二级标题：{p.text}')
        elif level == 2 and not section_key(p):
            errors.append(f'方法/结论子标题不能与章节同级：{p.text}')
        elif level is not None and level > 3:
            warnings.append(f'请检查过深的标题层级：{p.text}')
        if p.missing_images:
            errors.append('存在缺失、空内容或未核实的外链图片')
    for key in SECTION_NAMES:
        if not any(p.text and heading_level(p) is None for p in section_paragraphs(block, key)):
            errors.append(f'章节无正文：{key}')
    figure_sequence=[]
    for p in block.paragraphs:
        if caption_ids(p):
            match=re.match(r'^\s*(?:图|Fig(?:ure)?\.?)\s*(\d+)',p.text,re.I)
            figure_sequence.append(int(match[1]))
    if figure_sequence != list(range(1,len(figure_sequence)+1)):
        errors.append('图号须按总结出现顺序从图1连续编号，方法与结论共用序列')
    bg = [p for p in section_paragraphs(block, 'background') if p.text and heading_level(p) is None]
    if len(bg) != 3:
        errors.append('研究背景必须为3个正文段落')
    conclusion = section_paragraphs(block, 'conclusions')
    figure_led=[p for p in conclusion if heading_level(p) is None and not caption_ids(p)
                and re.match(r'^\s*(?:图\s*\d+|Fig(?:ure)?\.?\s*\d+)',p.text,re.I)]
    if len(figure_led)>=2:
        warnings.append(f'主要结论有{len(figure_led)}段以图号开头，请结合论述需要判断是否成为读图清单；合理引用无需改写，不强制每段先写结论，也不能仅替换起句词')
    captions = set().union(*(caption_ids(p) for p in conclusion)) if conclusion else set()
    images = sum(p.images for p in conclusion)
    if len(captions) < minimum_figures:
        errors.append(f'主要结论仅有{len(captions)}个不同图注，要求至少{minimum_figures}个')
    if images < len(captions) or images < minimum_figures:
        errors.append(f'主要结论图片对象{images}个，图注{len(captions)}个；须核查真实图片，不能只写图号')
    for i, p in enumerate(conclusion):
        if caption_ids(p) and not any(x.images for x in conclusion[max(0,i-1):i+2]):
            errors.append(f'图注没有紧邻的图片：{p.text[:60]}')
    result_headings = [p for p in conclusion if heading_level(p) == 3]
    if not result_headings:
        errors.append('主要结论缺少三级结果小标题')
    for p in result_headings:
        if re.search(r'方法具有.*性质|方法(?:的)?(?:有效性|适用性|局限性)|方法边界', p.text):
            errors.append(f'方法评价不能独立充当主要结论：{p.text}')
    innovations = [p for p in section_paragraphs(block, 'innovations') if p.text and heading_level(p) is None]
    if len(innovations) != innovation_count:
        errors.append(f'创新点须为{innovation_count}个独立段落/条目，检测到{len(innovations)}个')
    citation = section_text(block, SECTION_NAMES['citation'])
    if not re.search(r'\b(?:19|20)\d{2}\b', citation):
        errors.append('引用缺少可识别年份')
    all_text = '\n'.join(p.text for p in block.paragraphs)
    if any(bare_panel_descriptions(p.text) for p in block.paragraphs if caption_ids(p)):
        errors.append('子图说明为空或仅列英文代号；须说明各子图的对象、条件和展示内容')
    if any(parenthetical_figure_reference(p.text) for p in block.paragraphs if not caption_ids(p)):
        errors.append('正文不要使用括号式图号引用（图X）；按需要自然写如图X所示，或省略图号')
    if re.search(r'以下将图表证据嵌入|图中数值和判断均保留论文|<TODO>|\{\{[^}]+\}\}', all_text):
        errors.append('正文包含执行说明或未替换占位符')
    return list(dict.fromkeys(errors)), list(dict.fromkeys(warnings))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path)
    parser.add_argument('--expected-papers', type=int)
    parser.add_argument('--min-figures', type=int, default=5, help='Conclusion figure minimum, excluding methods and title images; default 5')
    parser.add_argument('--min-figures-per-paper', help='例如3,5；来自源文清点或用户要求')
    parser.add_argument('--innovation-count', type=int, default=3)
    args = parser.parse_args()
    try:
        if args.min_figures < 0 or args.innovation_count < 1 or (args.expected_papers is not None and args.expected_papers < 1):
            raise ValueError('篇数、创新点数须为正数；图数下限不得为负数')
        blocks = detect_blocks(read_paragraphs(args.path))
        minima = [int(x) for x in args.min_figures_per_paper.split(',')] if args.min_figures_per_paper else [args.min_figures]*len(blocks)
        if len(minima) != len(blocks) or any(x < 0 for x in minima):
            raise ValueError('逐篇图数下限须与检测篇数相同，且不得为负数')
    except Exception as exc:
        print(f'ERROR: {exc}')
        return 2
    errors, warnings = [], []
    if not blocks:
        errors.append('未检测到文献单元')
    if args.expected_papers is not None and len(blocks) != args.expected_papers:
        errors.append(f'期望{args.expected_papers}篇，检测到{len(blocks)}篇')
    for i, (block, minimum) in enumerate(zip(blocks, minima), 1):
        e, w = validate_block(block, minimum, args.innovation_count)
        errors.extend(f'文献{i}：{x}' for x in e)
        warnings.extend(f'文献{i}：{x}' for x in w)
    for w in warnings:
        print(f'WARNING: {w}')
    for e in errors:
        print(f'ERROR: {e}')
    print('人工仍须核验：学术标题质量、方法归类与精简、结果证据、图文真实性、引用准确性和逐页布局。')
    if errors:
        print('FAIL: 结构/图片检查未通过')
        return 1
    print(f'STRUCTURE PASS: {len(blocks)}篇结构与图片存在性通过；不代表事实及写作质量通过')
    return 0

if __name__ == '__main__':
    sys.exit(main())
