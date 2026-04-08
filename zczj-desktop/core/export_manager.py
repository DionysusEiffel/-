import os
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from core.db_manager import db_manager


HEADER_FILL = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True)


def get_responce_type_map() -> dict:
    rows = db_manager.query_dest("SELECT code, label FROM zczj_responce_type_map")
    mapping = {r["code"]: r["label"] for r in rows}
    return mapping


def _unique_filename(folder: str, base_name: str) -> str:
    path = os.path.join(folder, f"{base_name}.xlsx")
    if not os.path.exists(path):
        return path
    idx = 1
    while True:
        path = os.path.join(folder, f"{base_name} 副本{idx}.xlsx")
        if not os.path.exists(path):
            return path
        idx += 1


def export_rule_result(rule_id: int, flag: str, task_name: str, rule_display_name: str, output_folder: str) -> tuple[bool, str]:
    table_name = f"zczj_n_zy_{flag}"
    try:
        rows = db_manager.query_dest(f"SELECT * FROM {table_name} WHERE id = ?", (rule_id,))
    except Exception as e:
        return False, f"查询结果表 {table_name} 失败：{e}"

    if not rows:
        return True, f"规则 [{rule_display_name}] 无结果数据，跳过导出"

    rt_map = get_responce_type_map()

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "结果"

    headers = list(rows[0].keys())
    ws.append(headers)
    for cell in ws[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center")

    for row in rows:
        data_row = []
        for col in headers:
            val = row[col]
            if col == "responce_type" and val is not None:
                val = rt_map.get(str(val).strip(), "其他")
            data_row.append(val)
        ws.append(data_row)

    for col_cells in ws.columns:
        max_len = max((len(str(c.value or "")) for c in col_cells), default=10)
        ws.column_dimensions[col_cells[0].column_letter].width = min(max_len + 4, 40)

    base_name = f"{task_name}-{rule_display_name}"
    out_path = _unique_filename(output_folder, base_name)
    try:
        wb.save(out_path)
        return True, f"已导出：{out_path}"
    except Exception as e:
        return False, f"保存文件失败：{e}"
