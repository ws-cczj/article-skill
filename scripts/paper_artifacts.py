"""Reusable per-paper workspace, PDF cropping, page rendering and DOCX builder.

The agent supplies evidence-based content and reviewed crop coordinates in JSON.
This tool does not interpret papers or invent captions.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import shutil
import sys
import unicodedata
from datetime import datetime
from pathlib import Path
from uuid import uuid4


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def save_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def inside(root, relative):
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError('Path must remain inside the paper workspace')
    return path


def workspace(path):
    root = Path(path).resolve()
    if not (root/'manifest.json').is_file():
        raise ValueError('Not a paper workspace: manifest.json missing')
    missing = [name for name in ('source', 'assets', 'draft', 'review', 'memory', 'final')
               if not (root/name).is_dir()]
    if missing:
        raise ValueError('Incomplete paper workspace: missing ' + ', '.join(missing)
                         + '; use the init output directory or restore the missing workspace files')
    return root


def unique_file(folder, stem, extension):
    for number in range(1, 10000):
        path = folder/f'{stem}-{number:03}{extension}'
        if not path.exists():
            return path
    raise ValueError('Too many output versions')


def title_output(root, title, numbered=True):
    """Use the summary title; preserve prior documents and their review records."""
    stem = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', title).strip(' .') or '论文总结'
    if re.match(r'^(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\.|$)', stem, re.I):
        stem = '_' + stem
    # Leave room for version suffixes and companion review filenames on common filesystems.
    while len(stem.encode('utf-8')) > 200:
        stem = stem[:-1]
    stem = stem.rstrip(' .')
    if not numbered:
        return root / 'final' / f'{stem}.docx'
    for number in range(1, 10000):
        name = f'{stem}-{number:03}'
        output = root / 'final' / f'{name}.docx'
        if not output.exists() and not any((root / 'review' / f'{name}{suffix}').exists()
                for suffix in ('-build.json', '-figure-map.json')):
            return output
    raise ValueError('Too many output versions')


def initialize(pdf, output_root, name=None):
    import fitz
    source = Path(pdf).resolve()
    with fitz.open(source) as document:
        if document.needs_pass:
            raise ValueError('PDF is password protected')
        if len(document) == 0:
            raise ValueError('PDF has no pages')
        pages = [dict(page=i+1, width=p.rect.width, height=p.rect.height,
                      rotation=p.rotation, text=p.get_text()) for i,p in enumerate(document)]
    stem = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', name or source.stem).strip(' .')[:65] or 'paper'
    root = Path(output_root).resolve()/f'{datetime.now():%Y%m%d_%H%M%S}_{stem}_{uuid4().hex[:8]}'
    root.mkdir(parents=True, exist_ok=False)
    for sub in ['source', 'assets', 'draft', 'review', 'final']:
        (root/sub).mkdir()
    shutil.copy2(source, root/'source/paper.pdf')
    save_json(root/'manifest.json',dict(schema_version=1, source_pdf='source/paper.pdf',original_name=source.name, page_count=len(pages)))
    save_json(root/'source/pages.json',pages)
    save_json(root/'source/figure_mentions.json',figure_mentions(pages))
    (root/'source/text.txt').write_text('\n\n'.join(f'=== Page {p["page"]} ===\n{p["text"]}' for p in pages),encoding='utf-8')
    save_json(root/'draft/report.json',dict(title_zh='',identity_images=[],background=[],methods=[],conclusions=[],innovations=[],citation='',citation_metadata={}))
    from paper_memory import initialize as initialize_memory, check as check_memory
    initialize_memory(root);check_memory(root)
    return root


def figure_mentions(pages):
    """Candidate references only; not a panel classifier or substitute for reading."""
    pattern=re.compile(r'\b(?:fig(?:ure)?s?\.?)[ \t\n]*\d+[ \t]*(?:\([a-z]\d*\)|[a-z]\d*(?![a-z]))?(?:\s*[-–,]\s*(?:\([a-z]\d*\)|[a-z]\d*(?![a-z])))?',re.I)
    return [dict(page=p['page'],mention=m.group(),context=p['text'][max(0,m.start()-120):m.end()+180])
            for p in pages for m in pattern.finditer(p['text'])]


def crop(root, page_number, box, label, dpi=240):
    import fitz
    if dpi < 72 or dpi > 600:
        raise ValueError('DPI must be between 72 and 600')
    if not re.fullmatch(r'[A-Za-z0-9_-]+',label):
        raise ValueError('Crop label must use ASCII letters, digits, underscores or hyphens')
    manifest = read_json(root/'manifest.json')
    with fitz.open(inside(root, manifest['source_pdf'])) as doc:
        if not 1 <= page_number <= len(doc):
            raise ValueError('Page number out of range (1-based)')
        page=doc[page_number-1]
        rect=fitz.Rect(box)
        if rect.is_empty or not page.rect.contains(rect):
            raise ValueError('Crop must be nonempty and inside the rendered page rectangle')
        output=unique_file(root/'assets',label,'.png')
        page.get_pixmap(matrix=fitz.Matrix(dpi/72,dpi/72), clip=rect, colorspace=fitz.csRGB, alpha=False).save(output)
    save_json(output.with_suffix('.json'),dict(source=manifest['source_pdf'],source_sha256=digest(inside(root,manifest['source_pdf'])),page=page_number,rect=list(box),dpi=dpi,image=output.relative_to(root).as_posix()))
    inspect_crop(root, output.relative_to(root).as_posix())
    return output


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def crop_review_path(root, image):
    folder = root/'review'/'crops'
    folder.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(image.encode('utf-8')).hexdigest()[:16]
    return folder/f'{Path(image).stem}-{key}.json'


def edge_warnings(path):
    """Flag ink at crop borders, including text baked into bitmaps. Heuristic only."""
    from PIL import Image
    with Image.open(path) as im:
        gray=im.convert('L')
        w,h=gray.size
        strips={'left':(0,0,1,h),'right':(w-1,0,w,h),
                'top':(0,0,w,1),'bottom':(0,h-1,w,h)}
        warnings=[]
        for side,box in strips.items():
            histogram=gray.crop(box).histogram()
            count=sum(histogram[:210])
            if count>=max(3,sum(histogram)*.003):
                warnings.append(dict(kind='ink_at_crop_edge',edge=side,
                                     detail='Inspect for clipped labels/axes; full-bleed figures may be valid.'))
        return warnings


def reject_crop(root, image, reason):
    """Remember defective image bytes even if renamed or given another review record."""
    if len(reason.strip())<10:
        raise ValueError('Specify the actual defect before rejecting a crop')
    path=inside(root,image)
    registry=root/'review/rejected-crops.json'
    records=read_json(registry) if registry.exists() else {}
    records[digest(path)]=dict(image=image,reason=reason.strip())
    save_json(registry,records)
    from paper_memory import put
    put(root,dict(kind='issue',summary=reason.strip(),locator=image,
                  depends_on=['draft/report.json',image]))
    review=crop_review_path(root,image)
    if review.exists():
        record=read_json(review);record.update(status='rejected',note=reason.strip());save_json(review,record)
    return registry


def check_not_rejected(root, path):
    registry=root/'review/rejected-crops.json'
    if registry.exists() and digest(path) in read_json(registry):
        raise ValueError('Rejected crop bytes cannot be reused or re-approved; recrop from source and inspect again')


def inspect_crop(root, image):
    """Create a page-context preview and heuristic warnings; never approve a crop."""
    import fitz
    from PIL import Image, ImageDraw
    path = inside(root, image)
    meta = read_json(path.with_suffix('.json'))
    if (meta['source'] != read_json(root/'manifest.json')['source_pdf']
            or meta.get('source_sha256') != digest(inside(root,meta['source']))):
        raise ValueError('Crop source changed or legacy provenance lacks source hash; recrop from the current source PDF')
    warnings = edge_warnings(path)
    with fitz.open(inside(root, meta['source'])) as doc:
        page = doc[meta['page']-1]
        rect = fitz.Rect(meta['rect'])
        if rect.is_empty or not page.rect.contains(rect):
            raise ValueError('Invalid crop provenance rectangle')
        # PDF text coordinates are unrotated; crop coordinates use the displayed page.
        for word in page.get_text('words'):
            box = fitz.Rect(word[:4]) * page.rotation_matrix
            if box.intersects(rect) and not rect.contains(box):
                warnings.append(dict(kind='cut_text', text=word[4], rect=list(box)))
        for block in page.get_text('dict')['blocks']:
            if block['type'] != 0:
                continue
            hits = []
            for line in block['lines']:
                box = fitz.Rect(line['bbox']) * page.rotation_matrix
                if not box.intersects(rect):
                    continue
                text = ''.join(s['text'] for s in line['spans']).strip()
                hits.append(text)
                if re.match(r'^(?:Fig(?:ure)?\.?\s*\d+|图\s*\d+)', text, re.I):
                    warnings.append(dict(kind='possible_source_caption', text=text, rect=list(box)))
            if len(hits) >= 3 and sum(len(t) for t in hits) >= 150:
                warnings.append(dict(kind='possible_body_text', text=' '.join(hits)[:300]))
        pix = page.get_pixmap(matrix=fitz.Matrix(1.5,1.5), colorspace=fitz.csRGB, alpha=False)
        preview = Image.frombytes('RGB', (pix.width,pix.height), pix.samples)
        draw = ImageDraw.Draw(preview)
        sx,sy = pix.width/page.rect.width, pix.height/page.rect.height
        draw.rectangle((rect.x0*sx,rect.y0*sy,rect.x1*sx,rect.y1*sy), outline='red', width=3)
    review = crop_review_path(root,image)
    context = review.with_suffix('.png')
    preview.save(context)
    result = dict(image=image, sha256=digest(path), provenance_sha256=digest(path.with_suffix('.json')),
                  source_sha256=digest(inside(root, meta['source'])),
                  status='pending', context=context.relative_to(root).as_posix(), warnings=warnings,
                  note='View both the context preview and the actual crop. No warnings does not mean complete.')
    save_json(review,result)
    return review


def review_crop(root, image, note):
    """Record the agent's completed visual inspection, not a request for user approval."""
    if len(note.strip()) < 20:
        raise ValueError('Record concrete visual findings and resolve every warning (at least 20 characters)')
    path=inside(root,image)
    check_not_rejected(root,path)
    review=crop_review_path(root,image)
    if not review.exists():
        raise ValueError('Run inspect-crop, then view its context preview and actual crop first')
    result=read_json(review)
    meta=read_json(path.with_suffix('.json'))
    if (result['sha256'] != digest(path) or result['provenance_sha256'] != digest(path.with_suffix('.json'))
            or result.get('source_sha256') != digest(inside(root,meta['source']))):
        raise ValueError('Crop or coordinates changed; run inspect-crop and inspect the new images again')
    result.update(status='reviewed', note=note.strip(), reviewed_at=datetime.now().isoformat())
    save_json(review,result)
    return review


