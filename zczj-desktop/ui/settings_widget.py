from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QMessageBox, QHeaderView,
    QTabWidget, QFormLayout, QLineEdit, QTextEdit, QSpinBox,
    QCheckBox, QGroupBox, QDialogButtonBox, QDialog, QComboBox,
    QScrollArea
)
from PyQt6.QtCore import Qt
from core.db_manager import db_manager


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


class DBConfigDialog(QDialog):
    def __init__(self, parent=None, data: dict = None):
        super().__init__(parent)
        self.setWindowTitle("数据库配置")
        self.setMinimumWidth(420)
        layout = QFormLayout(self)
        self.name_edit = QLineEdit(data.get("name", "") if data else "")
        self.host_edit = QLineEdit(data.get("host", "") if data else "")
        self.port_spin = QSpinBox()
        self.port_spin.setRange(1, 65535)
        self.port_spin.setValue(int(data.get("port", 1433)) if data else 1433)
        self.db_edit = QLineEdit(data.get("database", "") if data else "")
        self.user_edit = QLineEdit(data.get("username", "") if data else "")
        self.pwd_edit = QLineEdit(data.get("password", "") if data else "")
        self.pwd_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.enabled_chk = QCheckBox("启用")
        self.enabled_chk.setChecked(data.get("enabled", True) if data else True)
        layout.addRow("显示名称：", self.name_edit)
        layout.addRow("主机 IP：", self.host_edit)
        layout.addRow("端口：", self.port_spin)
        layout.addRow("数据库名：", self.db_edit)
        layout.addRow("用户名：", self.user_edit)
        layout.addRow("密码：", self.pwd_edit)
        layout.addRow("", self.enabled_chk)
        test_btn = QPushButton("测试连接")
        test_btn.clicked.connect(self._test)
        layout.addRow("", test_btn)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self._accept)
        btns.rejected.connect(self.reject)
        layout.addRow(btns)

    def _test(self):
        ok, msg = db_manager.test_source_connection(
            self.host_edit.text(), self.port_spin.value(),
            self.db_edit.text(), self.user_edit.text(), self.pwd_edit.text()
        )
        if ok:
            QMessageBox.information(self, "成功", msg)
        else:
            QMessageBox.warning(self, "失败", msg)

    def _accept(self):
        if not self.host_edit.text().strip() or not self.db_edit.text().strip():
            QMessageBox.warning(self, "提示", "请填写主机 IP 和数据库名")
            return
        self.accept()

    def get_data(self) -> dict:
        return {
            "name": self.name_edit.text().strip() or self.host_edit.text(),
            "host": self.host_edit.text().strip(),
            "port": self.port_spin.value(),
            "database": self.db_edit.text().strip(),
            "username": self.user_edit.text().strip(),
            "password": self.pwd_edit.text(),
            "enabled": self.enabled_chk.isChecked(),
        }


class DestDBWidget(QGroupBox):
    def __init__(self, parent=None):
        super().__init__("存数数据库（唯一）", parent)
        layout = QFormLayout(self)
        self.host_edit = QLineEdit()
        self.port_spin = QSpinBox()
        self.port_spin.setRange(1, 65535)
        self.port_spin.setValue(1433)
        self.db_edit = QLineEdit()
        self.user_edit = QLineEdit()
        self.pwd_edit = QLineEdit()
        self.pwd_edit.setEchoMode(QLineEdit.EchoMode.Password)
        layout.addRow("主机 IP：", self.host_edit)
        layout.addRow("端口：", self.port_spin)
        layout.addRow("数据库名：", self.db_edit)
        layout.addRow("用户名：", self.user_edit)
        layout.addRow("密码：", self.pwd_edit)
        btn_bar = QHBoxLayout()
        test_btn = QPushButton("测试连接")
        test_btn.clicked.connect(self._test)
        save_btn = QPushButton("保存")
        save_btn.setStyleSheet("background: #27ae60; color: white;")
        save_btn.clicked.connect(self._save)
        btn_bar.addWidget(test_btn)
        btn_bar.addWidget(save_btn)
        btn_bar.addStretch()
        layout.addRow("", btn_bar)
        self._load()

    def _load(self):
        cfg = db_manager.get_dest_config()
        if cfg:
            self.host_edit.setText(cfg["host"])
            self.port_spin.setValue(cfg["port"])
            self.db_edit.setText(cfg["database"])
            self.user_edit.setText(cfg["username"])
            self.pwd_edit.setText(cfg["password"])

    def _test(self):
        ok, msg = db_manager.test_source_connection(
            self.host_edit.text(), self.port_spin.value(),
            self.db_edit.text(), self.user_edit.text(), self.pwd_edit.text()
        )
        if ok:
            QMessageBox.information(self, "成功", msg)
        else:
            QMessageBox.warning(self, "失败", msg)

    def _save(self):
        db_manager.save_dest_config(
            self.host_edit.text().strip(),
            self.port_spin.value(),
            self.db_edit.text().strip(),
            self.user_edit.text().strip(),
            self.pwd_edit.text(),
        )
        QMessageBox.information(self, "成功", "存数数据库配置已保存")


