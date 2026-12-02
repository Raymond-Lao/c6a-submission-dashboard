# -*- coding: utf-8 -*-
"""C6A 反馈闭环：把人工核对过的「待确认清单」汇总成 feedback.json。

用法：python apply_feedback.py
前提：先在 李瑞翔_C6A_待确认清单.csv 的「确认状态」列填好
      已确认已提交 / 确认未交 / 不适用
输出：李瑞翔_C6A_data/feedback.json + 李瑞翔_C6A_反馈汇总.md
之后重跑 run_all.py，审计引擎会读到确认数，报告与网站同步显示。

设计：全程本地文件读写，不联网、不往外发任何数据。
"""
import os, csv, json, datetime, collections

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(BASE, '..'))
OUT = os.path.normpath(os.path.join(BASE, '..', '李瑞翔_C6A_data'))
SRC = os.path.join(ROOT, '李瑞翔_C6A_待确认清单.csv')
VALID = {'已确认已提交', '确认未交', '不适用'}

rows = []
if os.path.exists(SRC):
    rows = list(csv.DictReader(open(SRC, encoding='utf-8-sig')))
confirmed = [r for r in rows if (r.get('确认状态') or '').strip() in VALID]
by_status = collections.Counter((r.get('确认状态') or '').strip() for r in rows)
by_type = collections.Counter(r.get('类型', '') for r in confirmed)

now = datetime.datetime.now().strftime('%Y-%m-%dT%H:%M:%S+08:00')
result = {
    'generated_at': now,
    'source_file': os.path.basename(SRC),
    'total_rows': len(rows),
    'confirmed_count': len(confirmed),
    'pending_count': len(rows) - len(confirmed),
    'by_status': {k: v for k, v in by_status.items() if k},
    'confirmed_by_type': dict(by_type),
    'confirmed_items': [{
        'id': r.get('缺口ID', ''), 'type': r.get('类型', ''),
        'student': r.get('学生', ''), 'challenge': r.get('挑战', ''),
        'status': r.get('确认状态', ''), 'by': r.get('确认人', ''),
        'date': r.get('确认日期', ''), 'note': r.get('备注', ''),
    } for r in confirmed],
    'note': '已确认项是人工核对结果，不作为「本机有文件」的证据，只用于把待确认清单变成可闭环的核对记录。',
}
with open(os.path.join(OUT, 'feedback.json'), 'w', encoding='utf-8') as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

L = [
    '# 李瑞翔_C6A 反馈核对汇总', '',
    '> 生成时间：%s ｜ 由 `apply_feedback.py` 读取人工填写的待确认清单生成。' % now, '',
    '| 指标 | 数量 |', '|---|---:|',
    '| 清单总条数 | %d |' % result['total_rows'],
    '| 已确认 | %d |' % result['confirmed_count'],
    '| 待确认 | %d |' % result['pending_count'],
    '',
    '## 确认状态分布', '', '| 状态 | 条数 |', '|---|---:|',
]
L += ['| %s | %d |' % (k, v) for k, v in sorted(result['by_status'].items(), key=lambda x: -x[1])]
L += ['', '## 已确认明细', '']
if confirmed:
    L += ['| 缺口ID | 类型 | 学生 | 挑战 | 确认状态 | 确认人 | 日期 |', '|---|---|---|---|---|---|---|']
    L += ['| %s | %s | %s | %s | %s | %s | %s |' % (
        r.get('缺口ID', ''), r.get('类型', ''), r.get('学生', ''), r.get('挑战', ''),
        r.get('确认状态', ''), r.get('确认人', ''), r.get('确认日期', '')) for r in confirmed]
else:
    L += ['（还没有人填写确认状态。把 CSV 发群里核对后，在「确认状态」列填 '
          '`已确认已提交` / `确认未交` / `不适用`，再运行本脚本。）']
L += ['', '## 说明', '',
      '- 已确认项是**人工核对结果**，不等于「本机已扫到文件」，不参与齐全率计算。',
      '- 重跑 `run_all.py` 时，审计引擎会读 `feedback.json`，在报告与网站显示已确认数。',
      '- 待确认清单里已填的内容会被保留，不会被覆盖。',
      '- 全程本地文件读写，不联网、不往外发数据。']
with open(os.path.join(ROOT, '李瑞翔_C6A_反馈汇总.md'), 'w', encoding='utf-8') as f:
    f.write('\n'.join(L) + '\n')

print('清单 %d 条，已确认 %d 条，待确认 %d 条' % (
    result['total_rows'], result['confirmed_count'], result['pending_count']))
print('状态分布：', dict(by_status))
print('已写出 feedback.json 与 李瑞翔_C6A_反馈汇总.md')
