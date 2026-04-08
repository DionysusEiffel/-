import sys
import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))

from PyQt6.QtWidgets import QApplication, QMessageBox
from PyQt6.QtGui import QFont
from ui.main_window import MainWindow
from core.db_manager import db_manager


def check_dest_db():
    cfg = db_manager.get_dest_config()
    if not cfg or not cfg.get("host") or not cfg.get("database"):
        QMessageBox.warning(
            None,
            "配置提醒",
            "尚未配置存数数据库连接。\n请在设置 → 数据库配置中完成配置后重启程序。"
        )
        return False
    ok, msg = db_manager.test_dest_connection()
    if not ok:
        QMessageBox.critical(
            None,
            "数据库连接失败",
            f"无法连接存数数据库：\n{msg}\n\n请检查 config.ini 中的数据库配置。"
        )
        return False
    return True


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("自查自纠规则程序")
    font = QFont("Microsoft YaHei", 10)
    app.setFont(font)
    app.setStyle("Fusion")

    check_dest_db()

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
