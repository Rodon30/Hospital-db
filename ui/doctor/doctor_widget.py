# ui/doctor/doctor_widget.py
# Модуль «Робоче місце лікаря» — перегляд розкладу та відкриття ЄМК

from datetime import datetime, date

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QSplitter, QGroupBox,
    QLabel, QTableWidget, QTableWidgetItem, QHeaderView,
    QPushButton, QComboBox, QDateEdit, QMessageBox,
)
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QFont


def _fmt_dt(s):
    if not s:
        return ''
    try:
        return datetime.strptime(s[:16], '%Y-%m-%d %H:%M').strftime('%d.%m.%Y  %H:%M')
    except Exception:
        return s


STATUS_COLOR = {
    'заплановано': '#2980b9',
    'підтверджено': '#27ae60',
    'завершено':    '#7f8c8d',
    'скасовано':    '#c0392b',
    "не з'явився":  '#e67e22',
}


class DoctorWidget(QWidget):
    """Головний віджет «Робоче місце лікаря»."""

    APPT_COLS = ['Час', 'Пацієнт', 'Причина', 'Телефон', 'Статус']

    def __init__(self, db, user: dict):
        super().__init__()
        self.db = db
        self.user = user
        self._setup_ui()
        self._load_appointments()

    # ------------------------------------------------------------------

    def _setup_ui(self):
        main = QVBoxLayout()
        main.setContentsMargins(12, 12, 12, 12)
        main.setSpacing(10)

        # --- Фільтр ---
        filter_box = QGroupBox("Фільтр розкладу")
        fl = QHBoxLayout()
        fl.setSpacing(10)

        fl.addWidget(QLabel("Дата:"))
        self.date_edit = QDateEdit(QDate.currentDate())
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd.MM.yyyy")
        self.date_edit.setMinimumHeight(28)
        self.date_edit.dateChanged.connect(self._load_appointments)
        fl.addWidget(self.date_edit)

        fl.addWidget(QLabel("Лікар:"))
        self.doc_combo = QComboBox()
        self.doc_combo.setMinimumWidth(260)
        self._populate_doctors()
        self.doc_combo.currentIndexChanged.connect(self._load_appointments)
        fl.addWidget(self.doc_combo)

        btn_today = QPushButton("Сьогодні")
        btn_today.setFixedWidth(90)
        btn_today.clicked.connect(self._go_today)
        fl.addWidget(btn_today)
        fl.addStretch()

        filter_box.setLayout(fl)
        main.addWidget(filter_box)

        # --- Splitter: таблиця | панель інформації ---
        splitter = QSplitter(Qt.Horizontal)

        # Таблиця записів
        left = QGroupBox("Список записів")
        lv = QVBoxLayout()

        self.appt_table = QTableWidget()
        self.appt_table.setColumnCount(len(self.APPT_COLS))
        self.appt_table.setHorizontalHeaderLabels(self.APPT_COLS)
        self.appt_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.appt_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.appt_table.setAlternatingRowColors(True)
        self.appt_table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.appt_table.horizontalHeader().setStretchLastSection(True)
        self.appt_table.setColumnWidth(0, 130)
        self.appt_table.setColumnWidth(3, 120)
        self.appt_table.setColumnWidth(4, 110)
        self.appt_table.itemSelectionChanged.connect(self._on_select)
        self.appt_table.doubleClicked.connect(self._open_emr)

        lv.addWidget(self.appt_table)
        left.setLayout(lv)
        splitter.addWidget(left)

        # Права панель
        right = QGroupBox("Пацієнт та дії")
        rv = QVBoxLayout()
        rv.setSpacing(12)

        self.info_label = QLabel("Оберіть пацієнта зі списку")
        self.info_label.setFont(QFont("Arial", 10))
        self.info_label.setWordWrap(True)
        self.info_label.setAlignment(Qt.AlignTop)
        self.info_label.setStyleSheet("padding:8px; background:#f8f9fa; border-radius:4px;")
        self.info_label.setMinimumHeight(140)
        rv.addWidget(self.info_label)

        self.btn_emr    = QPushButton("Відкрити ЄМК")
        self.btn_new    = QPushButton("Новий прийом без запису")
        self.btn_done   = QPushButton("Позначити: Завершено")
        self.btn_cancel_appt = QPushButton("Скасувати запис")
        self.btn_cancel_appt.setStyleSheet(
            "background-color:#c0392b;color:white;padding:6px 16px;border-radius:4px;")

        for b in (self.btn_emr, self.btn_new, self.btn_done, self.btn_cancel_appt):
            b.setMinimumHeight(34)
            rv.addWidget(b)

        rv.addStretch()
        right.setLayout(rv)
        splitter.addWidget(right)
        splitter.setSizes([700, 300])

        main.addWidget(splitter, 1)
        self.setLayout(main)

        # Підключення кнопок
        self.btn_emr.clicked.connect(self._open_emr)
        self.btn_new.clicked.connect(self._new_visit)
        self.btn_done.clicked.connect(lambda: self._set_status('завершено'))
        self.btn_cancel_appt.clicked.connect(lambda: self._set_status('скасовано'))

    # ------------------------------------------------------------------

    def _populate_doctors(self):
        self.doc_combo.clear()
        self.doc_combo.addItem("— Усі лікарі —", None)
        for d in self.db.get_all_doctors():
            self.doc_combo.addItem(
                f"{d['last_name']} {d['first_name']} — {d['specialty']}", d['id'])

        # Якщо поточний користувач — лікар, обрати його автоматично
        if self.user.get('role_name') == 'doctor' and self.user.get('doctor_id'):
            for i in range(self.doc_combo.count()):
                if self.doc_combo.itemData(i) == self.user['doctor_id']:
                    self.doc_combo.setCurrentIndex(i)
                    break

    def _go_today(self):
        self.date_edit.setDate(QDate.currentDate())

    def _load_appointments(self):
        qd = self.date_edit.date()
        date_str = f"{qd.year():04d}-{qd.month():02d}-{qd.day():02d}"
        doc_id   = self.doc_combo.currentData()
        appts    = self.db.get_appointments(doctor_id=doc_id, date_str=date_str)

        self.appt_table.setRowCount(len(appts))
        for row, a in enumerate(appts):
            vals = [
                _fmt_dt(a.get('scheduled_at', '')),
                a.get('patient_name', ''),
                a.get('visit_reason', '') or '',
                a.get('patient_phone', '') or '',
                a.get('status', ''),
            ]
            for col, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                # Зберігаємо id у колонці 0
                if col == 0:
                    item.setData(Qt.UserRole, a['id'])
                    item.setData(Qt.UserRole + 1, a.get('patient_id'))
                self.appt_table.setItem(row, col, item)

            # Колір статусу
            status = a.get('status', '')
            color  = STATUS_COLOR.get(status, '#000')
            status_item = self.appt_table.item(row, 4)
            if status_item:
                status_item.setForeground(
                    __import__('PyQt5.QtGui', fromlist=['QColor']).QColor(color))

        self._update_info_label(None)

    def _get_selected_ids(self):
        row = self.appt_table.currentRow()
        if row < 0:
            return None, None
        item = self.appt_table.item(row, 0)
        if not item:
            return None, None
        return item.data(Qt.UserRole), item.data(Qt.UserRole + 1)

    def _on_select(self):
        appt_id, patient_id = self._get_selected_ids()
        if patient_id:
            p = self.db.get_patient(patient_id)
            if p:
                name = (f"{p.get('last_name','')} {p.get('first_name','')} "
                        f"{p.get('middle_name','') or ''}").strip()
                dob  = ''
                if p.get('date_of_birth'):
                    try:
                        d = datetime.strptime(p['date_of_birth'][:10], '%Y-%m-%d')
                        age = (date.today() - d.date()).days // 365
                        dob = f"{d.strftime('%d.%m.%Y')} ({age} р.)"
                    except Exception:
                        dob = p['date_of_birth']
                self.info_label.setText(
                    f"<b>{name}</b><br>"
                    f"ЄМК: {p.get('emk_number','—')}<br>"
                    f"ІПН: {p.get('ipn','—')}<br>"
                    f"Народження: {dob}<br>"
                    f"Телефон: {p.get('phone','—')}<br>"
                    f"Алергії: {p.get('allergies','—')}"
                )
        else:
            self._update_info_label(None)

    def _update_info_label(self, _):
        self.info_label.setText("Оберіть пацієнта зі списку")

    def _open_emr(self):
        _, patient_id = self._get_selected_ids()
        if not patient_id:
            QMessageBox.warning(self, 'Увага', 'Оберіть запис зі списку')
            return
        from ui.doctor.emr_widget import EMRWidget
        EMRWidget(self.db, self.user, patient_id, parent=self).exec_()
        self._load_appointments()

    def _new_visit(self):
        """Новий прийом без попереднього запису — вибір пацієнта."""
        patients = self.db.get_all_patients()
        if not patients:
            QMessageBox.information(self, 'Інформація', 'У базі немає пацієнтів')
            return

        from PyQt5.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout
        dlg = QDialog(self)
        dlg.setWindowTitle("Обрати пацієнта для прийому")
        dlg.setMinimumSize(500, 120)
        dlg.setWindowFlags(dlg.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        combo = QComboBox()
        for p in patients:
            combo.addItem(
                f"{p['last_name']} {p['first_name']} "
                f"{p.get('middle_name','') or ''}  | {p.get('ipn','') or p.get('emk_number','')}",
                p['id']
            )

        btn_ok = QPushButton("Відкрити ЄМК")
        btn_cancel = QPushButton("Скасувати")
        btn_cancel.setStyleSheet(
            "background-color:#6c757d;color:white;padding:6px 16px;border-radius:4px;")

        brow = QHBoxLayout()
        brow.addWidget(btn_ok)
        brow.addWidget(btn_cancel)

        v = QVBoxLayout()
        v.addWidget(QLabel("Пацієнт:"))
        v.addWidget(combo)
        v.addLayout(brow)
        dlg.setLayout(v)

        def ok():
            pid = combo.currentData()
            dlg.accept()
            from ui.doctor.emr_widget import EMRWidget
            EMRWidget(self.db, self.user, pid, parent=self).exec_()
            self._load_appointments()

        btn_ok.clicked.connect(ok)
        btn_cancel.clicked.connect(dlg.reject)
        dlg.exec_()

    def _set_status(self, status: str):
        appt_id, _ = self._get_selected_ids()
        if not appt_id:
            QMessageBox.warning(self, 'Увага', 'Оберіть запис зі списку')
            return
        self.db.update_appointment_status(appt_id, status)
        self.db.log_action(
            self.user['id'], 'UPDATE', 'appointments',
            appt_id, f"Статус → {status}"
        )
        self._load_appointments()
