# -*- coding: utf-8 -*-
"""C6A Step 2：由 submissions.json 生成多 Sheet Excel 报表。
用法：python build_report.py
"""
import os, json
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.chart import BarChart, PieChart, Reference
from openpyxl.formatting.rule import CellIsRule
from openpyxl.utils import get_column_letter

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.normpath(os.path.join(BASE, '..', '李瑞翔_C6A_data', 'submissions.json'))
OUT = os.path.normpath(os.path.join(BASE, '..', '李瑞翔_C6A_report.xlsx'))
D = json.load(open(DATA, encoding='utf-8'))
RECS, INS, META = D['records'], D['insights'], D['meta']

NAVY = '1F3A5F'; BLUE = '2E6FB7'; LIGHT = 'EAF1F8'; RED = 'FCE4E4'
GREEN = 'E3F3E8'; YELLOW = 'FFF3D6'; GRAY = 'F2F2F2'; WHITE = 'FFFFFF'
THIN = Side(style='thin', color='D6DFE8')
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
STATUS_CN = {'complete': '完整', 'partial': '部分', 'missing': '无本地记录'}
QSTATUS_CN = {'pass': '初评通过', 'review': '待人工确认', 'fail': '初评不通过', 'unknown': '无法初评'}
QSTATUS_FILL = {'pass': GREEN, 'review': YELLOW, 'fail': RED, 'unknown': GRAY}


def title(ws, text, span=8):
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=span)
    c = ws.cell(1, 1, text)
    c.font = Font(name='微软雅黑', size=15, bold=True, color=WHITE)
    c.fill = PatternFill('solid', fgColor=NAVY)
    c.alignment = Alignment(vertical='center')
    ws.row_dimensions[1].height = 30


def note(ws, text, row, span=8):
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=span)
    c = ws.cell(row, 1, text)
    c.font = Font(name='微软雅黑', size=9, color='666666', italic=True)
    c.alignment = Alignment(wrap_text=True, vertical='center')
    ws.row_dimensions[row].height = 30


def header(ws, row, cols):
    for i, h in enumerate(cols, 1):
        c = ws.cell(row, i, h)
        c.font = Font(name='微软雅黑', size=10, bold=True, color=WHITE)
        c.fill = PatternFill('solid', fgColor=BLUE)
        c.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        c.border = BORDER
    ws.row_dimensions[row].height = 28


def body(ws, start, rows, widths=None, wrap_cols=()):
    for ri, row in enumerate(rows, start):
        for ci, v in enumerate(row, 1):
            c = ws.cell(ri, ci, v)
            c.font = Font(name='微软雅黑', size=10)
            c.border = BORDER
            c.alignment = Alignment(vertical='center', wrap_text=(ci in wrap_cols))
            if ri % 2 == 0:
                c.fill = PatternFill('solid', fgColor='F7FAFD')
    if widths:
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = ws.cell(start, 1)


wb = Workbook()

