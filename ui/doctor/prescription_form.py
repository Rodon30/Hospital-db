# ui/doctor/prescription_form.py
# Діалог виписки електронного рецепта (ePrescription)

from datetime import datetime, timedelta

from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QLineEdit, QPushButton, QComboBox,
    QDateEdit, QCheckBox, QSpinBox, QTextEdit,
    QMessageBox, QGroupBox,
)
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QFont


class PrescriptionForm(QDialog):
    """Форма для виписки електронного рецепта."""

    FREQUENCIES = [
        '1 раз на добу', '2 рази на добу', '3 рази на добу',
        '4 рази на добу', 'кожні 8 годин', 'кожні 12 годин',
        'за потребою', 'одноразово', 'інше',
    ]

    def __init__(self, db, user: dict, visit_id: int,
                 patient_id: int, doctor_id: int, parent=None):
        super().__init__(parent)
        self.db = db
        self.user = user
        self.visit_id   = visit_id
        self.patient_id = patient_id
        self.doctor_id  = doctor_id
        self.saved_prescription_id = None
        self._setup_ui()

    def _setup_ui(self):
        self.setWindowTitle("Електронний рецепт (ePrescription)")
        self.setMinimumWidth(520)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        main = QVBoxLayout()
        main.setSpacing(10)

        # --- Препарат ---
        med_group = QGroupBox("Препарат")
        mf = QFormLayout()
        mf.setSpacing(8)

        self.med_search = QLineEdit()
        self.med_search.setPlaceholderText("Введіть назву препарату для пошуку...")
        self.med_search.textChanged.connect(self._search_medications)

        self.med_combo = QComboBox()
        self.med_combo.setMinimumHeight(28)
        self.med_combo.currentIndexChanged.connect(self._on_med_selected)
        self._load_all_medications()

        self.avail_check = QCheckBox("Програма «Доступні ліки»")
        self.avail_check.setEnabled(False)

        mf.addRow("Пошук:", self.med_search)
        mf.addRow("Препарат *:", self.med_combo)
        mf.addRow("", self.avail_check)
        med_group.setLayout(mf)
        main.addWidget(med_group)

        # --- Призначення ---
        rx_group = QGroupBox("Призначення")
        rf = QFormLayout()
        rf.setSpacing(8)

        self.dosage_edit = QLineEdit()
        self.dosage_edit.setPlaceholderText("напр. 500 мг або 1 таблетка")

        self.freq_combo = QComboBox()
        self.freq_combo.addItems(self.FREQUENCIES)

        self.duration_spin = QSpinBox()
        self.duration_spin.setRange(1, 365)
        self.duration_spin.setValue(7)
        self.duration_spin.setSuffix(" днів")

        valid_date = QDate.currentDate().addDays(30)
        self.valid_edit = QDateEdit(valid_date)
        self.valid_edit.setCalendarPopup(True)
        self.valid_edit.setDisplayFormat("dd.MM.yyyy")

        self.instructions_edit = QTextEdit()
        self.instructions_edit.setPlaceholderText(
            "Особливі вказівки: «Приймати після їжі», «Уникати сонця», тощо")
        self.instructions_edit.setMaximumHeight(70)

        self.eprescr_check = QCheckBox("Електронний рецепт (eHealth)")
        self.eprescr_check.setChecked(True)

        rf.addRow("Дозування *:", self.dosage_edit)
        rf.addRow("Частота:", self.freq_combo)
        rf.addRow("Тривалість:", self.duration_spin)
        rf.addRow("Дійсний до:", self.valid_edit)
        rf.addRow("Інструкції:", self.instructions_edit)
        rf.addRow("", self.eprescr_check)
        rx_group.setLayout(rf)
        main.addWidget(rx_group)

        # --- Кнопки ---
        btn_row = QHBoxLayout()
        btn_save   = QPushButton("Виписати рецепт")
        btn_cancel = QPushButton("Скасувати")
        btn_cancel.setStyleSheet(
            "background-color:#6c757d;color:white;padding:6px 16px;border-radius:4px;")
        btn_row.addStretch()
        btn_row.addWidget(btn_save)
        btn_row.addWidget(btn_cancel)
        main.addLayout(btn_row)

        btn_save.clicked.connect(self._save)
        btn_cancel.clicked.connect(self.reject)

        self.setLayout(main)

    def _load_all_medications(self):
        self.med_combo.clear()
        for m in self.db.get_all_medications():
            label = f"{m['name']}  {m.get('form','')}  {m.get('dosage','')}"
            self.med_combo.addItem(label.strip(), m['id'])
        self._on_med_selected()

    def _search_medications(self, text):
        text = text.strip()
        if len(text) >= 2:
            meds = self.db.search_medications(text)
        else:
            meds = self.db.get_all_medications()
        self.med_combo.blockSignals(True)
        self.med_combo.clear()
        for m in meds:
            label = f"{m['name']}  {m.get('form','')}  {m.get('dosage','')}"
            self.med_combo.addItem(label.strip(), m['id'])
        self.med_combo.blockSignals(False)
        self._on_med_selected()

    def _on_med_selected(self):
        med_id = self.med_combo.currentData()
        if med_id:
            meds = {m['id']: m for m in self.db.get_all_medications()}
            m = meds.get(med_id)
            if m:
                self.avail_check.setChecked(bool(m.get('is_available_program')))

    def _save(self):
        med_id = self.med_combo.currentData()
        dosage = self.dosage_edit.text().strip()

        if not med_id:
            QMessageBox.warning(self, 'Помилка', 'Оберіть препарат!')
            return
        if not dosage:
            QMessageBox.warning(self, 'Помилка', 'Вкажіть дозування!')
            return

        qd = self.valid_edit.date()
        valid_str = f"{qd.year():04d}-{qd.month():02d}-{qd.day():02d}"

        data = {
            'visit_id':            self.visit_id,
            'patient_id':          self.patient_id,
            'doctor_id':           self.doctor_id,
            'medication_id':       med_id,
            'dosage':              dosage,
            'frequency':           self.freq_combo.currentText(),
            'duration_days':       self.duration_spin.value(),
            'instructions':        self.instructions_edit.toPlainText().strip() or None,
            'is_eprescription':    int(self.eprescr_check.isChecked()),
            'is_available_program':int(self.avail_check.isChecked()),
            'valid_until':         valid_str,
        }

        try:
            from services.prescription_service import PrescriptionService
            service = PrescriptionService(self.db)
            result = service.create_prescription(data, self.user['id'])
            if result['success']:
                self.saved_prescription_id = result['prescription_id']
                if result.get('warning'):
                    QMessageBox.warning(self, 'Склад', result['warning'])
                stock_info = (
                    f"Залишок на складі: {'зменшено' if result['stock_reduced'] else 'без змін'}"
                )
                QMessageBox.information(
                    self, 'Збережено',
                    f"Рецепт {result['prescription_number']} виписано!\n{stock_info}"
                )
                self.accept()
            else:
                QMessageBox.critical(self, 'Помилка', '\n'.join(result['errors']))
        except Exception as e:
            QMessageBox.critical(self, 'Помилка', str(e))
