# Workspace

## Overview

This workspace contains two main projects:
1. **pnpm workspace monorepo** (TypeScript web backend/frontend scaffold)
2. **zczj-desktop** — 自查自纠规则程序（Windows Python PyQt6 desktop app）

---

## 自查自纠规则程序（zczj-desktop）

医院自查自纠数据稽查桌面工具，用于通过配置规则从 SQL Server 数据库拉取疑似违规收费数据。

### 技术栈
- Python 3.11 + PyQt6（桌面 GUI）
- pyodbc（SQL Server 连接）
- openpyxl（Excel 导入/导出）
- pypinyin（拼音码生成）
- PyInstaller（打包为 .exe）

### 主要目录
- `zczj-desktop/` — 完整 Python 应用程序
- `docs/` — 产品设计文档、表结构文档、初始化 SQL 脚本

### 启动命令（Windows 环境）
```bash
cd zczj-desktop
pip install -r requirements.txt
python main.py
```

### 数据库初始化
在存数 SQL Server 数据库中执行 `docs/初始化SQL脚本.sql`

---

## Stack

- **Monorepo tool**: pnpm workspaces
- **Node.js version**: 24
- **Package manager**: pnpm
- **TypeScript version**: 5.9
- **API framework**: Express 5
- **Database**: PostgreSQL + Drizzle ORM
- **Validation**: Zod (`zod/v4`), `drizzle-zod`
- **API codegen**: Orval (from OpenAPI spec)
- **Build**: esbuild (CJS bundle)

## Key Commands

- `pnpm run typecheck` — full typecheck across all packages
- `pnpm run build` — typecheck + build all packages
- `pnpm --filter @workspace/api-spec run codegen` — regenerate API hooks and Zod schemas from OpenAPI spec
- `pnpm --filter @workspace/db run push` — push DB schema changes (dev only)
- `pnpm --filter @workspace/api-server run dev` — run API server locally

See the `pnpm-workspace` skill for workspace structure, TypeScript setup, and package details.
