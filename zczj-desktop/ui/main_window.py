from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QPushButton, QLabel, QStackedWidget, QMessageBox, QFrame
)
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QFont

from ui.task_widget import TaskWidget
from ui.rule_config_widget import RuleConfigWidget
from ui.run_widget import RunWidget
from ui.settings_widget import SettingsWidget
from ui.dialogs import PasswordDialog
from core.db_manager import db_manager


NAV_ITEMS = [
    ("任务管理", 0),
    ("规则配置", 1),
    ("运行", 2),
    ("设置", 3),
]

NAV_STYLE = """
QPushButton {
    text-align: left;
    padding: 12px 20px;
    border: none;
    border-radius: 0;
    color: #ecf0f1;
    font-size: 14px;
    background: transparent;
}
QPushButton:hover {
    background: #34495e;
}
QPushButton:checked {
    background: #2980b9;
    border-left: 4px solid #1abc9c;
    font-weight: bold;
}
"""


class NavButton(QPushButton):
    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        self.setCheckable(True)
        self.setFixedHeight(48)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("自查自纠规则程序 v1.0")
        self.setMinimumSize(1200, 750)
        self._current_task = None
        self._setup_ui()

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        sidebar = QWidget()
        sidebar.setFixedWidth(200)
        sidebar.setStyleSheet("background: #2c3e50;")
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_layout.setSpacing(0)

        logo = QLabel("自查自纠\n规则程序")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setStyleSheet("color: white; font-size: 16px; font-weight: bold; padding: 24px 0;")
        sidebar_layout.addWidget(logo)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color: #34495e;")
        sidebar_layout.addWidget(sep)

        self._nav_btns = []
        for label, idx in NAV_ITEMS:
            btn = NavButton(label)
            btn.setStyleSheet(NAV_STYLE)
            btn.clicked.connect(lambda checked, i=idx: self._nav_to(i))
            sidebar_layout.addWidget(btn)
            self._nav_btns.append(btn)

        sidebar_layout.addStretch()

        self.task_status = QLabel("当前任务：未选择")
        self.task_status.setStyleSheet("color: #95a5a6; font-size: 11px; padding: 8px 12px;")
        self.task_status.setWordWrap(True)
        sidebar_layout.addWidget(self.task_status)

        root.addWidget(sidebar)

        self.stack = QStackedWidget()
        self.stack.setStyleSheet("background: #f5f6fa;")

        self.task_widget = TaskWidget()
        self.task_widget.task_selected.connect(self._on_task_selected)
        self.stack.addWidget(self.task_widget)

        self.rule_widget = RuleConfigWidget()
        self.stack.addWidget(self.rule_widget)

        self.run_widget = RunWidget()
        self.stack.addWidget(self.run_widget)

        self.settings_widget = SettingsWidget()
        self.stack.addWidget(self.settings_widget)

        root.addWidget(self.stack)

        self._nav_to(0)

    def _nav_to(self, index: int):
        if index == 3:
            dlg = PasswordDialog(self)
            if dlg.exec() != PasswordDialog.DialogCode.Accepted:
                self._restore_nav()
                return
            if not db_manager.verify_admin_password(dlg.get_password()):
                QMessageBox.warning(self, "验证失败", "管理员密码错误")
                self._restore_nav()
                return

        if index == 1 and not self._current_task:
            QMessageBox.information(self, "提示", "请先在任务管理中选择一个任务")
            self._restore_nav()
            return

        if index == 1 and self._current_task:
            self.rule_widget.set_task(self._current_task)

        if index == 2:
            self.run_widget.refresh_tasks()

        for i, btn in enumerate(self._nav_btns):
            btn.setChecked(i == index)
        self.stack.setCurrentIndex(index)

    def _restore_nav(self):
        current = self.stack.currentIndex()
        for i, btn in enumerate(self._nav_btns):
            btn.setChecked(i == current)

    def _on_task_selected(self, task: dict):
        self._current_task = task
        self.task_status.setText(
            f"当前任务：\n{task['task_name']}\n{str(task['em_s'])[:10]}~{str(task['em_e'])[:10]}"
        )
