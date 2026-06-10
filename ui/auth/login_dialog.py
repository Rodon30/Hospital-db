# ui/auth/login_dialog.py
# Діалог авторизації в МІС

from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QMessageBox, QFrame,
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QIcon


class LoginDialog(QDialog):
    """Діалог введення логіна та пароля."""

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.current_user = None
        self._setup_ui()

    def _setup_ui(self):
        self.setWindowTitle("МІС — Авторизація")
        self.setFixedSize(420, 340)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        main = QVBoxLayout()
        main.setContentsMargins(40, 30, 40, 30)
        main.setSpacing(16)

        # Заголовок
        title = QLabel("Медичний кабінет")
        title.setFont(QFont("Arial", 16, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("color: #1a5276;")
        main.addWidget(title)

        subtitle = QLabel("Інформаційна система")
        subtitle.setFont(QFont("Arial", 10))
        subtitle.setAlignment(Qt.AlignCenter)
        subtitle.setStyleSheet("color: #555;")
        main.addWidget(subtitle)

        # Роздільник
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("color: #1a5276;")
        main.addWidget(line)

        # Форма
        lbl_login = QLabel("Логін:")
        lbl_login.setFont(QFont("Arial", 10))
        main.addWidget(lbl_login)

        self.login_edit = QLineEdit()
        self.login_edit.setPlaceholderText("Введіть логін")
        self.login_edit.setFont(QFont("Arial", 10))
        self.login_edit.setMinimumHeight(32)
        main.addWidget(self.login_edit)

        lbl_pwd = QLabel("Пароль:")
        lbl_pwd.setFont(QFont("Arial", 10))
        main.addWidget(lbl_pwd)

        self.pwd_edit = QLineEdit()
        self.pwd_edit.setEchoMode(QLineEdit.Password)
        self.pwd_edit.setPlaceholderText("Введіть пароль")
        self.pwd_edit.setFont(QFont("Arial", 10))
        self.pwd_edit.setMinimumHeight(32)
        self.pwd_edit.returnPressed.connect(self._do_login)
        main.addWidget(self.pwd_edit)

        # Помилка
        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color: red; font-size: 10px;")
        self.error_label.setAlignment(Qt.AlignCenter)
        main.addWidget(self.error_label)

        # Кнопка
        login_btn = QPushButton("Увійти")
        login_btn.setFont(QFont("Arial", 11, QFont.Bold))
        login_btn.setMinimumHeight(38)
        login_btn.setStyleSheet("""
            QPushButton {
                background-color: #1a5276;
                color: white;
                border-radius: 5px;
            }
            QPushButton:hover { background-color: #2980b9; }
            QPushButton:pressed { background-color: #154360; }
        """)
        login_btn.clicked.connect(self._do_login)
        main.addWidget(login_btn)

        # Підказка
        hint = QLabel("Тест: admin / admin123  |  ivanchenko / doctor123")
        hint.setFont(QFont("Arial", 8))
        hint.setAlignment(Qt.AlignCenter)
        hint.setStyleSheet("color: #888;")
        main.addWidget(hint)

        self.setLayout(main)
        self.login_edit.setFocus()

    def _do_login(self):
        login = self.login_edit.text().strip()
        pwd   = self.pwd_edit.text()

        if not login or not pwd:
            self.error_label.setText("Введіть логін та пароль")
            return

        user = self.db.authenticate_user(login, pwd)
        if user:
            self.current_user = user
            self.accept()
        else:
            self.error_label.setText("Невірний логін або пароль")
            self.pwd_edit.clear()
            self.pwd_edit.setFocus()
