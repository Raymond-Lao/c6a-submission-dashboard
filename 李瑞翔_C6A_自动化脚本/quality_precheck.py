# -*- coding: utf-8 -*-
"""C6A Level 4 · 评审集成：把 C4A 四维质量规则接到每条提交记录上。

规则来源：C4A 挑战产出的 references/c4_rubric.yaml（可复用 / 可执行 / 可验证 / IO明确）。
四个维度每项 0–2 分：命中 2 项以上 = 2(✅)，命中 1 项 = 1(⚠️)，0 项 = 0(❌)。
总分 0–8，换算成两级以上状态：

  pass   初评通过   —— 四项都拿到至少 ⚠️，且总分 >= 6
  review 待人工确认 —— 部分维度为 ❌，或总分在 2–5
  fail   初评不通过 —— 总分 <= 1
  unknown 无法初评  —— 没有可读文本内容（纯图片/视频/压缩包）

设计约束（写在 AAR 与教学说明里，避免误读）：
  1. 这是**规则层初判**，不是 C4A 人工/AI 深审终判；只回答"材料看起来是否达标"，不替代评分。
  2. 只读文件内容做信号匹配，不联网、不调用模型，因此离线可用、可复算。
  3. 超过 50MB 的文件不读内容；规则定义文件（rubric/signal/config）跳过内容信号，避免自匹配误报。
  4. 图片/视频天然读不出文字，会落入 unknown——这是"无法初评"，不是"质量差"。
"""
import os
import re
import ast
import json
import zipfile

BASE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(BASE, 'config.json'), encoding='utf-8'))
QC = CFG.get('quality_precheck', {})

MAX_BYTES = QC.get('max_content_bytes', 50 * 1024 * 1024)
TEXT_EXTS = set(QC.get('text_extensions', ['.md', '.txt', '.py', '.yaml', '.yml', '.json', '.html', '.csv', '.skill', '.js', '.ts']))
DOCX_EXTS = {'.docx'}
PDF_EXTS = {'.pdf'}
DEMO_EXTS = {'.mp4', '.mov', '.webm', '.png', '.jpg', '.jpeg', '.gif', '.webp'}

RULE_FILE_MARKERS = ('rubric', 'signal', 'config', 'spec')
HARDCODED_RE = re.compile(r'C:\\\\|C:/|/Users/|/home/|E:\\\\')
IO_ONELINER_RE = re.compile(r'输入.{1,40}(输出|得到|返回)|input.{1,40}output|接受.{1,20}返回', re.I | re.S)
GRADE_CN = {2: '达标', 1: '部分', 0: '未达标'}
STATUS_CN = {
    'pass': '初评通过', 'review': '待人工确认',
    'fail': '初评不通过', 'unknown': '无法初评',
}


def read_text(path):
    """UTF-8 优先，GBK 回退；超限/二进制/读取失败返回 None。"""
    try:
        if os.path.getsize(path) > MAX_BYTES:
            return None
        data = open(path, 'rb').read()
    except OSError:
        return None
    for enc in ('utf-8', 'gbk'):
        try:
            return data.decode(enc)
        except (UnicodeDecodeError, ValueError):
            continue
    return None


def skill_text(path):
    """.skill 是 zip 容器：拆包读取内部文本，避免低估技能包内容。"""
    try:
        if os.path.getsize(path) > MAX_BYTES:
            return None
        parts = []
        with zipfile.ZipFile(path) as z:
            for name in sorted(z.namelist()):
                if name.endswith('/') or os.path.basename(name).startswith('.'):
                    continue
                ext = os.path.splitext(name)[1].lower()
                if ext not in TEXT_EXTS and ext not in DOCX_EXTS:
                    continue
                try:
                    raw = z.read(name)
                except Exception:
                    continue
                for enc in ('utf-8', 'gbk'):
                    try:
                        parts.append(raw.decode(enc)[:6000])
                        break
                    except (UnicodeDecodeError, ValueError):
                        continue
        return '\n'.join(parts) if parts else None
    except Exception:
        return None


def strip_fences(text):
    """剔除 ``` 围栏内的示例文本：围栏里常是规则定义，不作为内容信号证据。"""
    out, inside = [], False
    for line in text.splitlines():
        if line.lstrip().startswith('```'):
            inside = not inside
            continue
        if not inside:
            out.append(line)
    return '\n'.join(out)


def is_rule_file(name):
    n = name.lower()
    return any(m in n for m in RULE_FILE_MARKERS)


def load_contents(files):
    """抽取一条记录里所有可读取的文本，返回 (texts, metas)。"""
    texts, metas = [], []
    for f in files:
        path = f['absolute_path']
        name = f['filename']
        ext = os.path.splitext(name)[1].lower()
        text = None
        if ext == '.skill':
            text = skill_text(path)
        elif ext in DOCX_EXTS:
            try:
                from docx import Document
                doc = Document(path)
                text = '\n'.join([p.text for p in doc.paragraphs if p.text.strip()])
            except Exception:
                text = None
        elif ext in PDF_EXTS:
            try:
                from pypdf import PdfReader
                r = PdfReader(path)
                text = '\n'.join((p.extract_text() or '') for p in r.pages[:10])
            except Exception:
                text = None
        elif ext in TEXT_EXTS:
            text = read_text(path)
        metas.append({
            'name': name, 'ext': ext, 'text': text,
            'is_rule': is_rule_file(name),
            'is_demo': ext in DEMO_EXTS or 'demo' in name.lower(),
        })
        if text and text.strip() and not is_rule_file(name):
            texts.append(strip_fences(text))
    return texts, metas


def grade(checks):
    n = sum(1 for _, ok in checks if ok)
    return 2 if n >= 2 else (1 if n == 1 else 0)


