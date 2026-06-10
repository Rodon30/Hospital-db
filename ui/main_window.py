# ui/main_window.py
# Головне вікно МІС з вкладками модулів

from PyQt5.QtWidgets import (
    QMainWindow, QTabWidget, QStatusBar, QLabel
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont

from ui.registry.registry_widget import RegistryWidget
from ui.doctor.doctor_widget import DoctorWidget
from ui.finance.reports_widget import ReportsWidget


class MainWindow(QMainWindow):
    """Головне вікно системи — три модулі у вигляді вкладок."""

    def __init__(self, db, user: dict):
        super().__init__()
        self.db = db
        self.user = user
        self._setup_ui()
        self._apply_stylesheet()

    def _setup_ui(self):
        role_ua = {
            'admin': 'Адміністратор',
            'doctor': 'Лікар',
            'registrar': 'Реєстратор',
            'nurse': 'Медсестра',
        }.get(self.user.get('role_name', ''), self.user.get('role_name', ''))

        self.setWindowTitle(
            f"МІС Медичний кабінет  —  "
            f"{self.user['full_name']}  [{role_ua}]"
        )
        self.setMinimumSize(1200, 720)
        self.resize(1400, 800)

        # Вкладки
        self.tabs = QTabWidget()
        self.tabs.setFont(QFont("Arial", 10))
        self.tabs.setTabPosition(QTabWidget.North)

        # Модуль Реєстратура
        self.registry_widget = RegistryWidget(self.db, self.user)
        self.tabs.addTab(self.registry_widget, "  Реєстратура  ")

        # Модуль Лікар
        self.doctor_widget = DoctorWidget(self.db, self.user)
        self.tabs.addTab(self.doctor_widget, "  Робоче місце лікаря  ")

        # Модуль Фінанси
        self.reports_widget = ReportsWidget(self.db, self.user)
        self.tabs.addTab(self.reports_widget, "  Фінанси та звітність  ")

        # Обмеження ролей
        role = self.user.get('role_name', '')
        if role == 'registrar':
            self.tabs.setTabEnabled(1, False)   # без вкладки лікаря
        elif role == 'nurse':
            self.tabs.setTabEnabled(2, False)   # без фінансів

        self.setCentralWidget(self.tabs)

        # Статус-бар
        sb = QStatusBar()
        sb.setFont(QFont("Arial", 9))
        sb.showMessage(
            f"Користувач: {self.user['full_name']}  |  Роль: {role_ua}  "
            f"|  МІС Медичний кабінет v1.0"
        )
        self.setStatusBar(sb)

        self.db.log_action(
            self.user['id'], 'LOGIN',
            details=f"Вхід в систему: {self.user['login']}"
        )

    def _apply_stylesheet(self):
        self.setStyleSheet("""
            QMainWindow { background: #f0f4f8; }
            QTabWidget::pane {
                border: 1px solid #c0c8d0;
                background: white;
            }
            QTabBar::tab {
                background: #d6e4f0;
                color: #1a3a5c;
                padding: 8px 18px;
                font-weight: bold;
                font-size: 10pt;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
                margin-right: 2px;
            }
            QTabBar::tab:selected {
                background: #1a5276;
                color: white;
            }
            QTabBar::tab:disabled {
                background: #e8ecef;
                color: #aaa;
            }
            QPushButton {
                background-color: #1a5276;
                color: white;
                border: none;
                padding: 6px 16px;
                border-radius: 4px;
                font-size: 10pt;
            }
            QPushButton:hover  { background-color: #2980b9; }
            QPushButton:pressed{ background-color: #154360; }
            QPushButton:disabled { background-color: #aab7b8; }
            QLineEdit, QComboBox, QDateEdit, QDateTimeEdit, QSpinBox, QTextEdit {
                border: 1px solid #b0bec5;
                border-radius: 3px;
                padding: 4px 6px;
                background: white;
                font-size: 10pt;
            }
            QTableWidget {
                gridline-color: #dee2e6;
                selection-background-color: #d6eaf8;
                selection-color: #1a3a5c;
                font-size: 10pt;
            }
            QHeaderView::section {
                background-color: #1a5276;
                color: white;
                padding: 5px;
                font-weight: bold;
                font-size: 10pt;
            }
            QGroupBox {
                font-weight: bold;
                border: 1px solid #b0bec5;
                border-radius: 5px;
                margin-top: 8px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                color: #1a5276;
            }
        """)

    def closeEvent(self, event):
        self.db.log_action(
            self.user['id'], 'LOGOUT',
            details=f"Вихід: {self.user['login']}"
        )
        self.db.close()
        event.accept()
