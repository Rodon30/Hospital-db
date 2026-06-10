# ui/registry/patient_form.py
# Діалог додавання / редагування картки пацієнта

from datetime import datetime, date

from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QLineEdit, QPushButton, QComboBox,
    QDateEdit, QCheckBox, QTextEdit, QMessageBox, QGroupBox,
)
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QFont


class PatientForm(QDialog):
    """Форма для введення/редагування даних пацієнта (ЄМК)."""

    def __init__(self, db, user: dict, patient_id: int = None, parent=None):
        super().__init__(parent)
        self.db = db
        self.user = user
        self.patient_id = patient_id
        self.is_edit = patient_id is not None
        self._setup_ui()
        if self.is_edit:
            self._load_patient()

    def _setup_ui(self):
        title = "Редагувати картку пацієнта" if self.is_edit else "Новий пацієнт"
        self.setWindowTitle(title)
        self.setMinimumWidth(560)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        main = QVBoxLayout()
        main.setSpacing(10)

        # --- Особисті дані ---
        personal = QGroupBox("Особисті дані")
        pf = QFormLayout()
        pf.setSpacing(8)

        self.last_name  = QLineEdit(); self.last_name.setPlaceholderText("Прізвище")
        self.first_name = QLineEdit(); self.first_name.setPlaceholderText("Ім'я")
        self.mid_name   = QLineEdit(); self.mid_name.setPlaceholderText("По батькові")
        self.dob        = QDateEdit(QDate(1990, 1, 1))
        self.dob.setCalendarPopup(True)
        self.dob.setDisplayFormat("dd.MM.yyyy")
        self.gender_combo = QComboBox()
        self.gender_combo.addItems(['М', 'Ж'])
        self.blood_combo  = QComboBox()
        self.blood_combo.addItems(['','A(II)+','A(II)-','B(III)+','B(III)-',
                                   'AB(IV)+','AB(IV)-','O(I)+','O(I)-'])

        pf.addRow("Прізвище *:",     self.last_name)
        pf.addRow("Ім'я *:",         self.first_name)
        pf.addRow("По батькові:",    self.mid_name)
        pf.addRow("Дата народження:",self.dob)
        pf.addRow("Стать:",          self.gender_combo)
        pf.addRow("Група крові:",    self.blood_combo)
        personal.setLayout(pf)
        main.addWidget(personal)

        # --- Ідентифікатори ---
        id_group = QGroupBox("Ідентифікатори eHealth")
        ig = QFormLayout()
        ig.setSpacing(8)

        self.ipn_edit = QLineEdit()
        self.ipn_edit.setPlaceholderText("10 цифр (РНОКПП / ІПН)")
        self.ipn_edit.setMaxLength(10)

        self.emk_edit = QLineEdit()
        self.emk_edit.setPlaceholderText("Автоматично, якщо порожньо")

        self.anon_check = QCheckBox("Анонімний пацієнт")

        ig.addRow("ІПН/РНОКПП:", self.ipn_edit)
        ig.addRow("Номер ЄМК:",  self.emk_edit)
        ig.addRow("",            self.anon_check)
        id_group.setLayout(ig)
        main.addWidget(id_group)

        # --- Контакти ---
        contacts = QGroupBox("Контактна інформація")
        cf = QFormLayout()
        cf.setSpacing(8)

        self.phone_edit   = QLineEdit(); self.phone_edit.setPlaceholderText("+380XXXXXXXXX")
        self.email_edit   = QLineEdit(); self.email_edit.setPlaceholderText("email@example.com")
        self.address_edit = QLineEdit(); self.address_edit.setPlaceholderText("Місто, вулиця, будинок")

        cf.addRow("Телефон:", self.phone_edit)
        cf.addRow("Email:",   self.email_edit)
        cf.addRow("Адреса:",  self.address_edit)
        contacts.setLayout(cf)
        main.addWidget(contacts)

        # --- Медичні відомості ---
        med = QGroupBox("Медичні відомості")
        mf = QFormLayout()
        mf.setSpacing(8)

        self.allergies_edit  = QLineEdit()
        self.allergies_edit.setPlaceholderText("Алергічні реакції або «Немає»")
        self.chronic_edit    = QLineEdit()
        self.chronic_edit.setPlaceholderText("Хронічні захворювання або «Немає»")

        # Сімейний лікар
        self.doc_combo = QComboBox()
        self.doc_combo.addItem("— не призначено —", None)
        for d in self.db.get_all_doctors():
            self.doc_combo.addItem(
                f"{d['last_name']} {d['first_name']} — {d['specialty']}", d['id'])

        mf.addRow("Алергії:",        self.allergies_edit)
        mf.addRow("Хронічні хвороби:", self.chronic_edit)
        mf.addRow("Сімейний лікар:", self.doc_combo)
        med.setLayout(mf)
        main.addWidget(med)

        # --- Кнопки ---
        btn_row = QHBoxLayout()
        btn_save   = QPushButton("Зберегти")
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

    def _load_patient(self):
        p = self.db.get_patient(self.patient_id)
        if not p:
            return
        self.last_name.setText(p.get('last_name', '') or '')
        self.first_name.setText(p.get('first_name', '') or '')
        self.mid_name.setText(p.get('middle_name', '') or '')

        dob_str = p.get('date_of_birth', '')
        if dob_str:
            try:
                d = datetime.strptime(dob_str[:10], '%Y-%m-%d').date()
                self.dob.setDate(QDate(d.year, d.month, d.day))
            except Exception:
                pass

        idx = self.gender_combo.findText(p.get('gender', 'М') or 'М')
        self.gender_combo.setCurrentIndex(max(idx, 0))

        idx_b = self.blood_combo.findText(p.get('blood_type', '') or '')
        self.blood_combo.setCurrentIndex(max(idx_b, 0))

        self.ipn_edit.setText(p.get('ipn', '') or '')
        self.emk_edit.setText(p.get('emk_number', '') or '')
        self.anon_check.setChecked(bool(p.get('is_anonymous', 0)))
        self.phone_edit.setText(p.get('phone', '') or '')
        self.email_edit.setText(p.get('email', '') or '')
        self.address_edit.setText(p.get('address', '') or '')
        self.allergies_edit.setText(p.get('allergies', '') or '')
        self.chronic_edit.setText(p.get('chronic_diseases', '') or '')

        fam_doc_id = p.get('family_doctor_id')
        if fam_doc_id:
            for i in range(self.doc_combo.count()):
                if self.doc_combo.itemData(i) == fam_doc_id:
                    self.doc_combo.setCurrentIndex(i)
                    break

    def _save(self):
        # Валідація
        last  = self.last_name.text().strip()
        first = self.first_name.text().strip()
        if not last or not first:
            QMessageBox.warning(self, 'Помилка', "Прізвище та ім'я обов'язкові!")
            return

        ipn = self.ipn_edit.text().strip()
        if ipn and (not ipn.isdigit() or len(ipn) != 10):
            QMessageBox.warning(self, 'Помилка',
                                'ІПН/РНОКПП має містити рівно 10 цифр!')
            return

        emk = self.emk_edit.text().strip()
        if not emk:
            emk = self.db.generate_emk_number()

        qd = self.dob.date()
        dob_str = f"{qd.year():04d}-{qd.month():02d}-{qd.day():02d}"

        data = {
            'ipn':              ipn or None,
            'emk_number':       emk,
            'last_name':        last,
            'first_name':       first,
            'middle_name':      self.mid_name.text().strip() or None,
            'date_of_birth':    dob_str,
            'gender':           self.gender_combo.currentText(),
            'address':          self.address_edit.text().strip() or None,
            'phone':            self.phone_edit.text().strip() or None,
            'email':            self.email_edit.text().strip() or None,
            'blood_type':       self.blood_combo.currentText() or None,
            'allergies':        self.allergies_edit.text().strip() or None,
            'chronic_diseases': self.chronic_edit.text().strip() or None,
            'is_anonymous':     int(self.anon_check.isChecked()),
            'family_doctor_id': self.doc_combo.currentData(),
        }

        try:
            if self.is_edit:
                self.db.update_patient(self.patient_id, data)
                self.db.log_action(self.user['id'], 'UPDATE', 'patients',
                                   self.patient_id, f"Оновлено: {last} {first}")
                QMessageBox.information(self, 'Збережено', 'Дані пацієнта оновлено.')
            else:
                new_id = self.db.add_patient(data)
                self.db.add_consent(new_id, 'персональні дані', self.user['id'])
                self.db.log_action(self.user['id'], 'CREATE', 'patients',
                                   new_id, f"Новий пацієнт: {last} {first}")
                QMessageBox.information(self, 'Збережено',
                                        f'Пацієнта зареєстровано. ЄМК: {emk}')
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, 'Помилка БД', str(e))
