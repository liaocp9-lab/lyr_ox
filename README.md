# 📚 lyr_ox — 轻量级间隔重复背单词

> 一个用 Streamlit 写的个人向背单词 Web 应用，自带间隔重复算法、多用户支持、本地 SQLite 存储。
> 开箱即用，单文件数据库，能跑在你自己的笔记本上。

[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://github.com/liaocp9-lab/lyr_ox)
[![Streamlit](https://img.shields.io/badge/streamlit-1.40%2B-ff4b4b)](https://github.com/liaocp9-lab/lyr_ox)
[![License](https://img.shields.io/badge/license-MIT-green)](https://github.com/liaocp9-lab/lyr_ox/blob/main/LICENSE)
[![Tests](https://img.shields.io/badge/tests-pytest-orange)](https://github.com/liaocp9-lab/lyr_ox/actions)
[![Algorithm](https://img.shields.io/badge/algorithm-SM--2-purple)](https://github.com/liaocp9-lab/lyr_ox)
[![CI](https://github.com/liaocp9-lab/lyr_ox/actions/workflows/test.yml/badge.svg)](https://github.com/liaocp9-lab/lyr_ox/actions)
[![Lint](https://github.com/liaocp9-lab/lyr_ox/actions/workflows/lint.yml/badge.svg)](https://github.com/liaocp9-lab/lyr_ox/actions)
[![codecov](https://codecov.io/gh/liaocp9-lab/lyr_ox/graph/badge.svg)](https://codecov.io/gh/liaocp9-lab/lyr_ox)

---

## 🖼️ 预览

### 用户档案
![档案页](docs/screenshots/01-profile.png)

### 词库管理
![词库页](docs/screenshots/02-decks.png)

### 学习主流程
![学习页](docs/screenshots/03-study.png)

### 统计复盘
![统计页](docs/screenshots/04-stats.png)

---

## ✨ 特性

- 🧠 **自实现 SM-2 调度器** —— 经典的间隔重复算法（Anki 同款），每张卡按评分动态调整下次复习时间
- 👥 **多用户** —— 每个用户独立的复习进度与历史记录，共享同一份词库
- 🗂️ **词库管理** —— 内置 CET-4 / CET-6 / 考研词库（约 1.3 万词），支持 JSON 上传自定义词库
- 📖 **键盘流操作** —— 空格翻面 / `1`~`4` 评分，全程不用鼠标
- 📊 **统计复盘** —— 累计复习、今日复习、记忆保留率、近 14 天热力图、词库进度表
- 📤 **学习记录导出** —— 一键导出 CSV（带 BOM，Excel 打开中文不乱码）
- 💾 **零依赖部署** —— SQLite 单文件数据库，不需要额外的服务
- ✅ **测试覆盖** —— 调度器、Service 层、迁移路径都有单测

---

## 🚀 快速开始

```bash
# 1. 克隆
git clone https://github.com/liaocp9-lab/lyr_ox.git
cd lyr_ox

# 2. 安装依赖（仅两个：streamlit + pytest）
pip install -r requirements.txt

# 3. 启动
streamlit run app.py
```

浏览器自动打开 <http://localhost:8501>，首次使用流程：

1. 进入 **「档案」** 页创建一个用户
2. 进入 **「词库」** 页导入一个内置词库（CET-4 / CET-6 / 考研）
3. 进入 **「学习」** 页开始背单词

> 数据存在 `data/vocab.db`，要重置就删掉这个文件。

---

## 🏗️ 架构

```
┌─────────────────────────────────────────────────────┐
│  Streamlit UI  (ui/*.py)                            │
│  ├─ profile   用户档案                              │
│  ├─ decks     词库管理（导入 / 查看 / 删除）        │
│  ├─ study     学习主流程（卡片 + 键盘快捷键）       │
│  └─ stats     统计 + CSV 导出                       │
└──────────────────────┬──────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────┐
│  StudyService  (vocab/service.py)                   │
│  编排层：session 组装、评分→调度→持久化、聚合统计   │
└──────────┬───────────────────────────┬──────────────┘
           │                           │
           ▼                           ▼
┌──────────────────────┐    ┌─────────────────────────┐
│  SQLiteRepository    │    │  SM2Scheduler           │
│  (vocab/repository.py)│    │  (vocab/scheduler.py)   │
│  5 张表 + 索引       │    │  BaseScheduler 抽象     │
└──────────────────────┘    └─────────────────────────┘
```

### 模块职责

| 模块 | 作用 |
|------|------|
| `vocab/models.py` | 数据契约：`User / Deck / Card / CardState / ReviewLog` + `Rating` 枚举 |
| `vocab/repository.py` | 数据访问层，所有 SQL 都在这里，附带老库自动迁移 |
| `vocab/service.py` | 业务编排层，UI 唯一打交道的地方 |
| `vocab/scheduler.py` | SM-2 算法实现，`BaseScheduler` 抽象便于换 FSRS |
| `vocab/importer.py` | JSON 词库导入与校验 |
| `vocab/exporter.py` | 学习记录 CSV 导出 |
| `tools/build_seeds.py` | 把原始词表（kajweb/dict）转换为种子词库 |
| `ui/*.py` | Streamlit 页面，纯展示层 |

### 数据模型要点

```text
users (id, name, created_at, daily_new_limit)
decks (id, name, description, created_at)
cards (id, deck_id, word, phonetic, definition, example, tags)
card_states (card_id, user_id, ease_factor, interval_days,
             repetitions, lapses, due_at, last_reviewed_at)
review_logs (id, user_id, card_id, rating, reviewed_at, time_spent_ms)
```

- `card_states` 用 `(card_id, user_id)` 做联合主键 —— 一张卡对每个用户是独立的学习状态
- 这意味着多用户可以共享同一份词库，但复习进度互不干扰
- 删用户会自动级联清理 `card_states` 和 `review_logs`

---

## 🧠 SM-2 调度器

`vocab/scheduler.py` 实现了经典的 SuperMemo-2 算法：

| 评分 | interval 更新 | ease 更新 | 备注 |
|------|--------------|----------|------|
| AGAIN (0) | 10 分钟 | −0.20 | lapses +1，reps 归零 |
| HARD  (1) | max(旧 × 1.2, 1) | −0.15 | |
| GOOD  (2) | 新卡=1 天 / 旧卡 × ease | 不变 | |
| EASY  (3) | 新卡=3 天 / 旧卡 × ease × 1.3 | +0.15 | |

- `ease_factor` 下限 1.3，`interval_days` 上限 365
- `BaseScheduler` 是抽象基类，方便以后接入 FSRS 等更现代的算法

---

## 📦 内置词库

| 词库 | 词条数 | 来源 |
|------|-------|------|
| CET-4 全量 | ~4,500 | kajweb/dict |
| CET-6 全量 | ~4,000 | kajweb/dict |
| 考研全量 | ~5,000 | kajweb/dict |

> `.tmp_dict/` 是构建种子时的中间文件，不影响运行。

如果想自己转换新词表：

```bash
# 把原始 JSON 放到 .tmp_dict/<BOOK>/ 目录下
python tools/build_seeds.py --src .tmp_dict --out data/seeds
```

---

## ⌨️ 键盘快捷键（学习页）

| 按键 | 作用 |
|------|------|
| `Space` | 翻面 / 翻面后视为「良好」 |
| `1` | 😵 忘记 |
| `2` | 🤔 困难 |
| `3` | 🙂 良好 |
| `4` | 😎 简单 |

---

## 🧪 测试

```bash
pytest                    # 跑全部测试
pytest -v                 # 详细输出
pytest tests/test_scheduler.py   # 单跑调度器
```

测试覆盖：

- ✅ SM-2 调度的 4 档评分行为
- ✅ ease 因子下限保护
- ✅ interval 上限保护（一年）
- ✅ 导入 + 学习闭环
- ✅ 忘卡到期回流
- ✅ 重复词库名拦截
- ✅ importer 字段校验
- ✅ 删用户级联清理
- ✅ `daily_new_limit` 配置生效
- ✅ 老库 schema 自动迁移

---

## 🛣️ Roadmap

这是个人练手项目，以下是想到但还没做的方向：

- [ ] **FSRS v4 调度器** —— 2024+ 主流算法，Anki 默认；抽象层已经预留
- [ ] **复习热力图** —— GitHub 风格的年度活动图
- [ ] **听写模式** —— 看释义写英文，反向训练
- [ ] **撤销/重做** —— 手滑评分后 5 分钟内可改
- [ ] **PWA 化** —— 加 manifest + service worker，手机当主入口
- [ ] **跨设备同步** —— 后端换成 S3 / Cloudflare R2
- [ ] **mypy --strict + ruff** —— 全仓类型与风格统一
- [ ] **GitHub Actions CI** —— push 触发 pytest + coverage
- [ ] **DuckDB 存储** —— 统计查询更快，逻辑不用改

---

## 🤔 设计决策

### 为什么自实现 SM-2 而不是直接用 Anki？
Anki 是个桌面应用，不能嵌进 Streamlit；它的算法又很简单（约 30 行），手写一份能完全掌握参数调优空间，也方便以后换成 FSRS。

### 为什么 `card_states` 用 `(card_id, user_id)` 联合主键？
- 词库（`cards`）是公共资源，学习状态（`card_states`）是用户私有数据 —— 这俩生命周期本来就不同
- 联合主键天然阻止了同一张卡被一个用户学习两次的脏数据
- 删用户级联时一步到位

### 为什么用 Streamlit 而不是一个真正的前后端分离架构？
- 一个人用的工具，分离架构是过度工程
- Streamlit 的 `st.session_state` 足够管理学习流程状态
- 未来如果要扩展 API / 移动端，把 `StudyService` 暴露成 FastAPI 路由即可，业务层零改动

### 为什么 `service` 层单独存在？
- 让 UI 不直接碰 Repository，避免 SQL 散落各处
- 让单测可以 mock Repo 来覆盖业务逻辑（`tests/test_service.py` 就是这么做的）
- 未来加缓存、加事件总线都在这一层加

---

## 📁 目录结构

```
lyr_ox/
├── app.py                 # Streamlit 入口
├── conftest.py            # pytest 配置
├── requirements.txt
├── data/
│   ├── vocab.db           # SQLite 数据库（运行后生成）
│   └── seeds/             # 内置词库 JSON
├── docs/
│   └── screenshots/       # README 截图
├── tools/
│   └── build_seeds.py     # 种子词库构建工具
├── vocab/                 # 业务核心
│   ├── models.py
│   ├── repository.py
│   ├── service.py
│   ├── scheduler.py
│   ├── importer.py
│   └── exporter.py
├── ui/                    # Streamlit 页面
│   ├── profile.py
│   ├── decks.py
│   ├── study.py
│   └── stats.py
└── tests/                 # 单元测试
    ├── test_scheduler.py
    └── test_service.py
```

---

## 📄 License

MIT
