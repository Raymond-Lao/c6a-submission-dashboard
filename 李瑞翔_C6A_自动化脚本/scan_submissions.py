# -*- coding: utf-8 -*-
"""C6A Step 1：扫描提交文件夹 -> 结构化 JSON / CSV。
用法：python scan_submissions.py
设计原则：机械扫描 + 规则校验 + C4A 四维质量初判；不做主观终判，所有口径写入输出 meta。
"""
import os, re, json, csv, datetime, collections
from quality_precheck import precheck, summary, STATUS_CN

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(BASE, '..', '李瑞翔_C6A_data'))
CFG = json.load(open(os.path.join(BASE, 'config.json'), encoding='utf-8'))
S = CFG['scan']
EXCLUDE = set(S['exclude_dirs'])
META_FILES = set(S['metadata_files'])
ALIASES = {k.lower(): v for k, v in S['alias_map'].items()}
MOCK = set(S['mock_names'])
GROUP = set(S['group_names'])
NON_AUTHOR_DIRS = set(S.get('non_author_dirs', []))


def resolve(p):
    return os.path.normpath(os.path.join(BASE, p))


def iso(ts):
    return datetime.datetime.fromtimestamp(ts).strftime('%Y-%m-%dT%H:%M:%S+08:00')


def norm_name(raw):
    key = raw.strip().lower()
    return ALIASES.get(key, raw.strip())


def detect_challenge(text, fallback=''):
    m = re.search(r'(_|\b)(C\d{1,2}[A-Z]?)(_|\b)', text, re.I)
    if m:
        return m.group(2).upper()
    return fallback.upper() if fallback else ''


def dominant_author(files):
    c = collections.Counter(f['author'] for f in files if f['author'] not in ('未署名', ''))
    return c.most_common(1)[0][0] if c else '未署名'


def iter_sources():
    """产出 (root_spec, pack, pack_challenge, fn, rel, full, st)。"""
    for root_spec in S['roots']:
        root = resolve(root_spec['path'])
        if not os.path.isdir(root):
            print('[跳过] 不存在的扫描源:', root)
            continue
        default_challenge = root_spec.get('challenge', '')
        if root_spec['kind'] == 'challenge_packs':
            packs = [os.path.join(root, d) for d in os.listdir(root)
                     if d.startswith('挑战_C') and os.path.isdir(os.path.join(root, d))]
        else:
            packs = [root]
        for pack in packs:
            pack_challenge = detect_challenge(os.path.basename(pack), default_challenge)
            if pack_challenge == S['self_challenge'] and root_spec['kind'] == 'challenge_packs':
                continue  # 通用扫描不重复收本挑战，本挑战由专用源单独收
            skip = {'materials', '.git'} if root_spec.get('ignore_exclude') else EXCLUDE
            # 顶层专用源：只收顶层交付文件 + 子目录标记，避免把系统自身产物算成提交物
            if root_spec.get('top_level_only'):
                for name in sorted(os.listdir(pack)):
                    full = os.path.join(pack, name)
                    if os.path.isdir(full):
                        if name in skip or name.startswith('.'):
                            continue
                        marker = name + '/'
                        yield root_spec, pack, pack_challenge, marker, marker, full, os.stat(full)
                    else:
                        if name in META_FILES or name.startswith('~$') or name.startswith('.'):
                            continue
                        yield root_spec, pack, pack_challenge, name, name, full, os.stat(full)
                continue
            for dp, dns, fns in os.walk(pack):
                dns[:] = [d for d in dns if d not in skip and not d.startswith('.')]
                for fn in fns:
                    if fn in META_FILES or fn.startswith('~$'):
                        continue
                    full = os.path.join(dp, fn)
                    rel = os.path.relpath(full, pack).replace('\\', '/')
                    yield root_spec, pack, pack_challenge, fn, rel, full, os.stat(full)


