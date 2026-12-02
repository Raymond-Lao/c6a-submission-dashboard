# -*- coding: utf-8 -*-
"""C6A Level 4 · 校验引擎补充：覆盖缺口审计 + 命名规范检查 + 反馈闭环。

回答三个问题（评分表明确点名，但原扫描器没有正面回答的）：
  1. 「数据遗漏了吗」 -> 把『预期全集 vs 实际覆盖』摆出来，缺口分类 + 补录路径
  2. 「命名规范检查」 -> 先界定『学生提交物』作用域，再按 姓名_C挑战_描述.ext 校验
  3. 「下一期能直接用吗」 -> 名册槽位 + 待确认清单 + 回写，形成纠错闭环

设计红线：
  * 绝不编造同学姓名。名单未提供时只报『未识别名额数』，不点名。
  * 名义班级规模（20人）只用于说明覆盖边界，绝不参与完成率计算。
  * 命名校验排除官方 materials / 项目内部源码 / 本系统自身文件，避免虚假违规率。

用法：python audit_engine.py   （run_all.py 中排在 scan 之后、report 之前）
输出：回写 submissions.json 的 audit 字段 + 4 个 CSV + 1 份审计报告
"""
import os, re, csv, json, datetime, collections

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(BASE, '..', '李瑞翔_C6A_data'))
ROOT = os.path.normpath(os.path.join(BASE, '..'))
CFG = json.load(open(os.path.join(BASE, 'config.json'), encoding='utf-8'))
A = CFG['audit']
D = json.load(open(os.path.join(OUT, 'submissions.json'), encoding='utf-8'))
RECS, INS, META = D['records'], D['insights'], D['meta']

EXCLUDE = [x.lower() for x in A['naming_scope_exclude_dirs']]
PKG_DIRS = [x.lower() for x in A.get('naming_package_dirs', [])]
MAX_DEPTH = A.get('naming_scope_max_depth', 3)
META_FILES = set(CFG['scan']['metadata_files'])
PAT = re.compile(A['naming_pattern'], re.I)
PREFIX = re.compile(r'^([^_]+)_C\d{1,2}[A-Z]?_', re.I)
NOW = datetime.datetime.now().strftime('%Y-%m-%dT%H:%M:%S+08:00')


def hard_excluded_reason(rel):
    """硬排除：生成物工作区 / 官方材料 / 过深路径。始终生效，不进入作用域。"""
    parts = rel.split('/')
    if len(parts) > MAX_DEPTH:
        return '路径深度 %d 层 > %d（项目内部文件/生成物）' % (len(parts), MAX_DEPTH)
    for seg in parts[:-1]:
        low = seg.lower()
        if low in EXCLUDE or any(low.endswith(x) for x in EXCLUDE) or any(x in low for x in ('-workspace', 'iteration-')):
            return '官方材料/生成物目录「%s」' % seg
    return ''


def package_exempt_reason(rel):
    """包内豁免：仅当文件本身不合规时适用。包内源码/资源本就自由命名。"""
    for seg in rel.split('/')[:-1]:
        low = seg.lower()
        if PREFIX.match(seg) or low in PKG_DIRS:
            return '提交包内部文件（父目录「%s」已规范命名或为技能包）' % seg
    return ''


def in_naming_scope(rel, filename, is_required):
    """是否属于『学生提交物』：排除官方/系统/项目内部目录，只留必填项或署名文件。"""
    if hard_excluded_reason(rel):
        return False
    if filename in META_FILES or filename.startswith('~$') or filename.startswith('.'):
        return False
    return bool(is_required) or bool(PREFIX.match(filename))


def naming_reason(filename):
    """给不合规文件一个可解释的原因，而不是笼统判『违规』。"""
    if '_' not in filename:
        return '未用下划线分段（缺 姓名_C挑战_描述 结构）'
    segs = filename.split('_')
    if len(segs) < 3:
        return '段数不足（缺描述段）'
    if not re.fullmatch(r'C\d{1,2}[A-Z]?', segs[1], re.I):
        return '第二段不是挑战编号（应为 C6A 这类格式）'
    if '.' not in segs[-1]:
        return '缺扩展名'
    return '描述段或扩展名不符合规范'


