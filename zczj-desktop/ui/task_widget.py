from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QTableWidget, QTableWidgetItem, QMessageBox, QLabel, QHeaderView
)
from PyQt6.QtCore import Qt, pyqtSignal
from core.db_manager import db_manager
from ui.dialogs import TaskDialog


class TaskWidget(QWidget):
    task_selected = pyqtSignal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_task = None
        self._setup_ui()
        self.load_tasks()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)

        title = QLabel("任务管理")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #2c3e50;")
        layout.addWidget(title)

        self.status_label = QLabel("当前任务：未选择")
        self.status_label.setStyleSheet("color: #7f8c8d; font-size: 13px;")
        layout.addWidget(self.status_label)

        btn_bar = QHBoxLayout()
        self.btn_new = QPushButton("新建任务")
        self.btn_new.clicked.connect(self._on_new)
        self.btn_select = QPushButton("选择此任务")
        self.btn_select.clicked.connect(self._on_select)
        self.btn_delete = QPushButton("删除任务")
        self.btn_delete.clicked.connect(self._on_delete)
        self.btn_delete.setStyleSheet("color: #e74c3c;")
        btn_bar.addWidget(self.btn_new)
        btn_bar.addWidget(self.btn_select)
        btn_bar.addWidget(self.btn_delete)
        btn_bar.addStretch()
        layout.addLayout(btn_bar)

        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["ID", "任务名称", "取数开始时间", "取数结束时间", "创建时间"])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        layout.addWidget(self.table)

    def load_tasks(self):
        try:
            rows = db_manager.query_dest(
                "SELECT id, task_name, em_s, em_e, create_time FROM zczj_task ORDER BY create_time DESC"
            )
        except Exception as e:
            QMessageBox.critical(self, "错误", f"加载任务列表失败：{e}")
            return
        self.table.setRowCount(len(rows))
        self._tasks = rows
        for r, row in enumerate(rows):
            self.table.setItem(r, 0, QTableWidgetItem(str(row["id"])))
            self.table.setItem(r, 1, QTableWidgetItem(row["task_name"] or ""))
            self.table.setItem(r, 2, QTableWidgetItem(str(row["em_s"] or "")[:19]))
            self.table.setItem(r, 3, QTableWidgetItem(str(row["em_e"] or "")[:19]))
            self.table.setItem(r, 4, QTableWidgetItem(str(row["create_time"] or "")[:19]))

    def _selected_row(self):
        rows = self.table.selectedItems()
        if not rows:
            return None
        row = self.table.currentRow()
        return self._tasks[row]

    def _on_new(self):
        dlg = TaskDialog(self)
        if dlg.exec() == TaskDialog.DialogCode.Accepted:
            data = dlg.get_data()
            try:
                db_manager.execute_dest(
                    "INSERT INTO zczj_task (task_name, em_s, em_e) VALUES (?, ?, ?)",
                    (data["task_name"], data["em_s"], data["em_e"]),
                )
                self.load_tasks()
            except Exception as e:
                QMessageBox.critical(self, "错误", f"创建任务失败：{e}")

    def _on_select(self):
        task = self._selected_row()
        if not task:
            QMessageBox.information(self, "提示", "请先选择一个任务")
            return
        self.current_task = task
        self.status_label.setText(f"当前任务：{task['task_name']}（{str(task['em_s'])[:10]} 至 {str(task['em_e'])[:10]}）")
        self.task_selected.emit(task)
        QMessageBox.information(self, "已选择", f"当前任务已切换为：{task['task_name']}")

    def _on_delete(self):
        task = self._selected_row()
        if not task:
            QMessageBox.information(self, "提示", "请先选择一个任务")
            return
        ret = QMessageBox.question(
            self, "确认删除",
            f"确定删除任务【{task['task_name']}】？\n关联的条目库和规则配置也将一并删除。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if ret != QMessageBox.StandardButton.Yes:
            return
        try:
            tid = task["id"]
            db_manager.execute_dest("DELETE FROM zczj_rule_base WHERE task_id = ?", (tid,))
            db_manager.execute_dest("DELETE FROM zczj_item_lib WHERE task_id = ?", (tid,))
            db_manager.execute_dest("DELETE FROM zczj_task WHERE id = ?", (tid,))
            if self.current_task and self.current_task["id"] == tid:
                self.current_task = None
                self.status_label.setText("当前任务：未选择")
            self.load_tasks()
        except Exception as e:
            QMessageBox.critical(self, "错误", f"删除任务失败：{e}")
