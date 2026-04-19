import os
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from core.db_manager import db_manager


HEADER_FILL = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True)
SUBHEADER_FILL = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
SUBHEADER_FONT = Font(bold=True, color="1F3864")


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

    rt_map = db_manager.get_responce_type_map()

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


SCOPE_LABELS = {"1": "门诊", "2": "急诊", "3": "住院"}
RULE_NAME_MAP = {
    "1": "提取1日内收费次数大于数量",
    "2": "收取收费A且年龄大于数量",
    "3": "收费天数大于数量",
    "4": "提取1日内收费金额大于数量",
    "5": "收取A没有收取B",
    "6": "收取A没有收取B（前4位）",
    "7": "收取费用A且不是B科室的病人",
    "8": "同一天收取收费A与B",
    "9": "同一天收取收费A与B且执行科室相同",
    "10": "同一天收取收费A与B且执行科室相同（前2位）",
    "11": "同一时间收取收费A与B且执行科室相同（药品）",
    "12": "同一时间收取收费A与B且执行科室相同（收费）",
    "13": "收取A没有收取B（耗材前15位判断）",
    "14": "重复收费：同一时间段同执行科室（1小时）",
    "15": "同一时间收费数量大于指定数量",
    "16": "住院周期收费数量大于指定数量",
    "17": "同一身份证下90天内收费大于1",
    "19": "提取1日内A收费次数比B大指定数量",
    "20": "限性别使用收费",
}


def export_rule_config(item: dict, branches: list[dict], output_folder: str) -> tuple[bool, str]:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "规则配置"

    domain = item.get("domain", "")
    domain_seq = item.get("domain_seq", "")
    problem = item.get("problem", "")

    item_headers = ["序号", "所属领域", "领域序号", "问题描述"]
    ws.append(item_headers)
    for cell in ws[ws.max_row]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center")

    ws.append([
        item.get("seq_no", ""),
        domain,
        domain_seq,
        problem,
    ])

    ws.append([])

    rule_headers = ["分支", "取数规则编号", "取数规则名称", "适用范围", "物价编码A", "物价名称A", "物价编码B", "物价名称B", "数量/参数", "科室编码"]
    ws.append(rule_headers)
    for cell in ws[ws.max_row]:
        cell.fill = SUBHEADER_FILL
        cell.font = SUBHEADER_FONT
        cell.alignment = Alignment(horizontal="center")

    for idx, b in enumerate(branches, 1):
        flag = str(b.get("flag", ""))
        scope_str = "、".join(
            SCOPE_LABELS.get(s.strip(), s.strip())
            for s in (b.get("scope") or "").split(",")
            if s.strip()
        )
        num_val = b.get("num")
        if flag == "20":
            num_display = "男" if num_val == 1 else "女" if num_val == 2 else ""
        else:
            num_display = str(num_val) if num_val is not None else ""

        ws.append([
            f"分支 {idx}",
            flag,
            RULE_NAME_MAP.get(flag, ""),
            scope_str,
            b.get("codeA") or "",
            b.get("nameA") or "",
            b.get("codeB") or "",
            b.get("nameB") or "",
            num_display,
            b.get("dept_code") or "",
        ])

    for col_cells in ws.columns:
        max_len = max((len(str(c.value or "")) for c in col_cells), default=10)
        ws.column_dimensions[col_cells[0].column_letter].width = min(max_len + 4, 50)

    label = f"{domain}-{domain_seq}-规则配置"
    out_path = _unique_filename(output_folder, label)
    try:
        wb.save(out_path)
        return True, f"已导出：{out_path}"
    except Exception as e:
        return False, f"保存文件失败：{e}"