class SourceDBWidget(QGroupBox):
    def __init__(self, parent=None):
        super().__init__("取数数据库（可多个）", parent)
        layout = QVBoxLayout(self)
        btn_bar = QHBoxLayout()
        btn_add = QPushButton("新增取数库")
        btn_add.clicked.connect(self._add)
        btn_edit = QPushButton("编辑")
        btn_edit.clicked.connect(self._edit)
        btn_del = QPushButton("删除")
        btn_del.clicked.connect(self._delete)
        btn_del.setStyleSheet("color: #e74c3c;")
        btn_bar.addWidget(btn_add)
        btn_bar.addWidget(btn_edit)
        btn_bar.addWidget(btn_del)
        btn_bar.addStretch()
        layout.addLayout(btn_bar)
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["名称", "主机", "端口", "数据库", "启用"])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        layout.addWidget(self.table)
        self._sources = db_manager.get_source_configs()
        self._render()

    def _render(self):
        self.table.setRowCount(len(self._sources))
        for r, src in enumerate(self._sources):
            self.table.setItem(r, 0, QTableWidgetItem(src["name"]))
            self.table.setItem(r, 1, QTableWidgetItem(src["host"]))
            self.table.setItem(r, 2, QTableWidgetItem(str(src["port"])))
            self.table.setItem(r, 3, QTableWidgetItem(src["database"]))
            self.table.setItem(r, 4, QTableWidgetItem("是" if src["enabled"] else "否"))

    def _add(self):
        dlg = DBConfigDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._sources.append(dlg.get_data())
            db_manager.save_source_configs(self._sources)
            self._render()

    def _edit(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "提示", "请先选择一条记录")
            return
        dlg = DBConfigDialog(self, data=self._sources[row])
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._sources[row] = dlg.get_data()
            db_manager.save_source_configs(self._sources)
            self._render()

    def _delete(self):
        row = self.table.currentRow()
        if row < 0:
            return
        self._sources.pop(row)
        db_manager.save_source_configs(self._sources)
        self._render()


class SQLConfigWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("参数占位符：{start_time} {end_time} {codeA} {codeB} {num} {dept_code}"))

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        form_layout = QVBoxLayout(container)

        self._editors = {}
        try:
            existing = {str(r["flag"]).strip(): r for r in db_manager.query_dest("SELECT * FROM zczj_rule_sql_config")}
        except Exception:
            existing = {}

        for flag, name in RULE_TYPES:
            group = QGroupBox(f"[{flag}] {name}")
            g_layout = QFormLayout(group)
            row_data = existing.get(flag, {})
            mz = QTextEdit(row_data.get("mz_sql") or "")
            mz.setFixedHeight(80)
            jz = QTextEdit(row_data.get("jz_sql") or "")
            jz.setFixedHeight(80)
            zy = QTextEdit(row_data.get("zy_sql") or "")
            zy.setFixedHeight(80)
            g_layout.addRow("门诊 SQL：", mz)
            g_layout.addRow("急诊 SQL：", jz)
            g_layout.addRow("住院 SQL：", zy)
            self._editors[flag] = {"mz_sql": mz, "jz_sql": jz, "zy_sql": zy}
            form_layout.addWidget(group)

        scroll.setWidget(container)
        layout.addWidget(scroll)

        btn_save = QPushButton("保存所有 SQL 配置")
        btn_save.setStyleSheet("background: #27ae60; color: white; padding: 6px 20px;")
        btn_save.clicked.connect(self._save)
        layout.addWidget(btn_save)

    def _save(self):
        conn = db_manager.dest_connection()
        try:
            cursor = conn.cursor()
            for flag, name in RULE_TYPES:
                eds = self._editors[flag]
                mz = eds["mz_sql"].toPlainText().strip() or None
                jz = eds["jz_sql"].toPlainText().strip() or None
                zy = eds["zy_sql"].toPlainText().strip() or None
                cursor.execute(
                    "IF EXISTS (SELECT 1 FROM zczj_rule_sql_config WHERE flag = ?) "
                    "UPDATE zczj_rule_sql_config SET mz_sql=?, jz_sql=?, zy_sql=? WHERE flag=? "
                    "ELSE INSERT INTO zczj_rule_sql_config (flag, rule_name, mz_sql, jz_sql, zy_sql) VALUES (?,?,?,?,?)",
                    (flag, mz, jz, zy, flag, flag, name, mz, jz, zy),
                )
            conn.commit()
            QMessageBox.information(self, "成功", "SQL 配置已保存")
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "错误", f"保存失败：{e}")
        finally:
            conn.close()


class ResponseTypeWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("配置 responce_type 字段在导出时的中文显示，未匹配的显示为"其他""))
        btn_bar = QHBoxLayout()
        btn_add = QPushButton("新增")
        btn_add.clicked.connect(self._add_row)
        btn_del = QPushButton("删除选中")
        btn_del.clicked.connect(self._delete_row)
        btn_save = QPushButton("保存")
        btn_save.setStyleSheet("background: #27ae60; color: white;")
        btn_save.clicked.connect(self._save)
        btn_bar.addWidget(btn_add)
        btn_bar.addWidget(btn_del)
        btn_bar.addWidget(btn_save)
        btn_bar.addStretch()
        layout.addLayout(btn_bar)
        self.table = QTableWidget()
        self.table.setColumnCount(2)
        self.table.setHorizontalHeaderLabels(["原始标记码", "中文名称"])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        layout.addWidget(self.table)
        self._load()

    def _load(self):
        try:
            rows = db_manager.query_dest("SELECT code, label FROM zczj_responce_type_map ORDER BY id")
        except Exception:
            rows = []
        self.table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            self.table.setItem(r, 0, QTableWidgetItem(row["code"] or ""))
            self.table.setItem(r, 1, QTableWidgetItem(row["label"] or ""))

    def _add_row(self):
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem(""))
        self.table.setItem(row, 1, QTableWidgetItem(""))

    def _delete_row(self):
        row = self.table.currentRow()
        if row >= 0:
            self.table.removeRow(row)

    def _save(self):
        conn = db_manager.dest_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM zczj_responce_type_map")
            for r in range(self.table.rowCount()):
                code = (self.table.item(r, 0).text() if self.table.item(r, 0) else "").strip()
                label = (self.table.item(r, 1).text() if self.table.item(r, 1) else "").strip()
                if code:
                    cursor.execute("INSERT INTO zczj_responce_type_map (code, label) VALUES (?, ?)", (code, label))
            conn.commit()
            QMessageBox.information(self, "成功", "身份标记映射已保存")
        except Exception as e:
            conn.rollback()
            QMessageBox.critical(self, "错误", f"保存失败：{e}")
        finally:
            conn.close()


class SettingsWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        title = QLabel("系统设置")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #2c3e50;")
        layout.addWidget(title)

        tabs = QTabWidget()
        layout.addWidget(tabs)

        db_tab = QWidget()
        db_layout = QVBoxLayout(db_tab)
        db_layout.addWidget(DestDBWidget())
        db_layout.addWidget(SourceDBWidget())
        tabs.addTab(db_tab, "数据库配置")

        sql_widget = SQLConfigWidget()
        tabs.addTab(sql_widget, "取数规则 SQL 配置")

        rt_widget = ResponseTypeWidget()
        tabs.addTab(rt_widget, "身份标记映射")

        pwd_group = QGroupBox("修改管理员密码")
        pwd_layout = QFormLayout(pwd_group)
        self.old_pwd = QLineEdit()
        self.old_pwd.setEchoMode(QLineEdit.EchoMode.Password)
        self.new_pwd = QLineEdit()
        self.new_pwd.setEchoMode(QLineEdit.EchoMode.Password)
        self.new_pwd2 = QLineEdit()
        self.new_pwd2.setEchoMode(QLineEdit.EchoMode.Password)
        pwd_layout.addRow("当前密码：", self.old_pwd)
        pwd_layout.addRow("新密码：", self.new_pwd)
        pwd_layout.addRow("确认新密码：", self.new_pwd2)
        btn_change = QPushButton("修改密码")
        btn_change.clicked.connect(self._change_pwd)
        pwd_layout.addRow("", btn_change)
        tabs.addTab(pwd_group, "管理员密码")

    def _change_pwd(self):
        if not db_manager.verify_admin_password(self.old_pwd.text()):
            QMessageBox.warning(self, "失败", "当前密码不正确")
            return
        if self.new_pwd.text() != self.new_pwd2.text():
            QMessageBox.warning(self, "失败", "两次输入的新密码不一致")
            return
        if not self.new_pwd.text():
            QMessageBox.warning(self, "失败", "新密码不能为空")
            return
        db_manager.set_admin_password(self.new_pwd.text())
        QMessageBox.information(self, "成功", "密码已修改")
        self.old_pwd.clear()
        self.new_pwd.clear()
        self.new_pwd2.clear()