# ---------- 1. 总览 ----------
ws = wb.active
ws.title = '总览'
title(ws, 'Elite 20 提交数据仪表盘 · 总览', 12)
note(ws, '口径：数据来自本机可见文件；缺失=本地未发现对应必填文件，不等于没有提交。时间取文件最后修改时间。', 2, 12)
_qq = INS.get('quality_precheck', {}).get('counts', {})
kpis = [
    ('真实记录', INS['real_records']), ('模拟记录', INS['mock_records']),
    ('覆盖学生（真实）', len(INS['students_real'])), ('覆盖挑战', len(INS['challenges_covered'])),
    ('必填项齐全率', '%.1f%%' % (100 * INS['overall_completeness'])),
    ('完全齐全记录', INS['status_counts'].get('complete', 0)),
    ('质量初评通过', _qq.get('pass', 0)), ('质量待确认', _qq.get('review', 0)),
    ('初评平均分', INS.get('quality_precheck', {}).get('average_score', '—')),
]
for i, (k, v) in enumerate(kpis):
    col = 1 + (i % 3) * 3
    row = 4 + (i // 3) * 3
    ws.merge_cells(start_row=row, start_column=col, end_row=row, end_column=col + 1)
    c = ws.cell(row, col, k)
    c.font = Font(name='微软雅黑', size=10, color='FFFFFF')
    c.fill = PatternFill('solid', fgColor=BLUE)
    c.alignment = Alignment(horizontal='center')
    ws.merge_cells(start_row=row + 1, start_column=col, end_row=row + 1, end_column=col + 1)
    c2 = ws.cell(row + 1, col, v)
    c2.font = Font(name='微软雅黑', size=18, bold=True, color=NAVY)
    c2.fill = PatternFill('solid', fgColor=LIGHT)
    c2.alignment = Alignment(horizontal='center')

# 学生 × 挑战矩阵
challenges = list(D['challenges'].keys())
students = INS['students_real']
maprec = {(r['student'], r['challenge']): r for r in RECS}
mhead = 13  # 9 个 KPI 占 3 行（4-5 / 7-8 / 10-11），表头从 13 行开始
header(ws, mhead, ['学生'] + challenges + ['齐全率'])
matrix_rows = []
for s in students:
    row = ['%s' % s]
    total_rate = []
    for cid in challenges:
        r = maprec.get((s, cid))
        if not r:
            row.append('—')
        elif r['status'] == 'complete':
            row.append('✅')
        elif r['status'] == 'partial':
            row.append('⚠️')
        else:
            row.append('❌')
        if r:
            total_rate.append(r['completeness'])
    row.append(round(sum(total_rate) / len(total_rate), 2) if total_rate else 0)
    matrix_rows.append(row)
body(ws, mhead + 1, matrix_rows, widths=[22] + [8] * len(challenges) + [10])
for ri in range(mhead + 1, mhead + 1 + len(matrix_rows)):
    for ci in range(2, 2 + len(challenges)):
        c = ws.cell(ri, ci)
        c.alignment = Alignment(horizontal='center')
        v = c.value
        c.fill = PatternFill('solid', fgColor=GREEN if v == '✅' else (YELLOW if v == '⚠️' else (RED if v == '❌' else GRAY)))

# 状态统计 + 图表数据
srow = mhead + len(matrix_rows) + 3
header(ws, srow, ['状态', '记录数'])
status_rows = [[STATUS_CN[k], INS['status_counts'].get(k, 0)] for k in ('complete', 'partial', 'missing')]
body(ws, srow + 1, status_rows)
bar = BarChart()
bar.type = 'col'
bar.title = '真实记录状态分布'
bar.y_axis.title = '记录数'
bar.height, bar.width = 7, 12
bar.add_data(Reference(ws, min_col=2, min_row=srow, max_row=srow + 3), titles_from_data=True)
bar.set_categories(Reference(ws, min_col=1, min_row=srow + 1, max_row=srow + 3))
bar.legend = None
ws.add_chart(bar, 'H%d' % srow)

# ---------- 2. 按学生 ----------
ws = wb.create_sheet('按学生')
title(ws, '按学生查看全部提交记录', 9)
cols = ['学生', '挑战', '挑战名称', '来源', '状态', '齐全率', '文件数', '时间(代理)', '缺失项']
header(ws, 3, cols)
rows = [[r['student'], r['challenge'], r['challenge_title'], '/'.join(r['source_labels']),
         STATUS_CN[r['status']], r['completeness'], len(r['files']), r['submitted_at_proxy'],
         ' | '.join(r['missing'])] for r in sorted(RECS, key=lambda x: (x['student'], x['challenge']))]
body(ws, 4, rows, widths=[18, 8, 28, 20, 12, 10, 9, 22, 45], wrap_cols=(9,))
ws.auto_filter.ref = 'A3:I%d' % (3 + len(rows))
ws.conditional_formatting.add('F4:F%d' % (3 + len(rows)),
    CellIsRule(operator='lessThan', formula=['0.6'], fill=PatternFill('solid', fgColor=RED)))

# ---------- 3. 按挑战 ----------
ws = wb.create_sheet('按挑战')
title(ws, '按挑战查看全班提交情况', 9)
header(ws, 3, cols)
rows = [[r['student'], r['challenge'], r['challenge_title'], '/'.join(r['source_labels']),
         STATUS_CN[r['status']], r['completeness'], len(r['files']), r['submitted_at_proxy'],
         ' | '.join(r['missing'])] for r in sorted(RECS, key=lambda x: (x['challenge'], x['student']))]
body(ws, 4, rows, widths=[18, 8, 28, 20, 12, 10, 9, 22, 45], wrap_cols=(9,))
ws.auto_filter.ref = 'A3:I%d' % (3 + len(rows))

# ---------- 4. 时间线 ----------
ws = wb.create_sheet('时间线')
title(ws, '全部提交记录时间线（按代理时间倒序）', 8)
header(ws, 3, ['时间(代理)', '学生', '挑战', '状态', '齐全率', '文件数', '来源', '备注'])
rows = [[r['submitted_at_proxy'], r['student'], r['challenge'], STATUS_CN[r['status']],
         r['completeness'], len(r['files']), '/'.join(r['source_labels']), r['notes']]
        for r in sorted(RECS, key=lambda x: x['submitted_at_proxy'], reverse=True)]
body(ws, 4, rows, widths=[22, 18, 8, 12, 10, 9, 20, 38], wrap_cols=(8,))

# ---------- 5. 缺失项 ----------
ws = wb.create_sheet('缺失项')
title(ws, '缺失必填项清单（红色=需补交）', 7)
note(ws, '缺失只代表本机扫描时没找到对应文件；请与本人或群文件核对后再判断。', 2, 7)
header(ws, 3, ['学生', '挑战', '状态', '齐全率', '缺失必填项', '来源', '时间(代理)'])
missing_recs = [r for r in RECS if r['missing']]
rows = [[r['student'], r['challenge'], STATUS_CN[r['status']], r['completeness'],
         ' | '.join(r['missing']), '/'.join(r['source_labels']), r['submitted_at_proxy']]
        for r in sorted(missing_recs, key=lambda x: x['completeness'])]
body(ws, 4, rows, widths=[18, 8, 12, 10, 50, 20, 22], wrap_cols=(5,))
for ri in range(4, 4 + len(rows)):
    ws.cell(ri, 5).fill = PatternFill('solid', fgColor=RED)
    ws.cell(ri, 5).font = Font(name='微软雅黑', size=10, color='9C1C1C', bold=True)
ws.auto_filter.ref = 'A3:G%d' % (3 + len(rows))

# ---------- 6. 洞察 ----------
ws = wb.create_sheet('洞察')
title(ws, '从数据得到的结论（有据可查）', 8)
ws.cell(3, 1, '结论').font = Font(name='微软雅黑', bold=True, color=WHITE)
ws.cell(3, 1).fill = PatternFill('solid', fgColor=BLUE)
for i, c in enumerate(INS['conclusions'], 4):
    ws.merge_cells(start_row=i, start_column=1, end_row=i, end_column=8)
    cell = ws.cell(i, 1, '• ' + c)
    cell.font = Font(name='微软雅黑', size=10)
    cell.alignment = Alignment(wrap_text=True, vertical='center')
    ws.row_dimensions[i].height = 30
r0 = 5 + len(INS['conclusions'])
header(ws, r0, ['缺失项', '人次'])
body(ws, r0 + 1, [[x['label'], x['count']] for x in INS['missing_frequency']])
r1 = r0 + len(INS['missing_frequency']) + 3
header(ws, r1, ['月份', '记录数'])
body(ws, r1 + 1, [[x['month'], x['count']] for x in INS['monthly_counts']])
pie = PieChart()
pie.title = '缺失项分布'
pie.height, pie.width = 7, 11
pie.add_data(Reference(ws, min_col=2, min_row=r0, max_row=r0 + len(INS['missing_frequency'])), titles_from_data=True)
pie.set_categories(Reference(ws, min_col=1, min_row=r0 + 1, max_row=r0 + len(INS['missing_frequency'])))
ws.add_chart(pie, 'D%d' % r0)

# ---------- 7. 质量初评 ----------
ws = wb.create_sheet('质量初评')
title(ws, 'C4A 四维质量初评（规则层初判，非终判）', 10)
note(ws, '规则来自 C4A 的 c4_rubric.yaml：可复用/可执行/可验证/IO明确，每项 0–2 分，合计 0–8。只读文件信号，不读语义；二进制内容无法初评。', 2, 10)
qs = INS.get('quality_precheck', {})
qc = qs.get('counts', {})
qrow = 4
header(ws, qrow, ['初评状态', '真实记录数', '说明'])
body(ws, qrow + 1, [
    ['初评通过', qc.get('pass', 0), '四项均不低于部分达标，且总分≥6'],
    ['待人工确认', qc.get('review', 0), '有维度未达标或总分在 2–5'],
    ['初评不通过', qc.get('fail', 0), '总分≤1，建议优先复核'],
    ['无法初评', qc.get('unknown', 0), '没有可读文本（纯图片/视频等），不代表质量差'],
], widths=[18, 14, 52])
for ri in range(qrow + 1, qrow + 5):
    ws.cell(ri, 1).fill = PatternFill('solid', fgColor=QSTATUS_FILL[
        ['pass', 'review', 'fail', 'unknown'][ri - qrow - 1]])

hrow = qrow + 6
header(ws, hrow, ['学生', '挑战', '来源', '初评状态', '初评分', '可复用', '可执行', '可验证', 'IO明确', '未达标维度'])
qrows = []
for r in sorted(RECS, key=lambda x: (x['quality_precheck']['score'], x['student'])):
    qp = r['quality_precheck']
    d = qp['dimensions']
    qrows.append([r['student'], r['challenge'], r['source_type'], qp['status_cn'], qp['score'],
                  d['reusable']['grade'], d['executable']['grade'], d['verifiable']['grade'],
                  d['clear_io']['grade'], ' | '.join(qp['weak_dimensions']) or '—'])
body(ws, hrow + 1, qrows, widths=[18, 8, 10, 14, 10, 9, 9, 9, 9, 24])
for ri in range(hrow + 1, hrow + 1 + len(qrows)):
    v = ws.cell(ri, 4).value
    key = next((k for k, cn in QSTATUS_CN.items() if cn == v), 'unknown')
    ws.cell(ri, 4).fill = PatternFill('solid', fgColor=QSTATUS_FILL[key])
    for ci in range(6, 10):
        g = ws.cell(ri, ci).value
        ws.cell(ri, ci).fill = PatternFill('solid', fgColor=GREEN if g == 2 else (YELLOW if g == 1 else RED))
        ws.cell(ri, ci).alignment = Alignment(horizontal='center')
ws.auto_filter.ref = 'A%d:J%d' % (hrow, hrow + len(qrows))

# ---------- 8. 覆盖缺口（数据完整性：正面回答「遗漏了吗」） ----------
AUD = D.get('audit') or {}
COV = AUD.get('coverage') or {}
GAPS = AUD.get('gaps') or {}
NAM = AUD.get('naming') or {}
FB = AUD.get('feedback') or {}
if COV:
    ws = wb.create_sheet('覆盖缺口')
    title(ws, '数据覆盖缺口审计：预期全集 vs 实际覆盖', 8)
    note(ws, '名义班级规模只用于说明覆盖边界，绝不参与完成率计算；「未识别名额」是数据源缺口，不等于同学没提交，且不编造姓名。', 2, 8)
    header(ws, 4, ['覆盖指标', '数值', '口径说明'])
    body(ws, 5, [
        ['课程名义规模', COV['nominal_class_size'], COV['nominal_size_source']],
        ['定义挑战数', COV['challenges_defined'], 'config.json 中已配置必填清单的挑战'],
        ['有本地记录的挑战', COV['challenges_covered'], '覆盖率 %.0f%%' % (100 * COV['challenge_coverage_rate'])],
        ['零覆盖挑战', len(COV['zero_coverage_challenges']),
         '、'.join(x['challenge'] for x in COV['zero_coverage_challenges']) or '无'],
        ['本机识别署名主体', COV['students_identified'], '、'.join(COV['students_identified_names'])],
        ['未识别名额', COV['unidentified_slots'], '数据源缺口，不点名、不编造'],
        ['真实提交记录', COV['cells_with_records'], '完成率的真实分母'],
        ['理论格位(仅参考)', COV['theoretical_cells'], '名义人数 × 挑战数，不用于算完成率'],
        ['名册已配置', '是' if COV['roster_configured'] else '否', '填 roster.csv 后可自动点出名单内零记录的人'],
    ], widths=[22, 14, 70], wrap_cols=(3,))
    r = 5 + 9 + 2
    header(ws, r, ['缺口类型', '条数'])
    body(ws, r + 1, [[x['label'], x['count']] for x in GAPS.get('by_type', [])])
    r2 = r + len(GAPS.get('by_type', [])) + 3
    header(ws, r2, ['缺口ID', '类型', '学生', '挑战', '说明', '建议动作'])
    grows = [[g['id'], g['label'], g['student'], g['challenge'], g['detail'], g['action']]
             for g in GAPS.get('items', [])]
    body(ws, r2 + 1, grows, widths=[10, 22, 16, 12, 60, 60], wrap_cols=(5, 6))
    for ri in range(r2 + 1, r2 + 1 + len(grows)):
        ws.cell(ri, 5).fill = PatternFill('solid', fgColor=YELLOW)
    note(ws, '逐条明细同时导出到 coverage_gaps.csv 与根目录「李瑞翔_C6A_待确认清单.csv」，可直接发群核对。',
         r2 + len(grows) + 2, 8)

# ---------- 9. 命名校验（Level 4 校验引擎） ----------
if NAM:
    ws = wb.create_sheet('命名校验')
    title(ws, '命名规范校验：先界定作用域，再检查', 8)
    note(ws, NAM['note'], 2, 8)
    header(ws, 4, ['指标', '数值', '说明'])
    body(ws, 5, [
        ['库存文件总数', NAM['total_files_scanned'], 'file_inventory.csv 全部文件'],
        ['排除（非提交物）', NAM['excluded_out_of_scope'], '官方材料/项目内部生成物/提交包内部文件'],
        ['纳入校验的提交物', NAM['total_in_scope'], '命中必填项或带 姓名_C挑战_ 前缀的顶层交付物'],
        ['命名合规', NAM['compliant'], '符合 姓名_C挑战_描述.ext'],
        ['命名不合规', NAM['violations'], '见下方明细'],
        ['合规率', '%.1f%%' % (100 * NAM['compliance_rate']), '合规数 / 纳入校验数'],
        ['命名规则', NAM['rule'], NAM['scope_rule']],
    ], widths=[22, 16, 76], wrap_cols=(3,))
    r = 5 + 7 + 2
    header(ws, r, ['排除原因', '文件数'])
    body(ws, r + 1, [[x['reason'], x['count']] for x in NAM.get('excluded_reasons', [])],
         widths=[46, 14])
    r2 = r + len(NAM.get('excluded_reasons', [])) + 3
    header(ws, r2, ['不合规原因', '数量'])
    body(ws, r2 + 1, [[x['reason'], x['count']] for x in NAM.get('by_reason', [])],
         widths=[52, 14])
    r3 = r2 + max(1, len(NAM.get('by_reason', []))) + 3
    header(ws, r3, ['文件名', '学生', '挑战', '违规原因', '修改建议', '相对路径'])
    nrows = [[i['filename'], i['student'], i['challenge'], i['reason'], i['suggestion'], i['relative_path']]
             for i in NAM.get('issues', [])]
    body(ws, r3 + 1, nrows, widths=[30, 14, 10, 40, 48, 50], wrap_cols=(4, 5, 6))
    for ri in range(r3 + 1, r3 + 1 + len(nrows)):
        ws.cell(ri, 1).fill = PatternFill('solid', fgColor=RED)

# 反馈闭环状态写进口径说明前的一张小表
if FB:
    ws = wb.create_sheet('反馈闭环')
    title(ws, '待确认清单与人工核对状态（下一期可复用）', 6)
    note(ws, FB['note'], 2, 6)
    header(ws, 4, ['指标', '数值', '说明'])
    body(ws, 5, [
        ['待确认清单条数', FB['template_rows'], FB['file']],
        ['已确认', FB['applied_count'], '人工核对结果，不参与齐全率计算'],
        ['待确认', FB['pending_count'], ''],
        ['已确认已提交', FB['confirmed_submitted'], ''],
        ['确认未交', FB['confirmed_missing'], ''],
        ['工作流', '', FB['workflow']],
        ['口径提醒', '', FB['note_manual_only']],
    ], widths=[20, 16, 86], wrap_cols=(3,))

# ---------- 10. 口径说明 ----------
ws = wb.create_sheet('口径说明')
title(ws, '数据口径与使用须知', 6)
items = [
    ('生成时间', META['generated_at']), ('生成脚本', META['generator']),
    ('时间口径', META['time_basis']), ('学生口径', META['student_basis']),
    ('小组口径', META['group_rule']), ('去重口径', META['dedup_rule']),
    ('缺失口径', META['missing_rule']), ('样本口径', META['mock_rule']),
    ('质量分', 'C4A 综合分，仅 6 条 C4 记录有值，含模拟样本，仅供参考'),
    ('质量初评', META.get('quality_precheck_rule', '')),
    ('覆盖审计口径', (COV or {}).get('coverage_note', '未运行 audit_engine.py')),
    ('缺口口径', (GAPS or {}).get('note', '')),
    ('命名校验作用域', (NAM or {}).get('scope_rule', '')),
    ('反馈闭环', (FB or {}).get('note', '')),
    ('审计红线', '；'.join(AUD.get('red_lines', []))),
    ('扫描源', '；'.join(META['scan_roots'])),
]
for i, (k, v) in enumerate(items, 3):
    ws.cell(i, 1, k).font = Font(name='微软雅黑', bold=True, color=NAVY)
    ws.cell(i, 1).fill = PatternFill('solid', fgColor=LIGHT)
    ws.merge_cells(start_row=i, start_column=2, end_row=i, end_column=6)
    c = ws.cell(i, 2, v)
    c.font = Font(name='微软雅黑', size=10)
    c.alignment = Alignment(wrap_text=True, vertical='center')
    ws.row_dimensions[i].height = 32
ws.column_dimensions['A'].width = 16
for col in 'BCDEF':
    ws.column_dimensions[col].width = 18

wb.save(OUT)
print('已生成 Excel：', OUT)
print('Sheet：', '、'.join(wb.sheetnames))