def hit_any(text, signals):
    return any(s in text for s in signals)


def precheck(record):
    """对一条提交记录做四维初判，返回结构化结果（可 JSON 序列化）。"""
    texts, metas = load_contents(record['files'])
    joined = '\n'.join(texts)
    low = joined.lower()
    sig = QC.get('signals', {})
    dimensions = {}

    # 1) 可复用：安装/环境说明 + 无硬编码绝对路径 + 依赖说明
    bad_lines = []
    if joined:
        for line in joined.splitlines():
            if HARDCODED_RE.search(line) and not re.search(
                    r're\.compile|_RE\b|signals?|patterns?|硬编码|hardcoded', line, re.I):
                bad_lines.append(line.strip()[:80])
    reusable_checks = [
        ('有安装/环境说明', hit_any(low, [s.lower() for s in sig.get('reusable', [])])),
        ('无硬编码绝对路径', not bad_lines),
        ('有依赖说明(pip/requirements/兼容)', bool(re.search(r'pip install|requirements|依赖|兼容', low, re.I))),
    ]
    dimensions['reusable'] = {
        'label': '可复用', 'grade': grade(reusable_checks),
        'checks': [{'name': n, 'passed': bool(ok)} for n, ok in reusable_checks],
        'evidence': ('发现: ' + ' / '.join(bad_lines[:2])) if bad_lines else '未发现硬编码路径',
    }

    # 2) 可执行：代码片段/工作流 + Python 语法通过 + YAML frontmatter
    py_files = [m for m in metas if m['ext'] == '.py' and m['text']]
    syntax_ok, syntax_bad = 0, []
    for m in py_files:
        try:
            ast.parse(m['text'])
            syntax_ok += 1
        except SyntaxError as e:
            syntax_bad.append('%s:第%d行' % (m['name'], e.lineno))
    has_code = hit_any(low, [s.lower() for s in sig.get('executable', [])]) or \
        any('```' in t or 'def ' in t for t in texts)
    exec_checks = [
        ('含可运行代码/prompt/workflow', has_code),
        ('Python 语法检查通过(%d/%d)' % (syntax_ok, len(py_files)), not syntax_bad),
        ('.md/SKILL 含 YAML frontmatter', any(t.lstrip().startswith('---') for t in texts)),
    ]
    dimensions['executable'] = {
        'label': '可执行', 'grade': grade(exec_checks),
        'checks': [{'name': n, 'passed': bool(ok)} for n, ok in exec_checks],
        'evidence': ('；'.join(syntax_bad[:3]) if syntax_bad else
                     ('语法全部通过' if py_files else '无 .py 文件')),
    }

    # 3) 可验证：测试/示例信号 + 预期结果 + Demo 文件
    ver_checks = [
        ('有测试/示例/用例信号', hit_any(low, [s.lower() for s in sig.get('verifiable', [])])),
        ('有预期结果/结果说明', bool(re.search(r'预期|expected|运行结果|成功标准', low, re.I))),
        ('有 Demo 文件', any(m['is_demo'] for m in metas)),
    ]
    dimensions['verifiable'] = {
        'label': '可验证', 'grade': grade(ver_checks),
        'checks': [{'name': n, 'passed': bool(ok)} for n, ok in ver_checks],
        'evidence': '',
    }

    # 4) IO 明确：一句话 IO 描述 + 输入/输出关键词
    io_checks = [
        ("有'输入X输出Y'一句话描述", bool(IO_ONELINER_RE.search(joined))),
        ('出现输入/输出关键词', hit_any(low, [s.lower() for s in sig.get('clear_io', [])])),
    ]
    dimensions['clear_io'] = {
        'label': 'IO明确', 'grade': grade(io_checks),
        'checks': [{'name': n, 'passed': bool(ok)} for n, ok in io_checks],
        'evidence': '',
    }

    total = sum(v['grade'] for v in dimensions.values())
    readable = sum(1 for m in metas if m['text'] and m['text'].strip() and not m['is_rule'])
    min_score = QC.get('pass_min_score', 6)
    fail_max = QC.get('fail_max_score', 1)
    if readable == 0:
        status = 'unknown'
    elif total <= fail_max:
        status = 'fail'
    elif total >= min_score and all(v['grade'] > 0 for v in dimensions.values()):
        status = 'pass'
    else:
        status = 'review'

    weak = [v['label'] for v in dimensions.values() if v['grade'] == 0]
    return {
        'status': status,
        'status_cn': STATUS_CN[status],
        'score': total,
        'max_score': 8,
        'readable_files': readable,
        'dimensions': dimensions,
        'weak_dimensions': weak,
        'basis': 'C4A 四维规则（可复用/可执行/可验证/IO明确），规则层初判，非终判',
        'caveat': '只读文件信号，不读语义；图片/视频等二进制内容无法初评，不等于质量差。',
    }


def summary(records):
    """汇总真实记录的质量初评分布，供 insights 使用。"""
    real = [r for r in records if r.get('source_type') == 'real' and r.get('quality_precheck')]
    counts = {k: 0 for k in STATUS_CN}
    for r in real:
        counts[r['quality_precheck']['status']] += 1
    assessed = [r for r in real if r['quality_precheck']['status'] != 'unknown']
    avg = round(sum(r['quality_precheck']['score'] for r in assessed) / len(assessed), 2) if assessed else None
    weak = {}
    for r in assessed:
        for d in r['quality_precheck']['weak_dimensions']:
            weak[d] = weak.get(d, 0) + 1
    return {
        'counts': counts,
        'assessed': len(assessed),
        'average_score': avg,
        'weak_dimension_frequency': sorted(weak.items(), key=lambda x: -x[1]),
    }
