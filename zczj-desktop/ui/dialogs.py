from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QMessageBox, QDateTimeEdit, QFormLayout, QDialogButtonBox
)
from PyQt6.QtCore import QDateTime, Qt


class PasswordDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("管理员验证")
        self.setFixedSize(300, 140)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("请输入管理员密码："))
        self.pwd_edit = QLineEdit()
        self.pwd_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.pwd_edit.returnPressed.connect(self.accept)
        layout.addWidget(self.pwd_edit)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

    def get_password(self):
        return self.pwd_edit.text()


class TaskDialog(QDialog):
    def __init__(self, parent=None, task: dict = None):
        super().__init__(parent)
        self.setWindowTitle("编辑任务" if task else "新建任务")
        self.setMinimumWidth(400)
        layout = QFormLayout(self)

        self.name_edit = QLineEdit()
        if task:
            self.name_edit.setText(task.get("task_name", ""))
        layout.addRow("任务名称：", self.name_edit)

        self.start_dt = QDateTimeEdit()
        self.start_dt.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
        self.start_dt.setCalendarPopup(True)
        self.start_dt.setDateTime(QDateTime.currentDateTime().addDays(-30))
        if task and task.get("em_s"):
            dt = QDateTime.fromString(str(task["em_s"])[:19], "yyyy-MM-dd HH:mm:ss")
            self.start_dt.setDateTime(dt)
        layout.addRow("取数开始时间：", self.start_dt)

        self.end_dt = QDateTimeEdit()
        self.end_dt.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
        self.end_dt.setCalendarPopup(True)
        self.end_dt.setDateTime(QDateTime.currentDateTime())
        if task and task.get("em_e"):
            dt = QDateTime.fromString(str(task["em_e"])[:19], "yyyy-MM-dd HH:mm:ss")
            self.end_dt.setDateTime(dt)
        layout.addRow("取数结束时间：", self.end_dt)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self._on_accept)
        btns.rejected.connect(self.reject)
        layout.addRow(btns)

    def _on_accept(self):
        if not self.name_edit.text().strip():
            QMessageBox.warning(self, "提示", "请填写任务名称")
            return
        if self.start_dt.dateTime() >= self.end_dt.dateTime():
            QMessageBox.warning(self, "提示", "开始时间必须早于结束时间")
            return
        self.accept()

    def get_data(self) -> dict:
        return {
            "task_name": self.name_edit.text().strip(),
            "em_s": self.start_dt.dateTime().toString("yyyy-MM-dd HH:mm:ss"),
            "em_e": self.end_dt.dateTime().toString("yyyy-MM-dd HH:mm:ss"),
        }
