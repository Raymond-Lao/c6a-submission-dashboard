# -*- coding: utf-8 -*-
"""C6A Step 3：由 submissions.json 生成仪表盘前端数据 data.js。
用法：python build_dashboard.py
index.html 是固定模板，不需要重新生成；数据更新只需重跑本脚本。
"""
import os, json

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.normpath(os.path.join(BASE, '..', '李瑞翔_C6A_data', 'submissions.json'))
OUT = os.path.normpath(os.path.join(BASE, '..', '李瑞翔_C6A_dashboard', 'data.js'))

d = json.load(open(DATA, encoding='utf-8'))
with open(OUT, 'w', encoding='utf-8') as f:
    f.write('/* C6A 自动生成，请勿手改；改数据请重跑 scan_submissions.py + build_dashboard.py */\n')
    f.write('window.C6A_DATA = ')
    json.dump(d, f, ensure_ascii=False, separators=(',', ':'))
    f.write(';\n')
print('已生成仪表盘数据：', OUT)
print('记录数：', len(d['records']), '文件数：', d['file_count'])
