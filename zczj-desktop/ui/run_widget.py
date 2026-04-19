from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QMessageBox, QHeaderView,
    QCheckBox, QProgressBar, QTextEdit, QFileDialog, QGroupBox,
    QComboBox, QSplitter, QFrame
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont
from core.db_manager import db_manager
from core.rule_engine import RuleRunWorker


STATUS_COLORS = {
    "等待中": QColor("#95a5a6"),
    "运行中": QColor("#2980b9"),
    "完成":   QColor("#27ae60"),
    "跳过":   QColor("#f39c12"),
    "失败":   QColor("#e74c3c"),
}


class RunWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._tasks = []
        self._rules = []
        self._worker = None
        self._setup_ui()
        self._load_tasks()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)

        title = QLabel("运行")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #2c3e50;")
        layout.addWidget(title)

        task_bar = QHBoxLayout()
        task_bar.addWidget(QLabel("选择任务："))
        self.task_combo = QComboBox()
        self.task_combo.setMinimumWidth(300)
        self.task_combo.currentIndexChanged.connect(self._load_rules)
        task_bar.addWidget(self.task_combo)
        task_bar.addStretch()
        layout.addLayout(task_bar)

        scope_group = QGroupBox("适用场景（运行时选择）")
        scope_layout = QHBoxLayout(scope_group)
        self.chk_mz = QCheckBox("门诊")
        self.chk_jz = QCheckBox("急诊")
        self.chk_zy = QCheckBox("住院")
        self.chk_mz.setChecked(True)
        self.chk_jz.setChecked(True)
        self.chk_zy.setChecked(True)
        scope_layout.addWidget(self.chk_mz)
        scope_layout.addWidget(self.chk_jz)
        scope_layout.addWidget(self.chk_zy)
        scope_layout.addStretch()
        layout.addWidget(scope_group)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        layout.addWidget(splitter, 1)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)

        rule_label_bar = QHBoxLayout()
        rule_label_bar.addWidget(QLabel("规则列表："))
        self.btn_select_all = QPushButton("全选")
        self.btn_select_all.clicked.connect(self._select_all)
        self.btn_deselect_all = QPushButton("取消全选")
        self.btn_deselect_all.clicked.connect(self._deselect_all)
        rule_label_bar.addWidget(self.btn_select_all)
        rule_label_bar.addWidget(self.btn_deselect_all)
        rule_label_bar.addStretch()
        left_layout.addLayout(rule_label_bar)

        self.rule_table = QTableWidget()
        self.rule_table.setColumnCount(5)
        self.rule_table.setHorizontalHeaderLabels(["选择", "ID", "条目标识", "规则类型", "适用范围"])
        self.rule_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.rule_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.rule_table.verticalHeader().setVisible(False)
        left_layout.addWidget(self.rule_table)

        run_bar = QHBoxLayout()
        self.btn_run = QPushButton("运行选中规则")
        self.btn_run.setStyleSheet("background: #2980b9; color: white; font-size: 14px; padding: 6px 20px;")
        self.btn_run.clicked.connect(self._on_run)
        run_bar.addWidget(self.btn_run)
        run_bar.addStretch()
        left_layout.addLayout(run_bar)
        splitter.addWidget(left)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(8, 0, 0, 0)

        progress_group = QGroupBox("运行进度")
        progress_inner = QVBoxLayout(progress_group)

        self.lbl_progress_text = QLabel("就绪")
        self.lbl_progress_text.setStyleSheet("color: #2c3e50; font-size: 13px;")
        progress_inner.addWidget(self.lbl_progress_text)

        self.progress = QProgressBar()
        self.progress.setTextVisible(True)
        self.progress.setFormat("%v / %m  (%p%)")
        progress_inner.addWidget(self.progress)

        self.status_table = QTableWidget()
        self.status_table.setColumnCount(3)
        self.status_table.setHorizontalHeaderLabels(["条目标识", "状态", "备注"])
        self.status_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.status_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.status_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.status_table.verticalHeader().setVisible(False)
        self.status_table.setMaximumHeight(200)
        progress_inner.addWidget(self.status_table)

        right_layout.addWidget(progress_group)

        log_label = QLabel("运行日志：")
        right_layout.addWidget(log_label)
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setStyleSheet("background: #1e1e1e; color: #d4d4d4; font-family: Consolas; font-size: 12px;")
        right_layout.addWidget(self.log_text, 1)
        splitter.addWidget(right)
        splitter.setSizes([450, 550])

    def _load_tasks(self):
        try:
            self._tasks = db_manager.query_dest(
                "SELECT id, task_name, em_s, em_e FROM zczj_task ORDER BY create_time DESC"
            )
        except Exception:
            self._tasks = []
        self.task_combo.clear()
        for t in self._tasks:
            self.task_combo.addItem(f"{t['task_name']}（{str(t['em_s'])[:10]} - {str(t['em_e'])[:10]}）", t["id"])

    def _load_rules(self):
        task_id = self.task_combo.currentData()
        if not task_id:
            return
        try:
            self._rules = db_manager.query_dest(
                "SELECT r.id, r.itype, r.flag, r.scope, s.rule_name "
                "FROM zczj_rule_base r "
                "LEFT JOIN zczj_rule_sql_config s ON r.flag = s.flag "
                "WHERE r.task_id = ? ORDER BY r.id",
                (task_id,),
            )
        except Exception as e:
            QMessageBox.critical(self, "错误", f"加载规则列表失败：{e}")
            return

        self.rule_table.setRowCount(len(self._rules))
        SCOPE_NAMES = {"1": "门诊", "2": "急诊", "3": "住院"}
        for r, rule in enumerate(self._rules):
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            chk.setCheckState(Qt.CheckState.Checked)
            self.rule_table.setItem(r, 0, chk)
            self.rule_table.setItem(r, 1, QTableWidgetItem(str(rule["id"])))
            self.rule_table.setItem(r, 2, QTableWidgetItem(str(rule["itype"] or "")))
            self.rule_table.setItem(r, 3, QTableWidgetItem(f"[{rule['flag']}] {rule['rule_name'] or ''}"))
            scope_str = "、".join(SCOPE_NAMES.get(s.strip(), s.strip()) for s in (rule["scope"] or "").split(",") if s.strip())
            self.rule_table.setItem(r, 4, QTableWidgetItem(scope_str))

    def _select_all(self):
        for r in range(self.rule_table.rowCount()):
            self.rule_table.item(r, 0).setCheckState(Qt.CheckState.Checked)

    def _deselect_all(self):
        for r in range(self.rule_table.rowCount()):
            self.rule_table.item(r, 0).setCheckState(Qt.CheckState.Unchecked)

    def _build_status_table(self, selected_ids):
        id_to_itype = {r["id"]: r.get("itype", str(r["id"])) for r in self._rules}
        self.status_table.setRowCount(len(selected_ids))
        self._status_row_map = {}
        for row_idx, rule_id in enumerate(selected_ids):
            itype = id_to_itype.get(rule_id, str(rule_id))
            itype_item = QTableWidgetItem(itype)
            status_item = QTableWidgetItem("等待中")
            status_item.setForeground(STATUS_COLORS["等待中"])
            note_item = QTableWidgetItem("")
            self.status_table.setItem(row_idx, 0, itype_item)
            self.status_table.setItem(row_idx, 1, status_item)
            self.status_table.setItem(row_idx, 2, note_item)
            self._status_row_map[rule_id] = row_idx

    def _on_rule_status(self, rule_id: int, status: str, note: str):
        row_idx = self._status_row_map.get(rule_id)
        if row_idx is None:
            return
        status_item = self.status_table.item(row_idx, 1)
        note_item = self.status_table.item(row_idx, 2)
        if status_item:
            status_item.setText(status)
            color = STATUS_COLORS.get(status, QColor("#2c3e50"))
            status_item.setForeground(color)
        if note_item:
            note_item.setText(note)
        self.status_table.scrollToItem(self.status_table.item(row_idx, 0))

    def _on_run(self):
        task_id = self.task_combo.currentData()
        if not task_id:
            QMessageBox.warning(self, "提示", "请选择任务")
            return

        scopes = []
        if self.chk_mz.isChecked():
            scopes.append("1")
        if self.chk_jz.isChecked():
            scopes.append("2")
        if self.chk_zy.isChecked():
            scopes.append("3")
        if not scopes:
            QMessageBox.warning(self, "提示", "请至少选择一个适用场景")
            return

        selected_ids = []
        for r in range(self.rule_table.rowCount()):
            if self.rule_table.item(r, 0).checkState() == Qt.CheckState.Checked:
                selected_ids.append(self._rules[r]["id"])
        if not selected_ids:
            QMessageBox.warning(self, "提示", "请至少选择一条规则")
            return

        folder = QFileDialog.getExistingDirectory(self, "选择导出文件夹")
        if not folder:
            return

        task = next((t for t in self._tasks if t["id"] == task_id), None)

        self.log_text.clear()
        self.progress.setRange(0, len(selected_ids))
        self.progress.setValue(0)
        self.lbl_progress_text.setText(f"准备运行 {len(selected_ids)} 条规则...")
        self.btn_run.setEnabled(False)
        self._build_status_table(selected_ids)

        self._worker = RuleRunWorker(selected_ids, scopes, folder, task)
        self._worker.log_signal.connect(lambda msg: self.log_text.append(msg))
        self._worker.progress_signal.connect(self._on_progress)
        self._worker.rule_status_signal.connect(self._on_rule_status)
        self._worker.finished_signal.connect(self._on_finished)
        self._worker.start()

    def _on_progress(self, current: int, total: int):
        self.progress.setValue(current)
        if current < total:
            self.lbl_progress_text.setText(f"正在运行第 {current + 1} / {total} 条规则...")
        else:
            self.lbl_progress_text.setText(f"运行完成，共 {total} 条规则")

    def _on_finished(self, success: bool, msg: str):
        self.btn_run.setEnabled(True)
        if success:
            QMessageBox.information(self, "完成", msg)
        else:
            QMessageBox.warning(self, "完成（有错误）", msg)

    def refresh_tasks(self):
        self._load_tasks()
