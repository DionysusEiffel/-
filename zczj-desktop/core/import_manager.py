import io
import openpyxl
from openpyxl import Workbook
from core.db_manager import db_manager
from core.pinyin_util import to_pinyin_initials


ITEM_TEMPLATE_HEADERS = ["序号", "所属领域", "领域序号", "问题"]
PRICE_TEMPLATE_HEADERS = ["物价编码", "物价名称"]


# ── 模板下载 ────────────────────────────────────────────────────

def generate_item_template() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "条目库"
    ws.append(ITEM_TEMPLATE_HEADERS)
    ws.column_dimensions["A"].width = 8
    ws.column_dimensions["B"].width = 30
    ws.column_dimensions["C"].width = 10
    ws.column_dimensions["D"].width = 60
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def generate_price_template() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "物价库"
    ws.append(PRICE_TEMPLATE_HEADERS)
    ws.column_dimensions["A"].width = 20
    ws.column_dimensions["B"].width = 40
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ── 条目库导入 ──────────────────────────────────────────────────

def import_item_lib(file_path: str, task_id: int) -> tuple[bool, str]:
    try:
        wb = openpyxl.load_workbook(file_path)
        ws = wb.active
        rows = list(ws.iter_rows(min_row=2, values_only=True))
        items = []
        for i, row in enumerate(rows, 2):
            if not row or all(v is None for v in row):
                continue
            if len(row) < 4:
                return False, f"第 {i} 行数据列数不足，请检查模板格式"
            seq_no, domain, domain_seq, problem = row[0], row[1], row[2], row[3]
            if seq_no is None or domain is None or domain_seq is None or problem is None:
                return False, f"第 {i} 行存在空值，所有字段均为必填"
            items.append((int(seq_no), str(domain).strip(), int(domain_seq), str(problem).strip()))
    except Exception as e:
        return False, f"读取 Excel 文件失败：{e}"

    if not items:
        return False, "文件中没有有效数据"

    conn = db_manager.dest_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT COUNT(*) FROM zczj_rule_base WHERE task_id = ?", (task_id,)
        )
        count = cursor.fetchone()[0]
        if count > 0:
            conn.close()
            return False, "当前任务已存在规则配置，不允许重新导入条目库。\n如需重新导入，请先删除对应规则配置。"

        cursor.execute("DELETE FROM zczj_item_lib WHERE task_id = ?", (task_id,))
        cursor.executemany(
            "INSERT INTO zczj_item_lib (task_id, seq_no, domain, domain_seq, problem) VALUES (?, ?, ?, ?, ?)",
            [(task_id, s, d, ds, p) for s, d, ds, p in items],
        )
        conn.commit()
        return True, f"成功导入 {len(items)} 条条目"
    except Exception as e:
        conn.rollback()
        return False, f"写入数据库失败：{e}"
    finally:
        conn.close()


# ── 物价库导入 ──────────────────────────────────────────────────

def import_price_lib(file_path: str) -> tuple[bool, str]:
    try:
        wb = openpyxl.load_workbook(file_path)
        ws = wb.active
        rows = list(ws.iter_rows(min_row=2, values_only=True))
        items = []
        for i, row in enumerate(rows, 2):
            if not row or all(v is None for v in row):
                continue
            if len(row) < 2:
                return False, f"第 {i} 行数据列数不足"
            code, name = row[0], row[1]
            if code is None or name is None:
                return False, f"第 {i} 行存在空值"
            items.append((str(code).strip(), str(name).strip()))
    except Exception as e:
        return False, f"读取 Excel 文件失败：{e}"

    if not items:
        return False, "文件中没有有效数据"

    conn = db_manager.dest_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM zczj_price_lib")
        rows_to_insert = []
        for code, name in items:
            py = to_pinyin_initials(name)
            rows_to_insert.append((code, name, py))
        cursor.executemany(
            "INSERT INTO zczj_price_lib (charge_code, charge_name, pinyin_code) VALUES (?, ?, ?)",
            rows_to_insert,
        )
        conn.commit()
        return True, f"成功导入 {len(items)} 条物价记录"
    except Exception as e:
        conn.rollback()
        return False, f"写入数据库失败：{e}"
    finally:
        conn.close()