def collect():
    # 第一遍：从文件名前缀建立"已知人名"白名单，避免把项目目录名误当成学生
    known = set(ALIASES.values()) | MOCK | GROUP
    for r in S['roots']:
        if r.get('default_author'):
            known.add(r['default_author'])
    raw_all = []
    for spec, pack, pcid, fn, rel, full, st in iter_sources():
        cid = detect_challenge(fn, detect_challenge(rel, pcid))
        if not cid or cid not in CFG['challenges']:
            cid = pcid
        m = re.match(r'^([^_]+)_C\d{1,2}[A-Z]?_', fn)
        author = norm_name(m.group(1)) if m else ''
        if author:
            known.add(author)
        # 平铺评测源的一级子目录（skill-explainer 等）是独立的被评作者，不是项目目录
        parts = rel.split('/')
        if spec['kind'] == 'flat' and len(parts) == 2 and parts[0] not in NON_AUTHOR_DIRS:
            known.add(norm_name(parts[0]))
        raw_all.append({
            'spec': spec, 'pack': pack, 'filename': fn, 'relative_path': rel,
            'absolute_path': full.replace('\\', '/'), 'challenge': cid, 'author': author,
            'source_label': spec['label'], 'source_type': spec['source_type'],
            'priority': spec['priority'], 'mtime': st.st_mtime, 'mtime_iso': iso(st.st_mtime),
            'size': st.st_size,
        })
    global_owner = dominant_author(raw_all)

    # 第二遍：补全无前缀文件的作者归属
    inventory = []
    for f in raw_all:
        if not f['author']:
            spec = f['spec']
            parts = f['relative_path'].split('/')
            parent = parts[0] if len(parts) > 1 else ''
            first = re.split(r'[_]', parent)[0] if parent else ''
            # 平铺评测源里的一级子目录名（skill-explainer 等）就是作者
            flat_author = parent if (spec['kind'] == 'flat' and len(parts) == 2 and parent
                                     and parent not in NON_AUTHOR_DIRS) else ''
            candidates = [norm_name(first) if first else '', norm_name(flat_author) if flat_author else '']
            picked = next((c for c in candidates if c in known and c != '未署名'), '')
            owner = dominant_author([x for x in raw_all
                                     if x['pack'] == f['pack'] and x['challenge'] == f['challenge'] and x['author']])
            f['author'] = picked or spec.get('default_author') or (owner if owner != '未署名' else global_owner)
        hits = []
        for item in CFG['challenges'].get(f['challenge'], {}).get('required', []):
            hay = (f['filename'] + ' ' + f['relative_path']).lower()
            if any(p.lower() in hay for p in item['patterns']):
                hits.append(item['key'])
        f['categories'] = hits or ['其他文件']
        f['is_required'] = bool(hits)
        if f['author'] in MOCK:
            f['source_type'] = 'mock'
            f['source_label'] = 'C4A模拟样本'
        inventory.append(f)
    return inventory


