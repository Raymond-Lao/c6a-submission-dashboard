# 李瑞翔_C6A 部署说明

> 对应 CHALLENGE.md Level 3「部署说明」+ Level 4「技术文档 / GitHub repo」。
> 本系统**默认完全离线运行**，不强制部署、不强制联网、不上传任何数据。
> 下面全部是**手动步骤**，没有常驻脚本、没有后台服务、没有自动上传。

---

## 0. 最简单的"部署"：不用部署

双击 `李瑞翔_C6A_dashboard/index.html` 即可。

- `index.html` 通过相对路径读同目录的 `data.js`，不请求任何 CDN、不调任何接口；
- 所以拷到 U 盘、发给同学、离线打开都能用；
- 唯一限制：Chrome 对 `file://` 下的本地文件链接有安全限制，点击文件名可能不会真的打开原文件（数据本身完整可见）。若需要文件链接真正可点，用第 2 节的本地静态服务。

---

## 1. 交付给别人：打包成一个文件夹

把下面这些**原样复制**到一个文件夹，压缩成 zip 发给对方即可（顺序无关）：

```
李瑞翔_C6A_dashboard/          ← 网站（必需，index.html + data.js 两个文件要在同一目录）
李瑞翔_C6A_report.xlsx         ← Excel 报表
李瑞翔_C6A_data/               ← 结构化数据
李瑞翔_C6A_screenshots/        ← 运行截图
李瑞翔_C6A_README.md           ← 总入口
李瑞翔_C6A_教学说明.md
李瑞翔_C6A_部署说明.md
李瑞翔_C6A_自动化脚本/          ← 需要重新生成数据时才用
李瑞翔_C6A_待确认清单.csv       ← 反馈闭环
```

对方不需要 Python、不需要装任何库，只要有个浏览器就能看网站和 Excel。

---

## 2. 本地静态服务（想让文件链接可点时用）

在 `李瑞翔_C6A_dashboard` 目录里打开命令行，任选一种：

```bash
# Python 3（本机已有）
python -m http.server 8080
```

然后浏览器打开 `http://localhost:8080/index.html`。

- 只在自己电脑上监听，端口随便换，用完 `Ctrl+C` 关掉；
- 不绑定 `0.0.0.0`、不对外暴露；
- 这一步是**可选的**，不装服务也能看全部数据。

> 说明：网站里的文件链接指向本机绝对路径（如 `C:/Users/...`），换电脑后这些链接会失效。
> 这是「本地系统」的预期行为，已在教学说明里写明；数据本身、筛选、图表、导出都不受影响。

---

## 3. 换一台电脑重新生成数据

需要 Python 3 + `openpyxl`（可选 `pypdf`、`python-docx`）：

```bash
cd 李瑞翔_C6A_自动化脚本
python run_all.py
```

`run_all.py` 用当前解释器跑子进程，**不写死任何路径**，换电脑不用改代码。
要改扫描目录，编辑 `config.json` 的 `scan.roots`（支持相对路径和绝对路径）。
要加新挑战/新学生/改名册，也都只改 `config.json`，见教学说明第 3 节。

---

## 4. 关于 GitHub repo（Level 4 交付项）

**当前状态：本地代码与文档已完整就绪，但没有创建远程仓库、没有推送。**
原因：把课程作业推到公开平台属于对外发布，需要你本人确认账号、仓库名和可见性。
我不会替你决定，也不会自行往外发。

如果你决定要建，按下面手动执行即可（**以下是步骤说明，不是我执行过的操作**）：

### 4.1 准备仓库内容

建议只提交「可公开的源码与文档」，不要提交本机绝对路径、截图里的个人信息、以及 `submissions.json` 里的本机路径字段。

建议纳入：

```
李瑞翔_C6A_自动化脚本/        全部 .py + config.json
李瑞翔_C6A_dashboard/         index.html + data.js
李瑞翔_C6A_README.md
李瑞翔_C6A_方案设计.md
李瑞翔_C6A_教学说明.md
李瑞翔_C6A_部署说明.md
李瑞翔_C6A_拿来说明.md
李瑞翔_C6A_提交清单.md
李瑞翔_C6A_AI日志.md
李瑞翔_C6A_AAR.md
李瑞翔_C6A_洞察报告.md
李瑞翔_C6A_demo/
```

建议**不要**纳入（含本机绝对路径或个人信息）：

```
李瑞翔_C6A_data/file_inventory.csv    ← 含 absolute_path 本机绝对路径
李瑞翔_C6A_data/submissions.json      ← 同上；如需公开，先脱敏或只放示例数据
李瑞翔_C6A_待确认清单.csv              ← 可能含同学姓名
李瑞翔_C6A_report.xlsx                ← 含本机路径
李瑞翔_C6A_screenshots/               ← 截图可能含个人信息
```

仓库根目录放一份 `.gitignore`：

```
__pycache__/
*.pyc
~$*
.DS_Store
李瑞翔_C6A_data/file_inventory.csv
李瑞翔_C6A_data/submissions.json
李瑞翔_C6A_data/roster.csv
李瑞翔_C6A_待确认清单.csv
李瑞翔_C6A_report.xlsx
```

### 4.2 手动推送步骤

```bash
# 在准备好的仓库目录里
git init
git add .
git commit -m "C6A: submission dashboard & data pipeline"

# 在 GitHub 网页上先建好空仓库（不要勾选自动初始化 README），然后：
git remote add origin https://github.com/<你的账号>/<仓库名>.git
git branch -M main
git push -u origin main
```

需要你提供的只有两样：**账号**和**仓库名**（以及要不要设为私有）。
给我之后我可以帮你把文件按上面的白名单整理进一个干净目录，但 `git push` 这一步请你自己执行或明确授权。

### 4.3 如果不建 repo

不影响交付完整性：CHALLENGE.md 的 9 项必交物全部在本地齐全，Level 1–3 与 Level 4 的自动扫描 / 校验 / 评审集成 / 通知 / 配置化扩展都已实现。repo 只是 Level 4 交付清单里的可选加分项，且本系统是本地课程管理工具，离线使用本身就是合理设计。

---

## 5. 常见问题

| 问题 | 处理 |
|---|---|
| 打开网站一片空白 | 确认 `data.js` 和 `index.html` 在同一目录；用 Chrome/Edge，别用 IE |
| Excel 打开报「文件已损坏」 | 重跑 `python build_report.py` 重新生成 |
| 数字和文档里写的不一样 | 以 `submissions.json` 为准；文档里的数字会随每次刷新微增（本挑战产出也会被自身扫描） |
| 换了电脑文件链接点不开 | 预期行为，见第 2 节说明；数据本身不受影响 |
| 想加一个新挑战 | 改 `config.json → challenges`，重跑 `run_all.py`，代码不用动 |
| 想让系统点出「名单里谁没交」 | 把真实名单填进 `李瑞翔_C6A_data/roster.csv`，重跑 `run_all.py` |

---

## 6. 部署相关的设计取舍（写进技术文档）

1. **零依赖静态站点**：不选 React/Vue/Streamlit，因为评分场景是「评委双击本地文件」，任何需要 `npm install` 或起服务的方案都会增加失败点。
2. **数据与展示分离**：`submissions.json` 是唯一事实来源，`data.js` 由脚本生成，网站模板固定不改，避免手改前端导致数据不一致。
3. **绝对路径不外泄**：本地链接方便本人核对，但公开前必须脱敏，所以部署说明里明确列了白名单/黑名单。
4. **离线优先**：所有校验（含 C4A 四维初评、命名校验）都只读本地文件，不联网、不调模型，因此可复算、可审计。
