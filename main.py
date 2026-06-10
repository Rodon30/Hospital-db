# main.py — Точка входу МІС «Медичний кабінет»
# Запуск: python main.py  або  run.bat

import sys
import os

# Додаємо корінь проекту до шляхів імпорту
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt5.QtWidgets import QApplication, QMessageBox
from PyQt5.QtGui import QFont

from database.connection import DatabaseManager
from ui.auth.login_dialog import LoginDialog
from ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    app.setFont(QFont('Arial', 10))

    # Шлях до БД у тій самій папці, що й main.py
    db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hospital.db')
    db = DatabaseManager(db_path)

    try:
        db.initialize()
    except Exception as e:
        QMessageBox.critical(None, 'Помилка ініціалізації БД', str(e))
        sys.exit(1)

    # Авторизація
    login_dlg = LoginDialog(db)
    if login_dlg.exec_() != LoginDialog.Accepted:
        db.close()
        sys.exit(0)

    user = login_dlg.current_user

    # Головне вікно
    window = MainWindow(db, user)
    window.show()

    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
