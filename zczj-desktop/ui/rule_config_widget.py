import os
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QMessageBox, QHeaderView,
    QSplitter, QGroupBox, QFormLayout, QLineEdit, QCheckBox,
    QComboBox, QSpinBox, QListWidget, QListWidgetItem, QFileDialog,
    QScrollArea, QFrame, QSizePolicy
)
from PyQt6.QtCore import Qt, pyqtSignal
from core.db_manager import db_manager
from core.import_manager import (
    import_item_lib, import_price_lib,
    generate_item_template, generate_price_template
)
from core.export_manager import export_rule_config
from core.pinyin_util import match_pinyin


RULE_TYPES = [
    ("1", "提取1日内收费次数大于数量"),
    ("2", "收取收费A且年龄大于数量"),
    ("3", "收费天数大于数量"),
    ("4", "提取1日内收费金额大于数量"),
    ("5", "收取A没有收取B"),
    ("6", "收取A没有收取B（前4位）"),
    ("7", "收取费用A且不是B科室的病人"),
    ("8", "同一天收取收费A与B"),
    ("9", "同一天收取收费A与B且执行科室相同"),
    ("10", "同一天收取收费A与B且执行科室相同（前2位）"),
    ("11", "同一时间收取收费A与B且执行科室相同（药品）"),
    ("12", "同一时间收取收费A与B且执行科室相同（收费）"),
    ("13", "收取A没有收取B（耗材前15位判断）"),
    ("14", "重复收费：同一时间段同执行科室（1小时）"),
    ("15", "同一时间收费数量大于指定数量"),
    ("16", "住院周期收费数量大于指定数量"),
    ("17", "同一身份证下90天内收费大于1"),
    ("19", "提取1日内A收费次数比B大指定数量"),
    ("20", "限性别使用收费"),
]
RULE_NEEDS_B = {f for f, _ in [("5",""),("6",""),("8",""),("9",""),("10",""),("11",""),("12",""),("13",""),("19","")]}
RULE_NEEDS_NUM = {f for f, _ in [("1",""),("2",""),("3",""),("4",""),("15",""),("16",""),("19",""),("20","")]}
RULE_NEEDS_DEPT = {"7"}
RULE_GENDER = {"20"}


def _format_codes(codes: list[str]) -> str:
    return ",".join(f"'{c}'" for c in codes)


def _parse_codes(code_str: str) -> list[str]:
    if not code_str:
        return []
    return [c.strip().strip("'") for c in code_str.split(",") if c.strip().strip("'")]


class PinyinSearchWidget(QWidget):
    def __init__(self, placeholder="拼音码搜索", multi=False, parent=None):
        super().__init__(parent)
        self.multi = multi
        self._all_items = []
        self._selected = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(placeholder)
        self.search_edit.textChanged.connect(self._filter)
        layout.addWidget(self.search_edit)
        self.list_widget = QListWidget()
        self.list_widget.setMaximumHeight(120)
        if multi:
            self.list_widget.setSelectionMode(QListWidget.SelectionMode.MultiSelection)
        layout.addWidget(self.list_widget)
        if multi:
            self.selected_label = QLabel("已选：无")
            self.selected_label.setWordWrap(True)
            self.selected_label.setStyleSheet("color: #2980b9; font-size: 12px;")
            layout.addWidget(self.selected_label)
            self.list_widget.itemSelectionChanged.connect(self._on_selection_changed)

    def load_items(self, items: list[dict], key_code="code", key_name="name", key_py="py_code"):
        self._all_items = items
        self._key_code = key_code
        self._key_name = key_name
        self._key_py = key_py
        self._filter()

    def _filter(self):
        query = self.search_edit.text().strip()
        self.list_widget.clear()
        for item in self._all_items:
            name = str(item.get(self._key_name, ""))
            py = str(item.get(self._key_py, ""))
            if match_pinyin(query, py, name):
                code = str(item.get(self._key_code, ""))
                li = QListWidgetItem(f"{code}  {name}")
                li.setData(Qt.ItemDataRole.UserRole, item)
                self.list_widget.addItem(li)

    def _on_selection_changed(self):
        self._selected = []
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            if item.isSelected():
                self._selected.append(item.data(Qt.ItemDataRole.UserRole))
        if self._selected:
            names = "、".join(d.get(self._key_name, "") for d in self._selected[:5])
            if len(self._selected) > 5:
                names += f"...共{len(self._selected)}项"
            self.selected_label.setText(f"已选：{names}")
        else:
            self.selected_label.setText("已选：无")

    def get_selected(self) -> list[dict]:
        if self.multi:
            return self._selected
        items = self.list_widget.selectedItems()
        if items:
            return [items[0].data(Qt.ItemDataRole.UserRole)]
        return []

    def set_selected_codes(self, codes: list[str]):
        if not self.multi:
            return
        self._selected = []
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            d = item.data(Qt.ItemDataRole.UserRole)
            if d and d.get(self._key_code) in codes:
                item.setSelected(True)
        self._on_selection_changed()


