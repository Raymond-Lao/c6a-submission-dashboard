# -*- coding: utf-8 -*-
"""C6A Level 4：从结构化数据生成可发群的提交状态摘要。
用法：python weekly_digest.py
输出：李瑞翔_C6A_周报示例.md
"""
import os, json, datetime

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.normpath(os.path.join(BASE, '..', '李瑞翔_C6A_data', 'submissions.json'))
OUT = os.path.normpath(os.path.join(BASE, '..', '李瑞翔_C6A_周报示例.md'))
d = json.load(open(DATA, encoding='utf-8'))
ins = d['insights']
recs = [r for r in d['records'] if r['source_type'] == 'real']

latest = max((r['submitted_at_proxy'][:7] for r in recs), default='—')
month = [r for r in recs if r['submitted_at_proxy'][:7] == latest]
missing = [r for r in month if r['missing']]

lines = [
    '# Elite 20 提交状态周报（示例）', '',
    '- 生成时间：' + d['meta']['generated_at'],
    '- 统计月份：' + latest + '（按文件最后修改时间，非平台提交时间）',
    '- 本月有本地文件的提交：%d 条' % len(month),
    '- 累计必填项齐全率：%.0f%%（%d / %d）' % (
        100 * ins['overall_completeness'], ins['required_items_present'], ins['required_items_total']),
    '', '## 各学生状态', '',
    '| 学生 | 覆盖挑战 | 完全齐全 | 平均齐全率 |', '|---|---:|---:|---:|',
]
for s in ins['per_student']:
    lines.append('| %s | %d | %d | %.0f%% |' % (
        s['student'], s['challenges'], s['complete'], 100 * s['rate']))
lines += ['', '## 疑似缺件（请本人核对后再补）', '']
if missing:
    for r in sorted(missing, key=lambda x: x['completeness']):
        lines.append('- **%s · %s**：缺 %s（齐全 %.0f%%）' % (
            r['student'], r['challenge'], '、'.join(r['missing']), 100 * r['completeness']))
else:
    lines.append('- 本月未发现缺件。')
AUD = d.get('audit') or {}
GAPS = AUD.get('gaps') or {}
COV = AUD.get('coverage') or {}
NAM = AUD.get('naming') or {}
FB = AUD.get('feedback') or {}
if COV:
    lines += ['', '## 覆盖边界（本期数据缺口，请一并核对）', '',
        '- 本机有本地记录：%d / %d 个挑战（覆盖率 %.0f%%）' % (
            COV['challenges_covered'], COV['challenges_defined'],
            100 * COV['challenge_coverage_rate']),
        '- 零覆盖挑战：%s' % ('、'.join(x['challenge'] for x in COV['zero_coverage_challenges']) or '无'),
        '- 识别到 %d 个署名主体；课程名义 %d 人中另有 %d 个名额未识别（数据源缺口，不点名、不编造）' % (
            COV['students_identified'], COV['nominal_class_size'], COV['unidentified_slots']),
        '- 命名规范：%d 个顶层交付物中合规 %d 个，合规率 %.0f%%' % (
            NAM.get('total_in_scope', 0), NAM.get('compliant', 0),
            100 * NAM.get('compliance_rate', 0)),
    ]
if GAPS.get('items'):
    lines += ['', '## 待确认缺口清单（请本人回复「已交 / 未交」）', '']
    for g in GAPS['items']:
        lines.append('- **%s｜%s·%s**：%s → %s' % (
            g['id'], g['student'], g['challenge'], g['detail'], g['action']))
    lines += ['', '> 核对方式：在根目录 `李瑞翔_C6A_待确认清单.csv` 的「确认状态」列填写 '
              '`已确认已提交` / `确认未交` / `不适用`，运行 `apply_feedback.py` 后重跑 `run_all.py`。']
    if FB:
        lines += ['> 当前已确认 %d 条 / 待确认 %d 条。' % (
            FB.get('applied_count', 0), FB.get('pending_count', 0))]
lines += ['', '## 提醒', '',
    '1. 「本地未发现」不等于「没有提交」，群文件里的版本可能还没同步到本机。',
    '2. 名义班级规模只用于说明覆盖边界，完成率分母始终是本机扫到文件的真实记录。',
    '3. 补齐后重新运行 run_all.py，网站和 Excel 会自动更新。',
    '4. 完整数据见 `李瑞翔_C6A_dashboard/index.html` 与 `李瑞翔_C6A_report.xlsx`。',
]

with open(OUT, 'w', encoding='utf-8') as f:
    f.write('\n'.join(lines) + '\n')
print('已生成周报：', OUT)