def build_records(inv):
    # 去重：同一作者+挑战+文件名，保留优先级最高的来源
    best = {}
    for f in inv:
        k = (f['author'], f['challenge'], f['filename'].lower())
        if k not in best or f['priority'] < best[k]['priority']:
            best[k] = f
    deduped = list(best.values())

    grouped = collections.defaultdict(list)
    for f in deduped:
        authors = [f['author']] if f['author'] not in GROUP else ['李瑞翔', '王思雨']
        for a in authors:
            grouped[(a, f['challenge'])].append(f)

    records = []
    for (student, cid), files in sorted(grouped.items()):
        spec = CFG['challenges'][cid]
        required = spec['required']
        present = set()
        present_labels = []
        for f in files:
            for cat in f['categories']:
                if cat != '其他文件':
                    present.add(cat)
        for item in required:
            if item['key'] in present:
                present_labels.append(item['label'])
        missing = [item['label'] for item in required if item['key'] not in present]
        completeness = round((len(required) - len(missing)) / len(required), 3)
        status = 'complete' if not missing else ('partial' if len(missing) < len(required) else 'missing')
        src_types = sorted(set(f['source_type'] for f in files))
        labels = sorted(set(f['source_label'] for f in files))
        notes = []
        if any(f['author'] in GROUP or 'liruixiang-wangsiyu' in f['relative_path'].lower() for f in files):
            notes.append('C3C 联合提交，两位成员共享同一批文件')
        if 'mock' in src_types:
            notes.append('模拟样本，仅用于测试校验规则，不计入真实完成率')
        if 'sample' in src_types:
            notes.append('官方样例包，非某位同学的个人提交')
        qkey = cid + '|' + student
        records.append({
            'student': student,
            'challenge': cid,
            'challenge_title': spec['title'],
            'source_type': src_types[0] if len(src_types) == 1 else 'mixed',
            'source_labels': labels,
            'submitted_at_proxy': max(f['mtime_iso'] for f in files),
            'first_file_at_proxy': min(f['mtime_iso'] for f in files),
            'files': [{
                'filename': f['filename'], 'relative_path': f['relative_path'],
                'absolute_path': f['absolute_path'], 'category': f['categories'][0],
                'categories': f['categories'], 'required': f['is_required'],
                'present': True, 'size': f['size'], 'mtime_iso': f['mtime_iso'],
                'source_label': f['source_label'], 'source_type': f['source_type'],
            } for f in sorted(files, key=lambda x: x['mtime'])],
            'required_count': len(required),
            'present_count': len(required) - len(missing),
            'completeness': completeness,
            'status': status,
            'missing': missing,
            'present_labels': present_labels,
            'quality_score': CFG['quality_scores'].get(qkey),
            'quality_precheck': precheck({
                'files': [{
                    'absolute_path': f['absolute_path'], 'filename': f['filename'],
                } for f in files],
            }),
            'notes': '；'.join(notes),
        })
    return records


