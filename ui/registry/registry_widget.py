# ui/registry/registry_widget.py
# Модуль «Реєстратура» — пошук пацієнтів, запис до лікаря

from datetime import datetime

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QTableWidget, QTableWidgetItem, QHeaderView,
    QMessageBox, QDialog, QFormLayout, QComboBox, QDateTimeEdit,
    QGroupBox,
)
from PyQt5.QtCore import Qt, QDateTime
from PyQt5.QtGui import QFont


def _fmt_date(s):
    if not s:
        return ''
    try:
        return datetime.strptime(s[:10], '%Y-%m-%d').strftime('%d.%m.%Y')
    except Exception:
        return s


class RegistryWidget(QWidget):
    """Головний віджет модуля «Реєстратура»."""

    COLUMNS = ['ID', 'Прізвище', "Ім'я", 'По батькові', 'ІПН/РНОКПП',
               'Номер ЄМК', 'Дата нар.', 'Стать', 'Телефон']

    def __init__(self, db, user: dict):
        super().__init__()
        self.db = db
        self.user = user
        self._setup_ui()
        self.load_patients()

    # ------------------------------------------------------------------
    # ПОБУДОВА ІНТЕРФЕЙСУ
    # ------------------------------------------------------------------

    def _setup_ui(self):
        main = QVBoxLayout()
        main.setContentsMargins(12, 12, 12, 12)
        main.setSpacing(8)

        # --- Пошук ---
        search_group = QGroupBox("Пошук пацієнта")
        sl = QHBoxLayout()
        sl.setSpacing(8)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(
            "Введіть ПІБ, ІПН/РНОКПП або номер ЄМК...")
        self.search_edit.setMinimumHeight(30)
        self.search_edit.textChanged.connect(self._on_search)

        btn_clear = QPushButton("Очистити")
        btn_clear.setFixedWidth(90)
        btn_clear.clicked.connect(self._clear_search)

        sl.addWidget(QLabel("Пошук:"))
        sl.addWidget(self.search_edit, 1)
        sl.addWidget(btn_clear)
        search_group.setLayout(sl)
        main.addWidget(search_group)

        # --- Таблиця пацієнтів ---
        self.table = QTableWidget()
        self.table.setColumnCount(len(self.COLUMNS))
        self.table.setHorizontalHeaderLabels(self.COLUMNS)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 45)
        self.table.setColumnWidth(4, 115)
        self.table.setColumnWidth(5, 115)
        self.table.doubleClicked.connect(self._view_emr)
        self.table.setMinimumHeight(320)
        main.addWidget(self.table, 1)

        # --- Кнопки дій ---
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(8)

        self.btn_new   = QPushButton("+ Новий пацієнт")
        self.btn_edit  = QPushButton("Редагувати")
        self.btn_emr   = QPushButton("Переглянути ЄМК")
        self.btn_appt  = QPushButton("Записати до лікаря")

        for b in (self.btn_new, self.btn_edit, self.btn_emr, self.btn_appt):
            b.setMinimumHeight(34)
            btn_layout.addWidget(b)
        btn_layout.addStretch()

        count_lbl_prefix = QLabel("Знайдено пацієнтів:")
        count_lbl_prefix.setFont(QFont("Arial", 9))
        self.count_label = QLabel("0")
        self.count_label.setFont(QFont("Arial", 9, QFont.Bold))
        self.count_label.setStyleSheet("color:#1a5276;")
        btn_layout.addWidget(count_lbl_prefix)
        btn_layout.addWidget(self.count_label)

        main.addLayout(btn_layout)

        self.btn_new.clicked.connect(self._add_patient)
        self.btn_edit.clicked.connect(self._edit_patient)
        self.btn_emr.clicked.connect(self._view_emr)
        self.btn_appt.clicked.connect(self._schedule_appointment)

        self.setLayout(main)

    # ------------------------------------------------------------------
    # ЗАВАНТАЖЕННЯ ДАНИХ
    # ------------------------------------------------------------------

    def load_patients(self, query: str = ''):
        if query:
            patients = self.db.search_patients(query)
        else:
            patients = self.db.get_all_patients()

        self.table.setRowCount(len(patients))
        for row, p in enumerate(patients):
            vals = [
                str(p['id']),
                p.get('last_name', '') or '',
                p.get('first_name', '') or '',
                p.get('middle_name', '') or '',
                p.get('ipn', '') or '',
                p.get('emk_number', '') or '',
                _fmt_date(p.get('date_of_birth', '')),
                p.get('gender', '') or '',
                p.get('phone', '') or '',
            ]
            for col, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                self.table.setItem(row, col, item)

        self.count_label.setText(str(len(patients)))

    def _get_selected_id(self) -> int | None:
        row = self.table.currentRow()
        if row >= 0:
            return int(self.table.item(row, 0).text())
        return None

    # ------------------------------------------------------------------
    # СЛОТИ
    # ------------------------------------------------------------------

    def _on_search(self):
        self.load_patients(self.search_edit.text().strip())

    def _clear_search(self):
        self.search_edit.clear()
        self.load_patients()

    def _add_patient(self):
        from ui.registry.patient_form import PatientForm
        dlg = PatientForm(self.db, self.user, parent=self)
        if dlg.exec_() == QDialog.Accepted:
            self.load_patients(self.search_edit.text().strip())

    def _edit_patient(self):
        pid = self._get_selected_id()
        if pid is None:
            QMessageBox.warning(self, 'Увага', 'Оберіть пацієнта зі списку')
            return
        from ui.registry.patient_form import PatientForm
        dlg = PatientForm(self.db, self.user, patient_id=pid, parent=self)
        if dlg.exec_() == QDialog.Accepted:
            self.load_patients(self.search_edit.text().strip())

    def _view_emr(self):
        pid = self._get_selected_id()
        if pid is None:
            QMessageBox.warning(self, 'Увага', 'Оберіть пацієнта зі списку')
            return
        from ui.doctor.emr_widget import EMRWidget
        dlg = EMRWidget(self.db, self.user, pid, parent=self)
        dlg.exec_()

    def _schedule_appointment(self):
        pid = self._get_selected_id()
        if pid is None:
            QMessageBox.warning(self, 'Увага', 'Оберіть пацієнта зі списку')
            return
        self._open_appointment_dialog(pid)

    # ------------------------------------------------------------------
    # ДІАЛОГ «ЗАПИС ДО ЛІКАРЯ»
    # ------------------------------------------------------------------

    def _open_appointment_dialog(self, patient_id: int):
        patient = self.db.get_patient(patient_id)
        doctors = self.db.get_all_doctors()

        dlg = QDialog(self)
        dlg.setWindowTitle("Запис до лікаря")
        dlg.setMinimumWidth(460)
        dlg.setWindowFlags(dlg.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        form = QFormLayout()
        form.setSpacing(10)

        p_name = (f"{patient['last_name']} {patient['first_name']} "
                  f"{patient.get('middle_name','') or ''}").strip()
        form.addRow("Пацієнт:", QLabel(f"<b>{p_name}</b>"))

        doc_combo = QComboBox()
        for d in doctors:
            lbl = (f"{d['last_name']} {d['first_name']} "
                   f"— {d['specialty']}")
            doc_combo.addItem(lbl, d['id'])
        form.addRow("Лікар:", doc_combo)

        dt_edit = QDateTimeEdit(QDateTime.currentDateTime().addSecs(3600))
        dt_edit.setCalendarPopup(True)
        dt_edit.setDisplayFormat("dd.MM.yyyy  HH:mm")
        dt_edit.setMinimumHeight(30)
        form.addRow("Дата та час:", dt_edit)

        reason_edit = QLineEdit()
        reason_edit.setPlaceholderText("Причина звернення")
        form.addRow("Причина:", reason_edit)

        btn_row = QHBoxLayout()
        btn_save   = QPushButton("Зберегти")
        btn_cancel = QPushButton("Скасувати")
        btn_cancel.setStyleSheet(
            "background-color:#6c757d; color:white; padding:6px 16px; border-radius:4px;")
        btn_row.addWidget(btn_save)
        btn_row.addWidget(btn_cancel)

        outer = QVBoxLayout()
        outer.addLayout(form)
        outer.addSpacing(8)
        outer.addLayout(btn_row)
        dlg.setLayout(outer)

        def save():
            dt = dt_edit.dateTime().toPyDateTime()
            self.db.add_appointment({
                'patient_id':       patient_id,
                'doctor_id':        doc_combo.currentData(),
                'scheduled_at':     dt.strftime('%Y-%m-%d %H:%M:%S'),
                'duration_minutes': 30,
                'visit_reason':     reason_edit.text().strip(),
                'notes':            '',
                'created_by':       self.user['id'],
            })
            self.db.log_action(
                self.user['id'], 'CREATE', 'appointments',
                details=f"Запис пацієнта id={patient_id}"
            )
            QMessageBox.information(dlg, 'Збережено',
                                    'Запис до лікаря успішно створено!')
            dlg.accept()

        btn_save.clicked.connect(save)
        btn_cancel.clicked.connect(dlg.reject)
        dlg.exec_()