def render_pages(root, pdf_relative, pages, dpi=110):
    import fitz
    if not 72 <= dpi <= 600:
        raise ValueError('DPI must be between 72 and 600')
    source=inside(root,pdf_relative)
    # Reuse identical renders only within this paper, keyed by PDF bytes, DPI and renderer.
    key=hashlib.sha256(f'{digest(source)}:{dpi}:{fitz.VersionBind}'.encode()).hexdigest()[:24]
    out=root/'review'/f'pages_{key}'
    with fitz.open(source) as doc:
        indices=pages or list(range(1,len(doc)+1))
        if any(i<1 or i>len(doc) for i in indices):
            raise ValueError('Page number out of range (1-based)')
        out.mkdir(exist_ok=True)
        for n in indices:
            target=out/f'page-{n:03}.png'
            stamp=target.with_suffix('.sha256')
            if target.exists() and stamp.exists() and stamp.read_text()==digest(target):
                continue
            doc[n-1].get_pixmap(matrix=fitz.Matrix(dpi/72,dpi/72),colorspace=fitz.csRGB,alpha=False).save(target)
            stamp.write_text(digest(target))
    return out


def citation_paragraphs(citation):
    """Separate the trailing DOI from the bibliography without changing its value."""
    match = re.search(r'\s*(?:DOI\s*[:：]\s*|https?://(?:dx\.)?doi\.org/)'
                      r'(10\.\d{4,9}/\S+)\s*$', citation, flags=re.I)
    if not match:
        return [citation.strip()]
    bibliography = citation[:match.start()].strip()
    return ([bibliography] if bibliography else []) + ['DOI: ' + match.group(1)]


