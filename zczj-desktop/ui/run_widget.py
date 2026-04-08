from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QMessageBox, QHeaderView,
    QCheckBox, QProgressBar, QTextEdit, QFileDialog, QGroupBox,
    QComboBox
)
from PyQt6.QtCore import Qt
from core.db_manager import db_manager
from core.rule_engine import RuleRunWorker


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

        rule_label = QHBoxLayout()
        rule_label.addWidget(QLabel("规则列表："))
        self.btn_select_all = QPushButton("全选")
        self.btn_select_all.clicked.connect(self._select_all)
        self.btn_deselect_all = QPushButton("取消全选")
        self.btn_deselect_all.clicked.connect(self._deselect_all)
        rule_label.addWidget(self.btn_select_all)
        rule_label.addWidget(self.btn_deselect_all)
        rule_label.addStretch()
        layout.addLayout(rule_label)

        self.rule_table = QTableWidget()
        self.rule_table.setColumnCount(5)
        self.rule_table.setHorizontalHeaderLabels(["选择", "ID", "条目标识", "规则类型", "适用范围"])
        self.rule_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.rule_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.rule_table.verticalHeader().setVisible(False)
        self.rule_table.setMaximumHeight(250)
        layout.addWidget(self.rule_table)

        run_bar = QHBoxLayout()
        self.btn_run = QPushButton("运行选中规则")
        self.btn_run.setStyleSheet("background: #2980b9; color: white; font-size: 14px; padding: 6px 20px;")
        self.btn_run.clicked.connect(self._on_run)
        run_bar.addWidget(self.btn_run)
        run_bar.addStretch()
        layout.addLayout(run_bar)

        self.progress = QProgressBar()
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        log_label = QLabel("运行日志：")
        layout.addWidget(log_label)
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setStyleSheet("background: #1e1e1e; color: #d4d4d4; font-family: Consolas; font-size: 12px;")
        layout.addWidget(self.log_text)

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
        self.progress.setVisible(True)
        self.progress.setRange(0, len(selected_ids))
        self.progress.setValue(0)
        self.btn_run.setEnabled(False)

        self._worker = RuleRunWorker(selected_ids, scopes, folder, task)
        self._worker.log_signal.connect(lambda msg: self.log_text.append(msg))
        self._worker.progress_signal.connect(lambda cur, tot: self.progress.setValue(cur))
        self._worker.finished_signal.connect(self._on_finished)
        self._worker.start()

    def _on_finished(self, success: bool, msg: str):
        self.btn_run.setEnabled(True)
        self.progress.setVisible(False)
        if success:
            QMessageBox.information(self, "完成", msg)
        else:
            QMessageBox.warning(self, "完成（有错误）", msg)

    def refresh_tasks(self):
        self._load_tasks()
