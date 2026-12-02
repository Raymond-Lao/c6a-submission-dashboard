# -*- coding: utf-8 -*-
"""C6A 一键刷新全部产物：扫描 -> 审计 -> Excel -> 网站 -> 周报。
用法：python run_all.py
用当前解释器运行子进程，换电脑不需要改路径。
注：apply_feedback.py 是人工填完确认清单后才手动跑的，不进自动流程。
"""
import os, sys, subprocess

BASE = os.path.dirname(os.path.abspath(__file__))
STEPS = ['scan_submissions.py', 'audit_engine.py', 'build_report.py',
         'build_dashboard.py', 'weekly_digest.py']

print('=' * 56)
print('C6A 全流程刷新开始')
print('=' * 56)
for s in STEPS:
    p = os.path.join(BASE, s)
    print('\n>>> 运行', s)
    r = subprocess.run([sys.executable, p], cwd=BASE)
    if r.returncode != 0:
        print('!! 失败：', s, '退出码', r.returncode)
        sys.exit(r.returncode)
print('\n' + '=' * 56)
print('全部完成。打开 ../李瑞翔_C6A_dashboard/index.html 查看结果。')
print('=' * 56)