def validate_citation(data):
    """Cross-check citation against source metadata; source identity still needs visual verification."""
    meta = data.get('citation_metadata')
    if not isinstance(meta, dict):
        raise ValueError('citation_metadata is required: extract it from the current target paper')
    for field in ['original_title', 'journal', 'year']:
        if not isinstance(meta.get(field), str) or not meta[field].strip():
            raise ValueError(f'Current paper citation_metadata missing: {field}')
    if not isinstance(meta.get('authors'), list) or not meta['authors'] or not all(isinstance(a,str) and a.strip() for a in meta['authors']):
        raise ValueError('citation_metadata.authors must contain the current paper authors in source order')
    def normalized(text):
        return ''.join(c for c in unicodedata.normalize('NFKC',text).casefold() if c.isalnum())
    citation = data['citation']
    if normalized(meta['original_title']) not in normalized(citation):
        raise ValueError('Citation title does not match current paper original_title; do not reuse example citations')
    if not re.fullmatch(r'(?:19|20)\d{2}',meta['year']) or not re.search(r'(?<!\d)'+re.escape(meta['year'])+r'(?!\d)',citation):
        raise ValueError('Citation year does not match current paper metadata')
    doi = meta.get('doi')
    if doi:
        if not isinstance(doi,str):
            raise ValueError('citation_metadata.doi must be a string')
        doi = re.sub(r'^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)','',doi.strip(),flags=re.I)
        if doi.casefold() not in citation.casefold():
            raise ValueError('Citation must include the verified current paper DOI')