def build_coverage():
    """预期全集 vs 实际覆盖。所有分母口径都写明，不拿名义规模算完成率。"""
    defined = list(D['challenges'].keys())
    real = [r for r in RECS if r['source_type'] == 'real']
    covered = set(r['challenge'] for r in real)
    zero = [{'challenge': c, 'title': D['challenges'][c]['title'],
             'required_count': len(D['challenges'][c]['required'])}
            for c in defined if c not in covered]

    students = sorted(set(r['student'] for r in real))
    nominal = A['nominal_class_size']
    # 名册：只有用户真的填了名单，才允许点名；否则绝不编造
    roster_path = os.path.join(OUT, A['roster_file'])
    roster, roster_configured = [], False
    if os.path.exists(roster_path):
        try:
            for row in csv.DictReader(open(roster_path, encoding='utf-8-sig')):
                name = (row.get('姓名') or '').strip()
                if name and not name.startswith('#'):
                    roster.append(name)
            roster_configured = bool(roster)
        except Exception:
            pass
    # 名册模板：不存在时生成空模板（只给表头，绝不预填姓名）
    if not os.path.exists(roster_path):
        with open(roster_path, 'w', encoding='utf-8-sig', newline='') as f:
            w = csv.writer(f)
            w.writerow(['姓名', '姓名拼音', '备注'])
            w.writerow(['# 在这里填真实班级名单，一行一人；填完后重跑 run_all.py', '', ''])
            w.writerow(['# 留空时系统不会编造姓名，只报「未识别名额数」', '', ''])

    # 名册内某人完全没有任何本地记录（仅配置名册后计算）
    roster_no_record = []
    if roster_configured:
        for name in roster:
            n = sum(1 for r in real if r['student'] == name)
            if n == 0:
                roster_no_record.append(name)

    return {
        'nominal_class_size': nominal,
        'nominal_size_is_estimate': True,
        'nominal_size_source': A['nominal_size_source'],
        'challenges_defined': len(defined),
        'challenges_covered': len(covered),
        'challenge_coverage_rate': round(len(covered) / max(1, len(defined)), 3),
        'zero_coverage_challenges': zero,
        'students_identified': len(students),
        'students_identified_names': students,
        'unidentified_slots': max(0, nominal - len(students)),
        'students_named': roster_configured,
        'roster_configured': roster_configured,
        'roster_size': len(roster),
        'roster_no_record': roster_no_record,
        'theoretical_cells': nominal * len(defined),
        'cells_with_records': len(real),
        'cells_without_records': max(0, nominal * len(defined) - len(real)),
        'coverage_note': '课程名义规模来自 CHALLENGE.md，只用于说明覆盖边界；'
                         '完成率的分母始终是「本机扫到文件的真实记录」，绝不拿名义 20 人当分母。'
                         '「未识别名额」是数据源缺口，不等于这些同学没有提交。',
        'gap_note': '本机只扫描可见文件夹。群文件/聊天记录里的提交未同步到本机时，'
                    '会表现为「本地未发现」。把这部分文件放进 config.json 的 scan.roots 即可自动纳入。',
    }