class BranchRulePanel(QGroupBox):
    deleted = pyqtSignal(object)

    def __init__(self, branch_data: dict = None, price_items=None, dept_items=None, sql_configs=None, parent=None):
        super().__init__(parent)
        self._price_items = price_items or []
        self._dept_items = dept_items or []
        self._sql_configs = sql_configs or {}
        self._branch_data = branch_data or {}
        self._setup_ui()
        if branch_data:
            self._load(branch_data)

    def _setup_ui(self):
        self.setStyleSheet("QGroupBox { background: #f8f9fa; border: 1px solid #dee2e6; border-radius: 6px; margin-top: 6px; }")
        layout = QVBoxLayout(self)

        top_bar = QHBoxLayout()
        self.rule_combo = QComboBox()
        for flag, name in RULE_TYPES:
            self.rule_combo.addItem(f"[{flag}] {name}", flag)
        self.rule_combo.currentIndexChanged.connect(self._on_rule_changed)
        top_bar.addWidget(QLabel("取数规则："))
        top_bar.addWidget(self.rule_combo, 1)
        btn_del = QPushButton("删除分支")
        btn_del.setStyleSheet("color: #e74c3c; border: 1px solid #e74c3c; padding: 2px 8px;")
        btn_del.clicked.connect(lambda: self.deleted.emit(self))
        top_bar.addWidget(btn_del)
        layout.addLayout(top_bar)

        scope_bar = QHBoxLayout()
        scope_bar.addWidget(QLabel("适用范围："))
        self.chk_mz = QCheckBox("门诊")
        self.chk_jz = QCheckBox("急诊")
        self.chk_zy = QCheckBox("住院")
        scope_bar.addWidget(self.chk_mz)
        scope_bar.addWidget(self.chk_jz)
        scope_bar.addWidget(self.chk_zy)
        scope_bar.addStretch()
        layout.addLayout(scope_bar)

        self.code_a_widget = PinyinSearchWidget("物价编码A（拼音码搜索）", multi=True)
        self.code_a_widget.load_items(self._price_items, "charge_code", "charge_name", "pinyin_code")
        self.lbl_a = QLabel("物价编码 A：")
        layout.addWidget(self.lbl_a)
        layout.addWidget(self.code_a_widget)

        self.lbl_b = QLabel("物价编码 B：")
        self.code_b_widget = PinyinSearchWidget("物价编码B（拼音码搜索）", multi=True)
        self.code_b_widget.load_items(self._price_items, "charge_code", "charge_name", "pinyin_code")
        layout.addWidget(self.lbl_b)
        layout.addWidget(self.code_b_widget)

        dept_layout = QHBoxLayout()
        self.lbl_dept = QLabel("所属科室：")
        self.dept_widget = PinyinSearchWidget("科室拼音码搜索", multi=False)
        self.dept_widget.load_items(self._dept_items, "code", "name", "py_code")
        dept_layout.addWidget(self.lbl_dept)
        dept_layout.addWidget(self.dept_widget)
        layout.addLayout(dept_layout)

        num_layout = QHBoxLayout()
        self.lbl_num = QLabel("数量参数：")
        self.num_spin = QSpinBox()
        self.num_spin.setRange(0, 99999)
        self.gender_combo = QComboBox()
        self.gender_combo.addItem("男", 1)
        self.gender_combo.addItem("女", 2)
        num_layout.addWidget(self.lbl_num)
        num_layout.addWidget(self.num_spin)
        num_layout.addWidget(self.gender_combo)
        num_layout.addStretch()
        layout.addLayout(num_layout)

        self._on_rule_changed()

    def _on_rule_changed(self):
        flag = self.rule_combo.currentData()
        needs_b = flag in RULE_NEEDS_B
        needs_num = flag in RULE_NEEDS_NUM
        needs_dept = flag in RULE_NEEDS_DEPT
        is_gender = flag in RULE_GENDER
        self.lbl_b.setVisible(needs_b)
        self.code_b_widget.setVisible(needs_b)
        self.lbl_dept.setVisible(needs_dept)
        self.dept_widget.setVisible(needs_dept)
        self.lbl_num.setVisible(needs_num)
        self.num_spin.setVisible(needs_num and not is_gender)
        self.gender_combo.setVisible(is_gender)

    def _load(self, data: dict):
        flag = str(data.get("flag", "1")).strip()
        for i in range(self.rule_combo.count()):
            if self.rule_combo.itemData(i) == flag:
                self.rule_combo.setCurrentIndex(i)
                break
        scope = [s.strip() for s in (data.get("scope") or "").split(",") if s.strip()]
        self.chk_mz.setChecked("1" in scope)
        self.chk_jz.setChecked("2" in scope)
        self.chk_zy.setChecked("3" in scope)
        codeA_list = _parse_codes(data.get("codeA") or "")
        self.code_a_widget.set_selected_codes(codeA_list)
        codeB_list = _parse_codes(data.get("codeB") or "")
        self.code_b_widget.set_selected_codes(codeB_list)
        if flag in RULE_GENDER:
            num = data.get("num", 1)
            self.gender_combo.setCurrentIndex(0 if num == 1 else 1)
        else:
            self.num_spin.setValue(int(data.get("num") or 0))

    def get_data(self) -> dict:
        flag = self.rule_combo.currentData()
        scope_parts = []
        if self.chk_mz.isChecked():
            scope_parts.append("1")
        if self.chk_jz.isChecked():
            scope_parts.append("2")
        if self.chk_zy.isChecked():
            scope_parts.append("3")
        sel_a = self.code_a_widget.get_selected()
        sel_b = self.code_b_widget.get_selected()
        codeA = _format_codes([d["charge_code"] for d in sel_a])
        nameA = ",".join(d["charge_name"] for d in sel_a)
        codeB = _format_codes([d["charge_code"] for d in sel_b])
        nameB = ",".join(d["charge_name"] for d in sel_b)
        dept_sel = self.dept_widget.get_selected()
        dept_code = dept_sel[0]["code"] if dept_sel else None
        if flag in RULE_GENDER:
            num = self.gender_combo.currentData()
        elif flag in RULE_NEEDS_NUM:
            num = self.num_spin.value()
        else:
            num = None
        return {
            "flag": flag,
            "scope": ",".join(scope_parts),
            "codeA": codeA,
            "nameA": nameA,
            "codeB": codeB,
            "nameB": nameB,
            "dept_code": dept_code,
            "num": num,
        }

    def validate(self) -> str | None:
        data = self.get_data()
        if not data["scope"]:
            return "请选择至少一个适用范围（门诊/急诊/住院）"
        flag = data["flag"]
        sql_cfg = self._sql_configs.get(flag, {})
        for sc in data["scope"].split(","):
            fld = {"1": "mz_sql", "2": "jz_sql", "3": "zy_sql"}.get(sc)
            if fld and not sql_cfg.get(fld):
                scope_name = {"1": "门诊", "2": "急诊", "3": "住院"}.get(sc)
                return f"规则类型 [{flag}] 的 {scope_name} SQL 尚未在设置中配置，无法选择该范围"
        return None


class RuleConfigWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_task = None
        self._price_items = []
        self._dept_items = []
        self._sql_configs = {}
        self._branch_panels = []
        self._current_item = None
        self._setup_ui()

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        layout.addWidget(splitter)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        title = QLabel("规则配置")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #2c3e50;")
        left_layout.addWidget(title)

        import_bar = QHBoxLayout()
        btn_item_tpl = QPushButton("下载条目库模板")
        btn_item_tpl.clicked.connect(self._download_item_tpl)
        btn_import_item = QPushButton("导入条目库")
        btn_import_item.clicked.connect(self._import_item)
        btn_price_tpl = QPushButton("下载物价库模板")
        btn_price_tpl.clicked.connect(self._download_price_tpl)
        btn_import_price = QPushButton("导入物价库")
        btn_import_price.clicked.connect(self._import_price)
        import_bar.addWidget(btn_item_tpl)
        import_bar.addWidget(btn_import_item)
        import_bar.addWidget(btn_price_tpl)
        import_bar.addWidget(btn_import_price)
        import_bar.addStretch()
        left_layout.addLayout(import_bar)

        self.item_table = QTableWidget()
        self.item_table.setColumnCount(4)
        self.item_table.setHorizontalHeaderLabels(["序号", "所属领域", "领域序号", "问题"])
        self.item_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.item_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.item_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.item_table.verticalHeader().setVisible(False)
        self.item_table.selectionModel().selectionChanged.connect(self._on_item_selected)
        left_layout.addWidget(self.item_table)
        splitter.addWidget(left)

        right_wrapper = QWidget()
        right_layout = QVBoxLayout(right_wrapper)
        self.right_title = QLabel("请选择左侧条目以配置规则")
        self.right_title.setStyleSheet("font-size: 15px; font-weight: bold; color: #34495e;")
        right_layout.addWidget(self.right_title)

        branch_bar = QHBoxLayout()
        self.btn_add_branch = QPushButton("+ 添加规则分支")
        self.btn_add_branch.setEnabled(False)
        self.btn_add_branch.clicked.connect(self._add_branch)

        self.btn_export = QPushButton("导出规则配置")
        self.btn_export.setEnabled(False)
        self.btn_export.setStyleSheet("background: #8e44ad; color: white; padding: 4px 16px;")
        self.btn_export.clicked.connect(self._export_rule_config)

        self.btn_save = QPushButton("保存规则")
        self.btn_save.setEnabled(False)
        self.btn_save.setStyleSheet("background: #27ae60; color: white; padding: 4px 16px;")
        self.btn_save.clicked.connect(self._save_rules)

        branch_bar.addWidget(self.btn_add_branch)
        branch_bar.addStretch()
        branch_bar.addWidget(self.btn_export)
        branch_bar.addWidget(self.btn_save)
        right_layout.addLayout(branch_bar)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.branch_container = QWidget()
        self.branch_layout = QVBoxLayout(self.branch_container)
        self.branch_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll.setWidget(self.branch_container)
        right_layout.addWidget(self.scroll)
        splitter.addWidget(right_wrapper)
        splitter.setSizes([400, 600])

    def set_task(self, task: dict):
        self.current_task = task
        self._load_price_items()
        self._load_dept_items()
        self._load_sql_configs()
        self._load_items()

    def _load_price_items(self):
        try:
            self._price_items = db_manager.query_dest(
                "SELECT charge_code, charge_name, pinyin_code FROM zczj_price_lib ORDER BY pinyin_code"
            )
        except Exception:
            self._price_items = []

    def _load_dept_items(self):
        try:
            self._dept_items = db_manager.get_dept_list()
        except Exception:
            self._dept_items = []

    def _load_sql_configs(self):
        try:
            rows = db_manager.query_dest("SELECT flag, zy_sql, mz_sql, jz_sql FROM zczj_rule_sql_config")
            self._sql_configs = {str(r["flag"]).strip(): r for r in rows}
        except Exception:
            self._sql_configs = {}

    def _load_items(self):
        if not self.current_task:
            return
        try:
            rows = db_manager.query_dest(
                "SELECT id, seq_no, domain, domain_seq, problem FROM zczj_item_lib WHERE task_id = ? ORDER BY seq_no",
                (self.current_task["id"],),
            )
        except Exception as e:
            QMessageBox.critical(self, "错误", f"加载条目库失败：{e}")
            return
        self._items = rows
        self.item_table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            self.item_table.setItem(r, 0, QTableWidgetItem(str(row["seq_no"])))
            self.item_table.setItem(r, 1, QTableWidgetItem(str(row["domain"] or "")))
            self.item_table.setItem(r, 2, QTableWidgetItem(str(row["domain_seq"])))
            self.item_table.setItem(r, 3, QTableWidgetItem(str(row["problem"] or "")))

    def _on_item_selected(self):
        rows = self.item_table.selectedItems()
        if not rows:
            return
        row_idx = self.item_table.currentRow()
        item = self._items[row_idx]
        self._current_item = item
        self.right_title.setText(f"条目：[{item['domain']}-{item['domain_seq']}] {str(item['problem'])[:40]}")
        self.btn_add_branch.setEnabled(True)
        self.btn_save.setEnabled(True)
        self.btn_export.setEnabled(True)
        self._load_branches()

    def _load_branches(self):
        for panel in self._branch_panels:
            self.branch_layout.removeWidget(panel)
            panel.deleteLater()
        self._branch_panels = []

        if not self._current_item:
            return
        try:
            rules = db_manager.query_dest(
                "SELECT * FROM zczj_rule_base WHERE item_id = ? ORDER BY id",
                (self._current_item["id"],),
            )
        except Exception:
            rules = []

        if rules:
            for rule in rules:
                self._create_branch_panel(rule)
        else:
            self._add_branch()

    def _create_branch_panel(self, data: dict = None):
        panel = BranchRulePanel(
            branch_data=data,
            price_items=self._price_items,
            dept_items=self._dept_items,
            sql_configs=self._sql_configs,
        )
        panel.deleted.connect(self._remove_branch)
        self.branch_layout.addWidget(panel)
        self._branch_panels.append(panel)
        return panel

    def _add_branch(self):
        self._create_branch_panel()

    def _remove_branch(self, panel):
        if len(self._branch_panels) <= 1:
            QMessageBox.information(self, "提示", "至少保留一条规则分支")
            return
        self.branch_layout.removeWidget(panel)
        self._branch_panels.remove(panel)
        panel.deleteLater()

    def _save_rules(self):
        if not self._current_item:
            return
        all_data = []
        for panel in self._branch_panels:
            err = panel.validate()
            if err:
                QMessageBox.warning(self, "验证失败", err)
                return
            all_data.append(panel.get_data())

        item = self._current_item
        domain = str(item["domain"])
        domain_seq = str(item["domain_seq"])
        item_id = item["id"]
        task_id = self.current_task["id"]
        ltype = domain

        conn = db_manager.dest_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM zczj_rule_base WHERE item_id = ?", (item_id,))
            for idx, data in enumerate(all_data):
                if len(all_data) == 1:
                    itype = f"{domain}-{domain_seq}"
                else:
                    itype = f"{domain}-{domain_seq}-{idx+1}"
                cursor.execute(
                    "INSERT INTO zczj_rule_base (task_id, item_id, ltype, itype, flag, codeA, nameA, codeB, nameB, num, dept_code, scope) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        task_id, item_id, ltype, itype, data["flag"],
                        data["codeA"], data["nameA"],
                        data["codeB"] or None, data["nameB"] or None,
                        data["num"], data["dept_code"], data["scope"],
                    ),
                )
            conn.commit()
            QMessageBox.information(self, "成功", f"规则已保存，共 {len(all_data)} 条分支")
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "错误", f"保存规则失败：{e}")
        finally:
            conn.close()

    def _export_rule_config(self):
        if not self._current_item:
            QMessageBox.warning(self, "提示", "请先选择一个条目")
            return
        branches = [p.get_data() for p in self._branch_panels]
        folder = QFileDialog.getExistingDirectory(self, "选择导出文件夹")
        if not folder:
            return
        ok, msg = export_rule_config(self._current_item, branches, folder)
        if ok:
            QMessageBox.information(self, "导出成功", msg)
        else:
            QMessageBox.critical(self, "导出失败", msg)

    def _download_item_tpl(self):
        path, _ = QFileDialog.getSaveFileName(self, "保存条目库模板", "条目库模板.xlsx", "Excel (*.xlsx)")
        if path:
            data = generate_item_template()
            with open(path, "wb") as f:
                f.write(data)
            QMessageBox.information(self, "完成", f"模板已保存：{path}")

    def _import_item(self):
        if not self.current_task:
            QMessageBox.warning(self, "提示", "请先在任务管理中选择任务")
            return
        path, _ = QFileDialog.getOpenFileName(self, "选择条目库 Excel", "", "Excel (*.xlsx)")
        if not path:
            return
        ok, msg = import_item_lib(path, self.current_task["id"])
        if ok:
            QMessageBox.information(self, "成功", msg)
            self._load_items()
        else:
            QMessageBox.warning(self, "失败", msg)

    def _download_price_tpl(self):
        path, _ = QFileDialog.getSaveFileName(self, "保存物价库模板", "物价库模板.xlsx", "Excel (*.xlsx)")
        if path:
            data = generate_price_template()
            with open(path, "wb") as f:
                f.write(data)
            QMessageBox.information(self, "完成", f"模板已保存：{path}")

    def _import_price(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择物价库 Excel", "", "Excel (*.xlsx)")
        if not path:
            return
        ok, msg = import_price_lib(path)
        if ok:
            QMessageBox.information(self, "成功", msg)
            self._load_price_items()
        else:
            QMessageBox.warning(self, "失败", msg)