def validate_content(root, data):
    from validate_summary import parenthetical_figure_reference, bare_panel_descriptions
    def nonempty(value): return isinstance(value,str) and bool(value.strip())
    if not isinstance(data,dict):
        raise ValueError('Report must be a JSON object')
    for field in ('identity_images','background','innovations'):
        if not isinstance(data.get(field),list) or not all(nonempty(v) for v in data[field]):
            raise ValueError(f'{field} must be an array of nonempty strings')
    if not nonempty(data.get('title_zh')) or not re.search(r'[\u3400-\u9fff]',data['title_zh']):
        raise ValueError('title_zh must contain an editable Chinese summary title')
    if not data.get('identity_images'):
        raise ValueError('English source title-area screenshot is required')
    if len(data.get('background',[])) != 3:
        raise ValueError('background must contain exactly 3 paragraphs')
    if len(data.get('innovations',[])) != 3 or not nonempty(data.get('citation')):
        raise ValueError('Three innovations and a citation are required')
    validate_citation(data)
    texts=[data['title_zh'],*data['background'],*data['innovations']]
    images=list(data['identity_images'])
    next_figure=1
    for section in ['methods','conclusions']:
        if not isinstance(data.get(section),list) or not data[section]:
            raise ValueError(f'{section} must contain at least one subsection')
        for item in data[section]:
            if not isinstance(item,dict) or not isinstance(item.get('paragraphs'),list):
                raise ValueError('Each subsection must be an object with a paragraphs array')
            if not isinstance(item.get('figures',[]),list):
                raise ValueError('figures must be an array')
            if not nonempty(item.get('heading')) or not item.get('paragraphs'):
                raise ValueError('Each subsection needs an unnumbered heading and paragraphs')
            if re.match(r'^\s*(?:\d+[.、]|[一二三四五]+、)',item['heading']):
                raise ValueError('Supply headings without numbering; the builder numbers each section from 1')
            texts += [item['heading'],*item['paragraphs']]
            if 'table' in item:
                rows = item['table']
                if (not isinstance(rows, list) or len(rows) < 2 or
                        not all(isinstance(row, list) and row for row in rows) or
                        any(len(row) != len(rows[0]) for row in rows)):
                    raise ValueError('table must contain a header and equal-width data rows')
                texts.extend(cell for row in rows for cell in row)
            for figure in item.get('figures',[]):
                if (not isinstance(figure,dict) or not nonempty(figure.get('caption'))
                        or not nonempty(figure.get('image')) or type(figure.get('number')) is not int or figure['number']<1):
                    raise ValueError('Each figure needs a positive number, image and Chinese caption')
                if figure['number'] != next_figure:
                    raise ValueError(f'Figures must follow report appearance order, expected {next_figure}; store original PDF numbering in source_figure only')
                next_figure+=1
                if bare_panel_descriptions(figure['caption']):
                    raise ValueError('Panel descriptions cannot be empty or only sample codes; explain the actual panel content')
                labels=figure.get('panel_labels')
                if labels is not None:
                    if (not isinstance(labels,list) or not all(isinstance(v,str) and v.strip() for v in labels)
                            or len(set(labels))!=len(labels)):
                        raise ValueError('panel_labels must be unique source-confirmed labels, or [] for a single panel')
                    positions=[]
                    for label in labels:
                        marker=re.search(r'[（(]\s*'+re.escape(label)+r'\s*[）)]',figure['caption'])
                        if not marker:
                            raise ValueError(f'Missing caption explanation for source panel {label}')
                        positions.append(marker.start())
                    if positions!=sorted(positions):
                        raise ValueError('Caption panels must follow source-confirmed panel_labels order')
                if 'after_caption' in figure:
                    texts.append(figure['after_caption'])
                texts.append(figure['caption']);images.append(figure['image'])
    if not all(nonempty(t) for t in texts):
        raise ValueError('All content paragraphs must be nonempty strings')
    for t in texts:
        if parenthetical_figure_reference(t):
            raise ValueError('Parenthetical figure reference: use natural prose such as 如图X所示 or omit the reference')
        if re.search(r'原文\s*(?:Fig(?:ure)?\.?|图)|作者(?:在|采用|利用|认为|构建)|本文(?:提出|研究)|该研究表明',t,re.I):
            raise ValueError('Rewrite indirect narration or source-caption prefixes before building')
    for name in images:
        path=inside(root,name)
        if not path.is_file() or path.suffix.lower() not in ('.png','.jpg','.jpeg'):
            raise ValueError(f'Image missing or unsupported: {name}')
        check_not_rejected(root,path)
        review=crop_review_path(root,name)
        if not review.exists():
            raise ValueError(f'Image needs inspect-crop and visual review: {name}')
        record=read_json(review)
        meta=path.with_suffix('.json')
        if (record.get('status') != 'reviewed' or record.get('sha256') != digest(path)
                or not meta.is_file() or record.get('provenance_sha256') != digest(meta)
                or record.get('source_sha256') != digest(inside(root,read_json(meta)['source']))):
            raise ValueError(f'Image review missing or stale; inspect and review again: {name}')
        if name in data['identity_images']:
            import fitz
            provenance=read_json(meta)
            with fitz.open(inside(root,provenance['source'])) as pdf:
                page=pdf[provenance['page']-1]
                rect=fitz.Rect(provenance['rect'])
                for block in page.get_text('dict')['blocks']:
                    for line in block.get('lines',[]):
                        text=''.join(s['text'] for s in line['spans']).strip()
                        if (re.match(r'^(?:Key\s*words?|关键词)\s*[:：]',text,re.I)
                                and (fitz.Rect(line['bbox'])*page.rotation_matrix).intersects(rect)):
                            raise ValueError('Identity screenshot includes Keywords; recrop below affiliations and above keywords')