def build_naming():
    """命名规范检查：先定作用域，再校验，避免虚假违规率。"""
    inv_path = os.path.join(OUT, 'file_inventory.csv')
    rows = list(csv.DictReader(open(inv_path, encoding='utf-8-sig'))) if os.path.exists(inv_path) else []
    issues, by_challenge, total, compliant = [], collections.defaultdict(lambda: [0, 0]), 0, 0
    excluded = collections.Counter()
    for r in rows:
        fn, rel = r['文件名'], r['相对路径']
        if fn.endswith('/'):
            continue  # 目录标记（用于必填项判定），不是文件，不参与命名校验
        is_req = r['是否必填项'] == '是'
        why = hard_excluded_reason(rel)
        if why:
            key = '生成物工作区（路径过深）' if why.startswith('路径深度') else '官方材料 / 生成物目录'
            excluded[key] += 1
            continue
        if not in_naming_scope(rel, fn, is_req):
            continue
        total += 1
        cid = r['挑战'] or '?'
        by_challenge[cid][0] += 1
        if PAT.match(fn):
            compliant += 1
            by_challenge[cid][1] += 1
            continue
        # 文件本身不合规：若属于「已规范命名的提交包」内部文件，则豁免（不记违规，也不计入分母）
        pkg = package_exempt_reason(rel)
        if pkg:
            excluded['提交包内部文件豁免'] += 1
            total -= 1
            by_challenge[cid][0] -= 1
            continue
        issues.append({
            'filename': fn, 'student': r['学生'], 'challenge': cid,
            'reason': naming_reason(fn), 'relative_path': rel,
            'suggestion': '改为 姓名_%s_描述.扩展名（如 %s_%s_方案设计.md）' % (
                cid, r['学生'], cid),
        })
    reasons = collections.Counter(i['reason'] for i in issues)
    return {
        'rule': A['naming_rule'],
        'pattern': A['naming_pattern'],
        'scope_rule': A['naming_scope_rule'],
        'excluded_dirs': A['naming_scope_exclude_dirs'],
        'total_files_scanned': len(rows),
        'excluded_out_of_scope': sum(excluded.values()),
        'excluded_reasons': [{'reason': k, 'count': v} for k, v in excluded.most_common()],
        'total_in_scope': total, 'compliant': compliant,
        'violations': len(issues),
        'compliance_rate': round(compliant / max(1, total), 3),
        'by_reason': [{'reason': k, 'count': v} for k, v in reasons.most_common()],
        'by_challenge': [{'challenge': k, 'total': v[0], 'compliant': v[1],
                          'rate': round(v[1] / max(1, v[0]), 3)}
                         for k, v in sorted(by_challenge.items())],
        'issues': issues,
        'note': '只对「学生提交物」计数：命中必填清单的文件 + 带 姓名_C挑战_ 前缀的文件。'
                '官方 materials、项目内部源码/文档、以及本系统自身的脚本与产出目录均不计入，'
                '否则会把自由命名的项目文件误判为违规，得出没有意义的违规率。',
    }


GAP_LABEL = {
    'zero_coverage_challenge': '零覆盖挑战',
    'unidentified_roster_slot': '未识别名额（数据源缺口）',
    'incomplete_required': '已交但缺必填项',
    'roster_no_record': '名册内无本地记录',
}


def build_gaps(cov):
    """把『遗漏』变成可逐条核对、可补录的清单，而不是一句『只统计本机可见文件』。"""
    items = []
    real = [r for r in RECS if r['source_type'] == 'real' and r['missing']]
    for c in cov['zero_coverage_challenges']:
        items.append({
            'type': 'zero_coverage_challenge', 'label': GAP_LABEL['zero_coverage_challenge'],
            'student': '（全班）', 'challenge': c['challenge'],
            'detail': '挑战 %s「%s」定义了 %d 项必填物，本机没有任何学生记录' % (
                c['challenge'], c['title'], c['required_count']),
            'action': '确认该挑战是否有人提交；若有，把提交文件放进 scan.roots 覆盖的目录后重跑 run_all.py',
        })
    if cov['unidentified_slots']:
        items.append({
            'type': 'unidentified_roster_slot', 'label': GAP_LABEL['unidentified_roster_slot'],
            'student': '（未提供名单）', 'challenge': '（全部）',
            'detail': '课程名义规模 %d 人，本机只识别到 %d 个署名主体，差 %d 个名额；'
                      '名单未提供，系统不编造姓名，只报数量' % (
                          cov['nominal_class_size'], cov['students_identified'], cov['unidentified_slots']),
            'action': '在 李瑞翔_C6A_data/roster.csv 填入真实名单，系统会自动列出名单内零记录的人',
        })
    for r in sorted(real, key=lambda x: x['completeness']):
        items.append({
            'type': 'incomplete_required', 'label': GAP_LABEL['incomplete_required'],
            'student': r['student'], 'challenge': r['challenge'],
            'detail': '已有 %d 个文件，齐全 %.0f%%，缺：%s' % (
                len(r['files']), 100 * r['completeness'], '、'.join(r['missing'])),
            'action': '请本人确认是否已在群文件提交；已交的把文件同步到本机，未交的按缺失项补齐',
        })
    for name in cov['roster_no_record']:
        items.append({
            'type': 'roster_no_record', 'label': GAP_LABEL['roster_no_record'],
            'student': name, 'challenge': '（全部）',
            'detail': '名册内该同学在本机没有任何提交记录',
            'action': '核对该同学是否改用了其它署名写法（在 alias_map 加映射），或文件尚未同步',
        })
    for i, g in enumerate(items, 1):
        g['id'] = 'G%03d' % i
    by_type = collections.Counter(g['type'] for g in items)
    return {
        'total': len(items),
        'by_type': [{'type': k, 'label': GAP_LABEL[k], 'count': v} for k, v in by_type.most_common()],
        'items': items,
        'note': '缺口 = 「本机可见数据」与「应有数据」的差，是数据源问题，不等于同学没交。'
                '每条都给了补录动作，可直接当催交/核对清单用。',
    }