def compute_insights(records):
    real = [r for r in records if r['source_type'] == 'real']
    mock = [r for r in records if r['source_type'] == 'mock']
    sample = [r for r in records if r['source_type'] in ('sample', 'mixed')]
    status = collections.Counter(r['status'] for r in real)
    req_total = sum(r['required_count'] for r in real)
    has_total = sum(r['present_count'] for r in real)
    missing_freq = collections.Counter()
    for r in real:
        for m in r['missing']:
            missing_freq[m] += 1
    monthly = collections.Counter()
    for r in real:
        monthly[r['submitted_at_proxy'][:7]] += 1
    per_challenge = []
    for cid in CFG['challenges']:
        rs = [r for r in real if r['challenge'] == cid]
        if not rs:
            continue
        per_challenge.append({
            'challenge': cid, 'title': CFG['challenges'][cid]['title'],
            'students': len(rs), 'complete': sum(r['status'] == 'complete' for r in rs),
            'partial': sum(r['status'] == 'partial' for r in rs),
            'missing': sum(r['status'] == 'missing' for r in rs),
            'rate': round(sum(r['completeness'] for r in rs) / len(rs), 3),
        })
    per_student = []
    for name in sorted(set(r['student'] for r in real)):
        rs = [r for r in real if r['student'] == name]
        per_student.append({
            'student': name, 'challenges': len(rs),
            'complete': sum(r['status'] == 'complete' for r in rs),
            'partial': sum(r['status'] == 'partial' for r in rs),
            'rate': round(sum(r['completeness'] for r in rs) / len(rs), 3),
            'files': sum(len(r['files']) for r in rs),
            'last_active': max(r['submitted_at_proxy'] for r in rs),
        })
    q = [(r['completeness'], r['quality_score']) for r in records if r['quality_score'] is not None]
    corr = None
    if len(q) >= 3:
        xs = [a for a, b in q]; ys = [b for a, b in q]
        mx, my = sum(xs)/len(xs), sum(ys)/len(ys)
        num = sum((x-mx)*(y-my) for x, y in q)
        den = (sum((x-mx)**2 for x in xs) * sum((y-my)**2 for y in ys)) ** 0.5
        corr = round(num/den, 3) if den else None
    top_missing = missing_freq.most_common(5)
    conclusions = []
    if top_missing:
        conclusions.append('最常缺的材料是「%s」（%d 人次）；齐全度主要卡在这一类配套文件上。' % (
            top_missing[0][0], top_missing[0][1]))
    if status:
        conclusions.append('真实记录 %d 条：齐全 %d / 部分 %d / 无本地记录 %d，完全齐全率约 %.0f%%；分母只含本地扫到文件的记录。' % (
            len(real), status['complete'], status['partial'], status['missing'],
            100*status['complete']/max(1, len(real))))
    if corr is not None and len(q) < 5:
        conclusions.append('有质量分的样本仅 %d 条，不足以判断齐全度与质量的关系，暂不做相关性结论。' % len(q))
    elif corr is not None:
        if corr >= 0.6:
            conclusions.append('齐全度与 C4A 质量分表面正相关（r=%s，样本 %d 条且含模拟样本）：样本太小、不能当因果，详见洞察报告。' % (corr, len(q)))
        elif corr <= -0.2:
            conclusions.append('齐全度与质量分呈弱负相关（r=%s，样本 %d 条）：交得多不代表做得好，需看内容质量。' % (corr, len(q)))
        else:
            conclusions.append('齐全度与质量分相关性弱（r=%s，样本 %d 条）：交齐文件只是入场券，不等于质量高。' % (corr, len(q)))
    if monthly:
        conclusions.append('时间分布看，%s 是提交最密集的月份（%d 条）；时间取文件最后修改时间，只反映本地活跃度。' % (
            monthly.most_common(1)[0][0], monthly.most_common(1)[0][1]))
    qsum = summary(records)
    if qsum['assessed']:
        weakest = qsum['weak_dimension_frequency'][:1]
        conclusions.append('C4A 四维质量初评：真实记录中初评通过 %d / 待确认 %d / 不通过 %d / 无法初评 %d；已评 %d 条平均 %.2f/8。'
                           % (qsum['counts']['pass'], qsum['counts']['review'], qsum['counts']['fail'],
                              qsum['counts']['unknown'], qsum['assessed'], qsum['average_score']))
        if weakest:
            conclusions.append('最弱维度是「%s」（%d 条未达标）；注意这是规则层信号匹配，不等于人工评审结论。'
                               % (weakest[0][0], weakest[0][1]))
    # 规则初评 vs 人工终评：只做对照，不下因果
    judged = [r for r in records if r.get('quality_score') is not None and r.get('quality_precheck')]
    if len(judged) >= 2:
        lo = min(judged, key=lambda r: r['quality_score'])
        hi = max(judged, key=lambda r: r['quality_score'])
        conclusions.append(
            '规则初评对照人工分：%s 初评 %d/8 对人工 %.2f，%s 初评 %d/8 对人工 %.2f——'
            '粗筛能挑出明显薄弱的，但分不出人工分的细微差距，终判仍需人工深审。'
            % (lo['student'], lo['quality_precheck']['score'], lo['quality_score'],
               hi['student'], hi['quality_precheck']['score'], hi['quality_score']))
    conclusions.append('口径提醒：矩阵里的空格表示「本地未发现」，不等于该同学没有提交；本次只统计本机可见文件。')
    return {
        'real_records': len(real), 'mock_records': len(mock), 'sample_records': len(sample),
        'quality_precheck': qsum,
        'students_real': sorted(set(r['student'] for r in real)),
        'students_mock': sorted(set(r['student'] for r in mock)),
        'challenges_covered': sorted(set(r['challenge'] for r in real)),
        'status_counts': dict(status),
        'required_items_total': req_total, 'required_items_present': has_total,
        'overall_completeness': round(has_total/max(1, req_total), 3),
        'missing_frequency': [{'label': k, 'count': v} for k, v in top_missing],
        'monthly_counts': [{'month': k, 'count': v} for k, v in sorted(monthly.items())],
        'per_challenge': per_challenge, 'per_student': per_student,
        'quality_completeness_corr': corr,
        'conclusions': conclusions,
    }