def build_inputs(root, content):
    """Bind an output to its actual source, content, images and crop provenance."""
    data=read_json(inside(root,content))
    names=[content, 'manifest.json', read_json(root/'manifest.json')['source_pdf']]
    images=list(data['identity_images'])
    images += [f['image'] for section in ('methods','conclusions')
               for item in data[section] for f in item.get('figures',[])]
    for name in images:
        names.extend([name,Path(name).with_suffix('.json').as_posix()])
    return {name:digest(inside(root,name)) for name in dict.fromkeys(names)}


def verify_build(root, artifact, content):
    path=inside(root,artifact)
    receipt=root/'review'/f'{path.stem}-build.json'
    if path.suffix.lower()!='.docx' or not receipt.is_file():
        raise ValueError('Missing build receipt: rebuild this DOCX with the current tool before delivery')
    record=read_json(receipt)
    if (record.get('artifact')!=path.relative_to(root).as_posix()
            or record.get('artifact_sha256')!=digest(path)
            or record.get('inputs')!=build_inputs(root,content)):
        raise ValueError('Artifact or build inputs changed: rebuild and review the current DOCX before delivery')
    return record


def build(root, content='draft/report.json'):
    from docx import Document
    from docx.shared import Pt, Cm, RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from PIL import Image
    data=read_json(inside(root,content));validate_content(root,data)
    inputs=build_inputs(root,content)
    doc=Document();sec=doc.sections[0]
    sec.page_width=Cm(21);sec.page_height=Cm(29.7)
    sec.top_margin=sec.bottom_margin=Cm(2)
    sec.left_margin=sec.right_margin=Cm(2.2)
    specs={'Normal':('楷体',12,False),'Heading 1':('宋体',14,True),
           'Heading 2':('宋体',18,True),'Heading 3':('宋体',12,True),
           'Caption':('楷体',11,True),'Citation':('Times New Roman',12,False)}
    for name,(east,size,bold) in specs.items():
        style=doc.styles[name] if name in doc.styles else doc.styles.add_style(name,1)
        style.font.name='Times New Roman';style.font.size=Pt(size);style.font.bold=bold
        style.font.color.rgb=RGBColor(0,0,0)
        rpr=style.element.get_or_add_rPr();fonts=rpr.rFonts
        fonts.set(qn('w:eastAsia'),east)
        for attr in ['asciiTheme','hAnsiTheme','eastAsiaTheme','cstheme']:
            fonts.attrib.pop(qn('w:'+attr),None)
        fmt=style.paragraph_format
        fmt.keep_with_next=False;fmt.keep_together=False;fmt.page_break_before=False
        fmt.line_spacing=1.3;fmt.space_after=Pt(6)
    def paragraph(text,style='Normal'):
        from scientific_text import add_scientific_text
        p=doc.add_paragraph(style=style)
        if style == 'Citation':
            p.add_run(text)  # Preserve bibliographic text and DOI verbatim.
        else:
            add_scientific_text(p, text)
        p.paragraph_format.keep_with_next=style in ('Heading 2','Heading 3');p.paragraph_format.keep_together=False;p.paragraph_format.page_break_before=False
        if style=='Normal':p.paragraph_format.first_line_indent=Cm(.74)
        return p
    def picture(relative,max_height):
        path=inside(root,relative)
        with Image.open(path) as im: w,h=im.size
        width=min(16.6,max_height*w/h)
        p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(str(path),width=Cm(width))
    figure_number=0
    def figures(items):
        nonlocal figure_number
        for f in items:
            figure_number+=1
            picture(f['image'],17)
            paragraph(f'图{figure_number} {f["caption"]}','Caption')
            if 'after_caption' in f:
                paragraph(f['after_caption'])
    paragraph(data['title_zh'],'Heading 1')
    for identity in data['identity_images']:picture(identity,8)
    paragraph('一、研究背景','Heading 2')
    for text in data['background']:paragraph(text)
    for key,title in [('methods','二、研究方法'),('conclusions','三、主要结论')]:
        paragraph(title,'Heading 2')
        for number,item in enumerate(data[key],1):
            p=paragraph(f'{number}. {item["heading"]}','Heading 3')
            if item.get('page_break_before'):
                p.paragraph_format.page_break_before=True
            for text in item['paragraphs']:paragraph(text)
            if 'table' in item:
                from scientific_text import add_scientific_text
                rows = item['table']
                table = doc.add_table(rows=len(rows), cols=len(rows[0]))
                table.style = 'Table Grid'
                for i, row in enumerate(rows):
                    for cell, value in zip(table.rows[i].cells, row):
                        para = cell.paragraphs[0]
                        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                        add_scientific_text(para, value)
                        para.paragraph_format.keep_with_next = i < len(rows) - 1
                        for run in para.runs:
                            run.bold = i == 0
            figures(item.get('figures',[]))
    p=paragraph('四、创新点','Heading 2')
    if data.get('innovations_page_break_before'):
        p.paragraph_format.page_break_before=True
    for n,text in enumerate(data['innovations'],1):paragraph(f'{n}. {text}')
    paragraph('五、引用格式','Heading 2')
    for citation_line in citation_paragraphs(data['citation']):
        paragraph(citation_line,'Citation')
    footer=sec.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
    field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');footer._p.append(field)
    from document_properties import prepare_report_properties
    prepare_report_properties(doc, data['title_zh'])
    output=title_output(root,data['title_zh']);doc.save(output)
    save_json(root/'review'/f'{output.stem}-figure-map.json',[
        dict(number=f['number'],source_figure=f.get('source_figure'),image=f['image'])
        for section in ['methods','conclusions'] for item in data[section] for f in item.get('figures',[])])
    save_json(root/'review'/f'{output.stem}-build.json',dict(
        schema_version=1,artifact=output.relative_to(root).as_posix(),
        artifact_sha256=digest(output),inputs=inputs))
    return output


