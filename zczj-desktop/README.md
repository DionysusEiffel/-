# 自查自纠规则程序

## 环境要求

- Windows 10/11 64位
- Python 3.11+（仅开发运行时需要）
- SQL Server ODBC Driver 17（需提前安装）
- SQL Server 数据库（本地或局域网）

## 安装依赖

```bash
pip install -r requirements.txt
```

## 首次运行前

1. **初始化数据库**：在存数数据库中执行 `docs/表结构文档.md` 中的全部初始化 SQL 脚本
2. **配置连接**：编辑 `config.ini`，填写存数数据库的连接信息（或启动程序后在设置中配置）

## 启动程序

```bash
python main.py
```

## 打包为 .exe

```bash
pip install pyinstaller
pyinstaller build.spec
```

打包完成后 `.exe` 文件位于 `dist/` 目录，可直接在无 Python 环境的 Windows 机器上运行。  
**注意**：目标机器需要已安装 `ODBC Driver 17 for SQL Server`。

## 目录结构

```
zczj-desktop/
├── main.py               # 程序入口
├── config.ini            # 数据库连接配置（不要提交密码到 Git）
├── requirements.txt      # Python 依赖
├── build.spec            # PyInstaller 打包配置
├── core/
│   ├── db_manager.py     # 数据库连接管理
│   ├── rule_engine.py    # 规则运行引擎
│   ├── import_manager.py # 条目库/物价库导入
│   ├── export_manager.py # 结果导出
│   └── pinyin_util.py    # 拼音码生成工具
└── ui/
    ├── main_window.py    # 主窗口（导航框架）
    ├── task_widget.py    # 任务管理页面
    ├── rule_config_widget.py  # 规则配置页面
    ├── run_widget.py     # 运行页面
    ├── settings_widget.py    # 设置页面
    └── dialogs.py        # 通用对话框
```

## 使用说明

### 1. 设置（需管理员密码，默认：admin123）
- 配置存数数据库和取数数据库连接
- 为每种规则类型配置门诊/急诊/住院 SQL 模板

### 2. 任务管理
- 新建任务，填写名称和取数时间段
- 选择任务为当前工作任务

### 3. 规则配置
- 下载并填写条目库模板后导入
- 下载并填写物价库模板后导入
- 点击左侧条目，在右侧配置规则（支持添加分支）

### 4. 运行
- 选择任务和适用场景
- 勾选需要运行的规则
- 点击运行，选择导出文件夹

## 注意事项

- `config.ini` 中含有数据库密码，**不要提交到公开仓库**（已在 .gitignore 中排除）
- 物价库导入是全局全删全增，每次导入会清空旧数据
- 条目库若已配置规则，不允许重新导入，需先删除规则