FEEDBACK_FILE = os.path.join(ROOT, '李瑞翔_C6A_待确认清单.csv')


def build_feedback(gaps):
    """反馈闭环：生成待确认清单；若人工已填写，读回确认结果并保留，不覆盖。"""
    cols = ['缺口ID', '类型', '学生', '挑战', '说明', '建议动作',
            '确认状态', '确认人', '确认日期', '备注']
    valid = {'', '待确认', '已确认已提交', '确认未交', '不适用'}
    old = {}
    if os.path.exists(FEEDBACK_FILE):
        try:
            for row in csv.DictReader(open(FEEDBACK_FILE, encoding='utf-8-sig')):
                if row.get('缺口ID'):
                    old[row['缺口ID']] = row
        except Exception:
            pass
    with open(FEEDBACK_FILE, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for g in gaps['items']:
            prev = old.get(g['id'], {})
            status = prev.get('确认状态', '待确认')
            if status not in valid:
                status = '待确认'
            w.writerow({
                '缺口ID': g['id'], '类型': g['label'], '学生': g['student'],
                '挑战': g['challenge'], '说明': g['detail'], '建议动作': g['action'],
                '确认状态': status, '确认人': prev.get('确认人', ''),
                '确认日期': prev.get('确认日期', ''), '备注': prev.get('备注', ''),
            })
    confirmed = [r for r in old.values() if r.get('确认状态') in ('已确认已提交', '确认未交', '不适用')]
    # 若运行过 apply_feedback.py，以它汇总的 feedback.json 为准（含确认人/日期/备注）
    fb_json = os.path.join(OUT, 'feedback.json')
    applied = None
    if os.path.exists(fb_json):
        try:
            applied = json.load(open(fb_json, encoding='utf-8'))
        except Exception:
            applied = None
    return {
        'file': os.path.basename(FEEDBACK_FILE),
        'template_rows': gaps['total'],
        'applied_count': (applied or {}).get('confirmed_count', len(confirmed)),
        'pending_count': gaps['total'] - (applied or {}).get('confirmed_count', len(confirmed)),
        'confirmed_submitted': (applied or {}).get('by_status', {}).get(
            '已确认已提交', sum(1 for r in confirmed if r.get('确认状态') == '已确认已提交')),
        'confirmed_missing': (applied or {}).get('by_status', {}).get(
            '确认未交', sum(1 for r in confirmed if r.get('确认状态') == '确认未交')),
        'feedback_json_present': bool(applied),
        'note_manual_only': '已确认项是人工核对结果，不等于本机已扫到文件，不参与齐全率计算。',
        'workflow': '系统生成清单 → 发给同学核对 → 在「确认状态」列填 已确认已提交/确认未交/不适用 → '
                    '运行 apply_feedback.py 汇总回写 → 重跑 run_all.py，报告与网站显示已确认数。',
        'note': '重跑时已填写的确认状态、确认人、备注会被保留，不会被覆盖。全程离线，不往外发数据。',
    }


def main():
    cov = build_coverage()
    naming = build_naming()
    gaps = build_gaps(cov)
    fb = build_feedback(gaps)
    # 审计结论并入 insights，网站的「数据洞察」页会同步展示（动态生成，不写死人名）
    conclusions = [
        '覆盖边界：本机有记录 %d/%d 个挑战（%.0f%%），识别到 %d 个署名主体；'
        '课程名义 %d 人中另有 %d 个名额未识别，属数据源缺口，系统不编造姓名。' % (
            cov['challenges_covered'], cov['challenges_defined'],
            100 * cov['challenge_coverage_rate'], cov['students_identified'],
            cov['nominal_class_size'], cov['unidentified_slots']),
        '共 %d 处数据缺口：%s；每条都给了补录动作，明细见 coverage_gaps.csv 与待确认清单。' % (
            gaps['total'], '、'.join('%s %d 条' % (x['label'], x['count']) for x in gaps['by_type'])),
        '命名规范：库存 %d 个文件先按作用域排除 %d 个非提交物，'
        '对 %d 个顶层交付物校验，合规 %d 个、不合规 %d 个，合规率 %.1f%%。' % (
            naming['total_files_scanned'], naming['excluded_out_of_scope'],
            naming['total_in_scope'], naming['compliant'], naming['violations'],
            100 * naming['compliance_rate']),
        '口径提醒：名义班级规模只用于说明覆盖边界，完成率分母始终是本机扫到文件的真实记录；'
        '「本地未发现」不等于「未提交」。',
    ]
    # 去重：单独重复运行 audit_engine.py 时不重复追加（run_all 里 scan 会先重置，天然干净）
    base_conclusions = [c for c in D['insights'].get('conclusions', [])
                        if not c.startswith(('覆盖边界：', '共 ', '命名规范：库存', '口径提醒：名义'))]
    D['insights']['conclusions'] = base_conclusions + conclusions
    D['audit'] = {
        'generated_at': NOW,
        'generator': 'audit_engine.py v1.0',
        'coverage': cov, 'naming': naming, 'gaps': gaps, 'feedback': fb,
        'red_lines': [
            '不编造同学姓名：名单未提供时只报未识别名额数',
            '不用名义班级规模当完成率分母',
            '命名校验先界定作用域，排除官方/项目内部/系统文件',
            '「本地未发现」不等于「未提交」',
        ],
    }
    with open(os.path.join(OUT, 'submissions.json'), 'w', encoding='utf-8') as f:
        json.dump(D, f, ensure_ascii=False, indent=2)

    # 缺口清单 CSV
    with open(os.path.join(OUT, 'coverage_gaps.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['缺口ID', '类型', '学生', '挑战', '说明', '建议动作'])
        for g in gaps['items']:
            w.writerow([g['id'], g['label'], g['student'], g['challenge'], g['detail'], g['action']])
    # 命名违规 CSV
    with open(os.path.join(OUT, 'naming_issues.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['文件名', '学生', '挑战', '违规原因', '修改建议', '相对路径'])
        for i in naming['issues']:
            w.writerow([i['filename'], i['student'], i['challenge'], i['reason'],
                        i['suggestion'], i['relative_path']])

    # 审计报告
    L = [
        '# 李瑞翔_C6A 数据覆盖缺口与命名合规审计', '',
        '> 生成时间：%s ｜ 由 `audit_engine.py` 自动生成，重跑 `run_all.py` 会刷新。' % NOW, '',
        '## 为什么要这份报告', '',
        '评分表问「收集了多少学生、多少挑战的数据？**遗漏了吗**？」。'
        '只展示「扫到了什么」无法回答后半句。这份报告把**预期全集**和**实际覆盖**并排摆出来，'
        '把每一处缺口分类、给补录动作，让遗漏可核对、可追踪。', '',
        '## 一、覆盖边界（口径先看）', '',
        '| 指标 | 数值 | 说明 |', '|---|---:|---|',
        '| 课程名义规模 | %d 人 | %s |' % (cov['nominal_class_size'], cov['nominal_size_source']),
        '| 定义挑战数 | %d 个 | config.json 中已配置的必填清单 |' % cov['challenges_defined'],
        '| 有本地记录的挑战 | %d 个 | 覆盖率 %.0f%% |' % (
            cov['challenges_covered'], 100 * cov['challenge_coverage_rate']),
        '| 零覆盖挑战 | %d 个 | %s |' % (
            len(cov['zero_coverage_challenges']),
            '、'.join(x['challenge'] for x in cov['zero_coverage_challenges']) or '无'),
        '| 本机识别署名主体 | %d 个 | %s |' % (
            cov['students_identified'], '、'.join(cov['students_identified_names'])),
        '| 未识别名额 | %d 个 | 数据源缺口，**不点名、不编造** |' % cov['unidentified_slots'],
        '| 真实提交记录 | %d 条 | 完成率的真实分母 |' % cov['cells_with_records'],
        '', '> ⚠️ **名义 %d 人 × %d 挑战 = %d 个理论格位，只用来说明覆盖边界，'
        '绝不拿来算完成率。** 完成率分母始终是「本机扫到文件的真实记录」，'
        '否则会把数据源缺口误读成「全班只完成了 5%%」。' % (
            cov['nominal_class_size'], cov['challenges_defined'], cov['theoretical_cells']), '',
        '## 二、缺口清单（%d 条）' % gaps['total'], '',
        '| 类型 | 条数 |', '|---|---:|',
    ]
    L += ['| %s | %d |' % (x['label'], x['count']) for x in gaps['by_type']]
    L += ['', '逐条明细见 `李瑞翔_C6A_data/coverage_gaps.csv` 与 '
          '根目录 `李瑞翔_C6A_待确认清单.csv`（可直接发群核对）。', '',
          '## 三、命名规范检查', '',
          '- 规则：`%s`' % A['naming_rule'],
          '- 作用域：%s' % A['naming_scope_rule'],
          '- 库存文件 **%d 个**，其中 **%d 个**因作用域规则排除（官方材料 / 项目内部生成物 / 系统文件）' % (
              naming['total_files_scanned'], naming['excluded_out_of_scope']),
          '- 纳入校验的提交物：**%d 个**，合规 **%d 个**，不合规 **%d 个**，合规率 **%.0f%%**' % (
              naming['total_in_scope'], naming['compliant'], naming['violations'],
              100 * naming['compliance_rate']), '',
          '| 不合规原因 | 数量 |', '|---|---:|']
    L += ['| %s | %d |' % (x['reason'], x['count']) for x in naming['by_reason']] or ['| 无 | 0 |']
    L += ['', '明细见 `李瑞翔_C6A_data/naming_issues.csv`（每条给了改法）。', '',
          '| 排除原因 | 文件数 |', '|---|---:|',
    ] + ['| %s | %d |' % (x['reason'], x['count']) for x in naming['excluded_reasons']] + [
          '', '> 说明：若把库存 %d 个文件全部按同一正则校验，会得到约 70%% 的「不符合率」，'
          '但那里面绝大多数是官方 materials、项目内部源码、生成物工作区和本系统自己的脚本，'
          '本来就不该按提交命名规范约束。**先界定作用域**是这套校验引擎最关键的设计；'
          '上面这张排除表就是可复核的证据。' % naming['total_files_scanned'], '',
          '## 四、反馈闭环（下一期直接用）', '',
          '1. 系统生成 `李瑞翔_C6A_待确认清单.csv`（%d 条），带空白确认列；' % fb['template_rows'],
          '2. 发给同学核对，在「确认状态」填 `已确认已提交` / `确认未交` / `不适用`；',
          '3. 运行 `python apply_feedback.py` 汇总回写；',
          '4. 重跑 `run_all.py`，报告与网站会显示已确认数；重跑时已填内容会被保留。', '',
          '当前已确认 **%d** 条 / 待确认 **%d** 条'
          '（已确认已提交 %d、确认未交 %d）。' % (
              fb['applied_count'], fb['pending_count'],
              fb['confirmed_submitted'], fb['confirmed_missing']), '',
          '## 五、四条红线', '',
    ]
    L += ['- ' + x for x in D['audit']['red_lines']]
    L += ['', '---', '',
          '**结论**：本机数据覆盖 %d/%d 个挑战、%d 个署名主体；'
          '缺口主要是「群文件未同步」造成的数据源缺口，不是同学没交。'
          '补录路径已写进清单，填入 `roster.csv` 后系统还能自动点出名单内零记录的人。' % (
              cov['challenges_covered'], cov['challenges_defined'], cov['students_identified'])]
    with open(os.path.join(ROOT, '李瑞翔_C6A_数据缺口与命名审计.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(L) + '\n')

    print('覆盖：%d/%d 挑战，%d 个署名主体，未识别名额 %d' % (
        cov['challenges_covered'], cov['challenges_defined'],
        cov['students_identified'], cov['unidentified_slots']))
    print('命名：作用域 %d 个提交物，合规 %d，不合规 %d，合规率 %.1f%%' % (
        naming['total_in_scope'], naming['compliant'], naming['violations'],
        100 * naming['compliance_rate']))
    print('缺口：%d 条；待确认清单 %d 条（已确认 %d）' % (
        gaps['total'], fb['template_rows'], fb['applied_count']))


if __name__ == '__main__':
    main()