def finalize(root, artifact, content='draft/report.json'):
    """Publish a checked version under its title, preserving previous delivery files."""
    source = inside(root, artifact)
    receipt = verify_build(root, artifact, content)
    target = title_output(root, read_json(inside(root, content))['title_zh'], numbered=False)
    if source == target:
        return target
    if target.exists() or target.with_suffix('.pdf').exists():
        archive = root / 'review' / ('previous-delivery-' + uuid4().hex)
        archive.mkdir()
        for old in (target, target.with_suffix('.pdf'),
                    root/'review'/f'{target.stem}-build.json',
                    root/'review'/f'{target.stem}-figure-map.json'):
            if old.exists():
                shutil.copy2(old, archive/old.name)
    shutil.copy2(source, target)
    pdf = source.with_suffix('.pdf')
    if pdf.exists():
        shutil.copy2(pdf, target.with_suffix('.pdf'))
    elif target.with_suffix('.pdf').exists():
        target.with_suffix('.pdf').unlink()  # archived above; do not pair a stale PDF
    receipt['artifact'] = target.relative_to(root).as_posix()
    save_json(root/'review'/f'{target.stem}-build.json', receipt)
    shutil.copy2(root/'review'/f'{source.stem}-figure-map.json',
                 root/'review'/f'{target.stem}-figure-map.json')
    return target


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest='command',required=True)
    cmd=subs.add_parser('init');cmd.add_argument('--pdf',required=True);cmd.add_argument('--output-root',required=True);cmd.add_argument('--name')
    cmd=subs.add_parser('crop');cmd.add_argument('--workspace',required=True);cmd.add_argument('--page',type=int,required=True);cmd.add_argument('--rect',nargs=4,type=float,required=True);cmd.add_argument('--label',required=True);cmd.add_argument('--dpi',type=int,default=240)
    cmd=subs.add_parser('pages');cmd.add_argument('--workspace',required=True);cmd.add_argument('--pdf',default='source/paper.pdf');cmd.add_argument('--pages',nargs='+',type=int);cmd.add_argument('--dpi',type=int,default=110)
    cmd=subs.add_parser('inspect-crop');cmd.add_argument('--workspace',required=True);cmd.add_argument('--image',required=True)
    cmd=subs.add_parser('review-crop');cmd.add_argument('--workspace',required=True);cmd.add_argument('--image',required=True);cmd.add_argument('--note',required=True)
    cmd=subs.add_parser('reject-crop');cmd.add_argument('--workspace',required=True);cmd.add_argument('--image',required=True);cmd.add_argument('--reason',required=True)
    cmd=subs.add_parser('build');cmd.add_argument('--workspace',required=True);cmd.add_argument('--content',default='draft/report.json')
    cmd=subs.add_parser('finalize');cmd.add_argument('--workspace',required=True);cmd.add_argument('--artifact',required=True);cmd.add_argument('--content',default='draft/report.json')
    args=parser.parse_args()
    try:
        if args.command=='init': result=initialize(args.pdf,args.output_root,args.name)
        elif args.command=='crop':result=crop(workspace(args.workspace),args.page,args.rect,args.label,args.dpi)
        elif args.command=='pages':result=render_pages(workspace(args.workspace),args.pdf,args.pages,args.dpi)
        elif args.command=='inspect-crop':result=inspect_crop(workspace(args.workspace),args.image)
        elif args.command=='review-crop':result=review_crop(workspace(args.workspace),args.image,args.note)
        elif args.command=='reject-crop':result=reject_crop(workspace(args.workspace),args.image,args.reason)
        elif args.command=='finalize':result=finalize(workspace(args.workspace),args.artifact,args.content)
        else:result=build(workspace(args.workspace),args.content)
        print(result)
    except Exception as exc:
        print(f'ERROR: {exc}',file=sys.stderr);return 1
    return 0

if __name__=='__main__':
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    raise SystemExit(main())
