from datetime import datetime
from PyQt6.QtCore import QThread, pyqtSignal
from core.db_manager import db_manager
from core.export_manager import export_rule_result


SCOPE_ZY = "3"
SCOPE_MZ = "1"
SCOPE_JZ = "2"

SCOPE_LABELS = {"1": "门诊", "2": "急诊", "3": "住院"}
SQL_FIELD_MAP = {"1": "mz_sql", "2": "jz_sql", "3": "zy_sql"}


def _substitute_params(sql: str, params: dict) -> str:
    for key, value in params.items():
        sql = sql.replace("{" + key + "}", str(value) if value is not None else "")
    return sql


def _get_sql_config(flag: str) -> dict:
    rows = db_manager.query_dest(
        "SELECT zy_sql, mz_sql, jz_sql FROM zczj_rule_sql_config WHERE flag = ?", (flag,)
    )
    if rows:
        return rows[0]
    return {"zy_sql": None, "mz_sql": None, "jz_sql": None}


def _execute_on_sources(sql: str) -> list[dict]:
    all_rows = []
    source_conns = db_manager.source_connections()
    for db_name, conn in source_conns:
        try:
            cursor = conn.cursor()
            cursor.execute(sql)
            if cursor.description:
                cols = [d[0] for d in cursor.description]
                for row in cursor.fetchall():
                    all_rows.append(dict(zip(cols, row)))
        except Exception as e:
            raise RuntimeError(f"取数库 [{db_name}] 执行 SQL 失败：{e}")
        finally:
            conn.close()
    return all_rows


def _insert_results(flag: str, rule_id: int, rows: list[dict], dest_conn):
    table = f"zczj_n_zy_{flag}"
    cursor = dest_conn.cursor()
    cursor.execute(f"DELETE FROM {table} WHERE id = ?", (rule_id,))
    if not rows:
        return
    cols = list(rows[0].keys())
    placeholders = ", ".join(["?"] * len(cols))
    col_str = ", ".join(cols)
    insert_sql = f"INSERT INTO {table} ({col_str}) VALUES ({placeholders})"
    data = [[row.get(c) for c in cols] for row in rows]
    cursor.executemany(insert_sql, data)


def _record_result(rule_id: int, flag: str, count: int, em_s, em_e, dest_conn):
    cursor = dest_conn.cursor()
    cursor.execute(
        "IF EXISTS (SELECT 1 FROM zczj_rule_result WHERE id = ? AND flag = ?) "
        "  UPDATE zczj_rule_result SET em_s=?, em_e=?, cc=?, create_time=GETDATE() WHERE id=? AND flag=? "
        "ELSE "
        "  INSERT INTO zczj_rule_result (id, em_s, em_e, cc, flag) VALUES (?, ?, ?, ?, ?)",
        (rule_id, flag, em_s, em_e, count, rule_id, flag, rule_id, em_s, em_e, count, flag),
    )


class RuleRunWorker(QThread):
    log_signal = pyqtSignal(str)
    progress_signal = pyqtSignal(int, int)
    rule_status_signal = pyqtSignal(int, str, str)
    finished_signal = pyqtSignal(bool, str)

    def __init__(self, rule_ids: list[int], selected_scopes: list[str], output_folder: str, task: dict):
        super().__init__()
        self.rule_ids = rule_ids
        self.selected_scopes = selected_scopes
        self.output_folder = output_folder
        self.task = task

    def run(self):
        total = len(self.rule_ids)
        errors = []
        task_name = self.task["task_name"]
        em_s = self.task["em_s"]
        em_e = self.task["em_e"]

        for idx, rule_id in enumerate(self.rule_ids):
            self.progress_signal.emit(idx, total)
            try:
                rules = db_manager.query_dest(
                    "SELECT r.*, s.rule_name FROM zczj_rule_base r "
                    "LEFT JOIN zczj_rule_sql_config s ON r.flag = s.flag "
                    "WHERE r.id = ?",
                    (rule_id,),
                )
                if not rules:
                    self.log_signal.emit(f"[跳过] 规则 ID={rule_id} 不存在")
                    self.rule_status_signal.emit(rule_id, "跳过", "规则不存在")
                    continue

                rule = rules[0]
                flag = str(rule["flag"]).strip()
                rule_name = rule.get("rule_name", f"规则{flag}")
                itype_raw = rule.get("itype") or ""
                display_name = f"{itype_raw}-{rule_name}"
                rule_scope = [s.strip() for s in (rule.get("scope") or "").split(",") if s.strip()]
                exec_scopes = [s for s in self.selected_scopes if s in rule_scope]

                self.rule_status_signal.emit(rule_id, "运行中", display_name)

                if not exec_scopes:
                    self.log_signal.emit(f"[跳过] {display_name}：所选场景与规则适用范围无交集")
                    self.rule_status_signal.emit(rule_id, "跳过", "范围无交集")
                    continue

                sql_config = _get_sql_config(flag)
                params = {
                    "start_time": em_s,
                    "end_time": em_e,
                    "codeA": rule.get("codeA") or "",
                    "codeB": rule.get("codeB") or "",
                    "num": rule.get("num") if rule.get("num") is not None else "",
                    "dept_code": rule.get("dept_code") or "",
                }

                all_rows = []
                for scope in exec_scopes:
                    sql_field = SQL_FIELD_MAP[scope]
                    raw_sql = sql_config.get(sql_field)
                    if not raw_sql:
                        self.log_signal.emit(f"[警告] {display_name} / {SCOPE_LABELS[scope]}：未配置 SQL，跳过该场景")
                        continue
                    sql = _substitute_params(raw_sql, params)
                    self.log_signal.emit(f"[执行] {display_name} / {SCOPE_LABELS[scope]} ...")
                    scope_rows = _execute_on_sources(sql)
                    all_rows.extend(scope_rows)

                dest_conn = db_manager.dest_connection()
                try:
                    _insert_results(flag, rule_id, all_rows, dest_conn)
                    _record_result(rule_id, flag, len(all_rows), em_s, em_e, dest_conn)
                    dest_conn.commit()
                except Exception as e:
                    dest_conn.rollback()
                    raise e
                finally:
                    dest_conn.close()

                self.log_signal.emit(f"[完成] {display_name}：共 {len(all_rows)} 条结果")

                ok, msg = export_rule_result(rule_id, flag, task_name, display_name, self.output_folder)
                self.log_signal.emit(f"[导出] {msg}")
                self.rule_status_signal.emit(rule_id, "完成", f"{len(all_rows)} 条")

            except Exception as e:
                msg = f"[错误] 规则 ID={rule_id}：{e}"
                self.log_signal.emit(msg)
                self.rule_status_signal.emit(rule_id, "失败", str(e)[:60])
                errors.append(msg)

        self.progress_signal.emit(total, total)
        if errors:
            self.finished_signal.emit(False, f"运行完成，{len(errors)} 条规则出错。")
        else:
            self.finished_signal.emit(True, f"全部 {total} 条规则运行成功！")