def main():
    os.makedirs(OUT, exist_ok=True)
    inv = collect()
    recs = build_records(inv)
    ins = compute_insights(recs)
    meta = {
        'generated_at': datetime.datetime.now().strftime('%Y-%m-%dT%H:%M:%S+08:00'),
        'generator': 'scan_submissions.py v2.0 (含 C4A 四维质量初评)',
        'scan_roots': [r['path'] + ' (' + r['label'] + ')' for r in S['roots']],
        'time_basis': '提交时间=文件最后修改时间（代理指标），不是平台后台的真实提交时间',
        'student_basis': '学生名从文件名前缀解析；无前缀文件归属该挑战包内的主要署名作者',
        'group_rule': 'C3C 组名文件同时计入两位成员，属同一批物理文件',
        'dedup_rule': '同作者+挑战+文件名只保留一份，优先取课程资料包中的原件',
        'missing_rule': '缺失=该挑战必填清单中本地未找到对应文件；不等于本人没有提交',
        'quality_precheck_rule': '按 C4A 四维规则（可复用/可执行/可验证/IO明确）读取文件内容做规则层初判，0-8 分；规则层不是终判，图片/视频等二进制内容落入「无法初评」',
        'self_scan_rule': '本挑战产出由 top_level_only 源扫描：只收顶层交付文件，子目录以「目录标记」参与必填项判定，不把系统自身脚本/数据/截图逐个算成提交物，避免循环论证',
        'audit_rule': 'audit_engine.py 在扫描后回写 audit 字段：覆盖缺口审计（名义规模只说明覆盖边界、不进完成率分母）、命名规范校验（先界定学生提交物作用域）、待确认清单与反馈闭环；名单未提供时只报未识别名额数，不编造姓名',
        'mock_rule': '模拟样本单独标记，不计入真实完成率统计',
        'source_labels': [r['label'] for r in S['roots']],
    }
    data = {'meta': meta, 'students': sorted(set(r['student'] for r in recs)),
            'challenges': CFG['challenges'], 'records': recs, 'insights': ins,
            'file_count': len(inv)}
    with open(os.path.join(OUT, 'submissions.json'), 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    with open(os.path.join(OUT, 'file_inventory.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['文件名', '学生', '挑战', '类别', '是否必填项', '来源', '来源类型', '修改时间(代理)', '大小(字节)', '相对路径'])
        for x in inv:
            w.writerow([x['filename'], x['author'], x['challenge'], '/'.join(x['categories']),
                        '是' if x['is_required'] else '否', x['source_label'], x['source_type'],
                        x['mtime_iso'], x['size'], x['relative_path']])
    with open(os.path.join(OUT, 'submissions.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['学生', '挑战', '挑战名称', '来源类型', '时间(代理)', '状态', '齐全率', '文件数',
                    '已交必填项', '缺失项', '质量分(人工)', '质量初评', '初评分(0-8)', '初评弱项', '备注'])
        cn = {'complete': '完整', 'partial': '部分', 'missing': '无本地记录'}
        for r in recs:
            qp = r['quality_precheck']
            w.writerow([r['student'], r['challenge'], r['challenge_title'], r['source_type'],
                        r['submitted_at_proxy'], cn[r['status']], r['completeness'], len(r['files']),
                        ' | '.join(r['present_labels']), ' | '.join(r['missing']),
                        r['quality_score'] or '', qp['status_cn'], qp['score'],
                        ' | '.join(qp['weak_dimensions']), r['notes']])
    with open(os.path.join(OUT, 'challenge_specs.json'), 'w', encoding='utf-8') as f:
        json.dump(CFG['challenges'], f, ensure_ascii=False, indent=2)
    lines = [
        '# C6A 数据收集说明（由脚本自动生成）', '',
        '- 生成时间：' + meta['generated_at'],
        '- 扫描源：' + '；'.join(meta['scan_roots']),
        '- 扫描到文件：%d 个；有效提交记录：%d 条（真实 %d / 模拟 %d / 样例 %d）' % (
            len(inv), len(recs), ins['real_records'], ins['mock_records'], ins['sample_records']),
        '- 覆盖学生：' + '、'.join(data['students']),
        '- 覆盖挑战：' + '、'.join(ins['challenges_covered']), '',
        '## 数据口径（先看这个再看图）', '',
        '1. **时间口径**：' + meta['time_basis'] + '。本地复制、整理文件都会改变它，因此时间只能做"本地活跃度"的相对比较，不能当平台提交凭证。',
        '2. **学生口径**：' + meta['student_basis'] + '；无署名的项目目录按所在资料包主要作者归属，包内无人署名则按全局主要作者归属。',
        '3. **小组口径**：' + meta['group_rule'] + '，所以两位成员在矩阵里各有一行，但指向同一批文件。',
        '4. **去重口径**：' + meta['dedup_rule'] + '，避免同一份文件被课程包和 C4A 评测包重复计分。',
        '5. **缺失口径**：' + meta['missing_rule'] + '。矩阵空格的含义是"本地未发现"，不是"该同学没交"。',
        '6. **样本口径**：' + meta['mock_rule'] + '；官方 starter 包单独标为样例，不计入个人完成率。',
        '7. **质量分口径**：C4A 评审报告的综合分（0–1），只有 C4 挑战的 6 条记录有，样本少且含模拟样本，相关性结论仅供参考。',
        '8. **质量初评口径**：把 C4A 的四维规则（可复用/可执行/可验证/IO明确）接到每条记录上，逐条读取文件内容做信号匹配，每项 0–2 分、合计 0–8 分。',
        '   - 状态：初评通过（四项均不低于部分达标且总分≥6）/ 待人工确认 / 初评不通过（总分≤1）/ 无法初评（没有可读文本）。',
        '   - 这是**规则层初判**，只回答"材料看起来是否达标"，不替代 C4A 的人工或 AI 深审；图片/视频读不出文字，落入「无法初评」不代表质量差。',
        '   - 超过 50MB 的文件不读内容；规则/配置文件跳过内容信号，避免把自己写的规则词当成证据。',
        '9. **闭环自扫口径**：' + meta['self_scan_rule'] + '。',
        '10. **审计口径**：' + meta['audit_rule'] + '。',
        '   - 详见 `李瑞翔_C6A_数据缺口与命名审计.md`、Excel「覆盖缺口」「命名校验」「反馈闭环」Sheet、网站「覆盖与合规」页。', '',
        '## 必填项怎么判定的', '',
        '每个挑战的必填清单来自该挑战 CHALLENGE.md 的"必须提交的文件/交付物"章节，逐条翻译成关键词规则，存在 `challenge_specs.json` 与 `config.json`。',
        '脚本按文件名和相对路径匹配关键词：命中即视为该项已交，一项都没命中记为"其他文件"（仍保留在清单里但不算必填）。',
        '状态判定：全部必填项命中 = 完整；命中一部分 = 部分；一项未命中 = 无本地记录。', '',
        '## 由这份数据得到的结论', '',
    ] + ['- ' + c for c in ins['conclusions']]
    with open(os.path.join(OUT, '数据收集说明.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    print('扫描文件 %d 个，生成提交记录 %d 条（真实 %d / 模拟 %d / 样例 %d）' % (
        len(inv), len(recs), ins['real_records'], ins['mock_records'], ins['sample_records']))
    print('涉及学生:', data['students'])
    print('涉及挑战:', ins['challenges_covered'])
    print('总齐全率:', ins['overall_completeness'])
    for c in ins['conclusions']:
        print('  洞察:', c)


if __name__ == '__main__':
    main()
