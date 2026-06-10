# ui/doctor/emr_widget.py
# Електронна медична картка пацієнта (ЄМК) — повний перегляд та редагування

import os
from datetime import datetime, date

from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QLineEdit, QPushButton, QComboBox,
    QTableWidget, QTableWidgetItem, QHeaderView,
    QTabWidget, QWidget, QTextEdit, QGroupBox,
    QMessageBox, QFileDialog, QSplitter, QListWidget,
    QListWidgetItem,
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QColor


def _fmt_date(s):
    if not s:
        return '—'
    try:
        return datetime.strptime(s[:10], '%Y-%m-%d').strftime('%d.%m.%Y')
    except Exception:
        return s


def _age(dob_str):
    if not dob_str:
        return ''
    try:
        d = datetime.strptime(dob_str[:10], '%Y-%m-%d').date()
        return str((date.today() - d).days // 365)
    except Exception:
        return ''


class EMRWidget(QDialog):
    """Діалог Електронної медичної картки пацієнта."""

    VISIT_COLS = ['Дата',  'Лікар / Спеціальність', 'Тип', 'Причина (ICPC-2)', 'Скарги (коротко)']
    DIAG_COLS  = ['Код МКХ-10', 'Назва діагнозу', 'Тип']
    RX_COLS    = ['Рецепт №', 'Препарат', 'Дозування', 'Частота', 'Статус', 'Дата']

    def __init__(self, db, user: dict, patient_id: int, parent=None):
        super().__init__(parent)
        self.db = db
        self.user = user
        self.patient_id  = patient_id
        self.patient     = db.get_patient(patient_id)
        self.current_visit_diagnoses = []  # тимчасовий список для нової консультації
        self._setup_ui()
        self._load_data()

    # ------------------------------------------------------------------
    # ПОБУДОВА ІНТЕРФЕЙСУ
    # ------------------------------------------------------------------

    def _setup_ui(self):
        p = self.patient
        name = (f"{p.get('last_name','')} {p.get('first_name','')} "
                f"{p.get('middle_name','') or ''}").strip()
        self.setWindowTitle(f"ЄМК — {name}")
        self.setMinimumSize(960, 680)
        self.resize(1050, 720)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        outer = QVBoxLayout()
        outer.setContentsMargins(10, 10, 10, 10)
        outer.setSpacing(8)

        # Шапка пацієнта
        outer.addWidget(self._make_header())

        # Вкладки
        self.tabs = QTabWidget()
        self.tabs.setFont(QFont("Arial", 10))

        self.tabs.addTab(self._make_info_tab(),         "Картка пацієнта")
        self.tabs.addTab(self._make_visits_tab(),       "Консультації")
        self.tabs.addTab(self._make_new_visit_tab(),    "Нова консультація")
        self.tabs.addTab(self._make_prescriptions_tab(),"Рецепти")

        # Обмеження: не-лікарі не можуть додавати консультації
        if self.user.get('role_name') not in ('doctor', 'admin'):
            self.tabs.setTabEnabled(2, False)

        outer.addWidget(self.tabs)

        # Кнопка закрити
        close_btn = QPushButton("Закрити")
        close_btn.setFixedWidth(100)
        close_btn.setStyleSheet(
            "background-color:#6c757d;color:white;padding:6px 16px;border-radius:4px;")
        close_btn.clicked.connect(self.accept)
        h = QHBoxLayout()
        h.addStretch()
        h.addWidget(close_btn)
        outer.addLayout(h)

        self.setLayout(outer)

    # --- Шапка ---

    def _make_header(self):
        p = self.patient
        name = (f"{p.get('last_name','')} {p.get('first_name','')} "
                f"{p.get('middle_name','') or ''}").strip()
        age  = _age(p.get('date_of_birth',''))
        age_str = f" ({age} р.)" if age else ""

        lbl = QLabel(
            f"<b style='font-size:13pt;color:#1a5276'>{name}</b>"
            f"  {_fmt_date(p.get('date_of_birth',''))}{age_str}"
            f" &nbsp;|&nbsp; ЄМК: <b>{p.get('emk_number','—')}</b>"
            f" &nbsp;|&nbsp; ІПН: {p.get('ipn','—')}"
            f" &nbsp;|&nbsp; Стать: {p.get('gender','—')}"
            f" &nbsp;|&nbsp; Кров: {p.get('blood_type','—')}"
        )
        lbl.setStyleSheet(
            "background:#eaf2fb; padding:8px 12px; border-radius:4px;")
        lbl.setWordWrap(True)
        return lbl

    # --- Вкладка Картка ---

    def _make_info_tab(self):
        p = self.patient
        tab = QWidget()
        fl = QFormLayout()
        fl.setSpacing(8)
        fl.setContentsMargins(16, 16, 16, 16)

        def ro(val):
            w = QLineEdit(str(val) if val else '—')
            w.setReadOnly(True)
            w.setStyleSheet("background:#f8f9fa;")
            return w

        fl.addRow("Прізвище:",      ro(p.get('last_name')))
        fl.addRow("Ім'я:",          ro(p.get('first_name')))
        fl.addRow("По батькові:",   ro(p.get('middle_name')))
        fl.addRow("Дата народження:", ro(_fmt_date(p.get('date_of_birth',''))))
        fl.addRow("Стать:",         ro(p.get('gender')))
        fl.addRow("Група крові:",   ro(p.get('blood_type')))
        fl.addRow("",               QLabel(""))
        fl.addRow("ІПН/РНОКПП:",   ro(p.get('ipn')))
        fl.addRow("Номер ЄМК:",     ro(p.get('emk_number')))
        fl.addRow("",               QLabel(""))
        fl.addRow("Телефон:",       ro(p.get('phone')))
        fl.addRow("Email:",         ro(p.get('email')))
        fl.addRow("Адреса:",        ro(p.get('address')))
        fl.addRow("",               QLabel(""))
        fl.addRow("Алергії:",       ro(p.get('allergies')))
        fl.addRow("Хронічні хвороби:", ro(p.get('chronic_diseases')))
        fl.addRow("Сімейний лікар:", ro(p.get('family_doctor_name')))

        tab.setLayout(fl)
        return tab

    # --- Вкладка Консультації ---

    def _make_visits_tab(self):
        tab = QWidget()
        v = QVBoxLayout()
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(6)

        self.visits_table = QTableWidget()
        self.visits_table.setColumnCount(len(self.VISIT_COLS))
        self.visits_table.setHorizontalHeaderLabels(self.VISIT_COLS)
        self.visits_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.visits_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.visits_table.setAlternatingRowColors(True)
        self.visits_table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.visits_table.horizontalHeader().setStretchLastSection(True)
        self.visits_table.setColumnWidth(0, 140)
        self.visits_table.setColumnWidth(2, 110)
        self.visits_table.itemSelectionChanged.connect(self._on_visit_select)
        v.addWidget(self.visits_table, 1)

        # Панель деталей вибраного візиту
        self.visit_detail = QTextEdit()
        self.visit_detail.setReadOnly(True)
        self.visit_detail.setMaximumHeight(160)
        self.visit_detail.setStyleSheet("background:#f8f9fa; font-size:10pt;")
        v.addWidget(self.visit_detail)

        tab.setLayout(v)
        return tab

    # --- Вкладка Нова консультація ---

    def _make_new_visit_tab(self):
        tab = QWidget()
        main = QHBoxLayout()
        main.setContentsMargins(8, 8, 8, 8)
        main.setSpacing(10)

        # Ліва колонка — форма
        left = QVBoxLayout()
        left.setSpacing(8)

        form = QFormLayout()
        form.setSpacing(8)

        self.vtype_combo = QComboBox()
        self.vtype_combo.addItems(
            ['первинний', 'повторний', 'профілактичний', 'невідкладний'])

        self.icpc2_combo = QComboBox()
        self.icpc2_combo.addItem("— оберіть причину ICPC-2 —", None)
        for c in self.db.get_all_icpc2():
            self.icpc2_combo.addItem(f"{c['code']}  {c['description_ua']}", c['id'])

        self.complaints_edit  = QTextEdit(); self.complaints_edit.setMaximumHeight(70)
        self.complaints_edit.setPlaceholderText("Скарги пацієнта")
        self.anamnesis_edit   = QTextEdit(); self.anamnesis_edit.setMaximumHeight(70)
        self.anamnesis_edit.setPlaceholderText("Анамнез захворювання та життя")
        self.objective_edit   = QTextEdit(); self.objective_edit.setMaximumHeight(70)
        self.objective_edit.setPlaceholderText("Об'єктивні дані огляду (АТ, ЧСС, температура...)")
        self.plan_edit        = QTextEdit(); self.plan_edit.setMaximumHeight(70)
        self.plan_edit.setPlaceholderText("План лікування та рекомендації")

        form.addRow("Тип прийому:", self.vtype_combo)
        form.addRow("Причина (ICPC-2):", self.icpc2_combo)
        form.addRow("Скарги:", self.complaints_edit)
        form.addRow("Анамнез:", self.anamnesis_edit)
        form.addRow("Об'єктивно:", self.objective_edit)
        form.addRow("План лікування:", self.plan_edit)
        left.addLayout(form)

        save_btn = QPushButton("Зберегти консультацію")
        save_btn.setMinimumHeight(36)
        save_btn.clicked.connect(self._save_visit)
        left.addWidget(save_btn)
        left.addStretch()

        # Права колонка — діагнози
        right = QVBoxLayout()
        right.setSpacing(6)

        diag_label = QLabel("Діагнози (МКХ-10)")
        diag_label.setFont(QFont("Arial", 10, QFont.Bold))
        right.addWidget(diag_label)

        self.diag_list = QListWidget()
        self.diag_list.setMaximumWidth(340)
        right.addWidget(self.diag_list, 1)

        add_diag_btn = QPushButton("+ Додати діагноз")
        add_diag_btn.clicked.connect(self._add_diagnosis_dialog)
        del_diag_btn = QPushButton("Видалити")
        del_diag_btn.setStyleSheet(
            "background-color:#c0392b;color:white;padding:6px;border-radius:4px;")
        del_diag_btn.clicked.connect(self._remove_diagnosis)
        right.addWidget(add_diag_btn)
        right.addWidget(del_diag_btn)

        main.addLayout(left, 2)
        main.addLayout(right, 1)
        tab.setLayout(main)
        return tab

    # --- Вкладка Рецепти ---

    def _make_prescriptions_tab(self):
        tab = QWidget()
        v = QVBoxLayout()
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(6)

        self.rx_table = QTableWidget()
        self.rx_table.setColumnCount(len(self.RX_COLS))
        self.rx_table.setHorizontalHeaderLabels(self.RX_COLS)
        self.rx_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.rx_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.rx_table.setAlternatingRowColors(True)
        self.rx_table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.rx_table.horizontalHeader().setStretchLastSection(True)
        v.addWidget(self.rx_table, 1)

        btn_row = QHBoxLayout()
        btn_rx_pdf = QPushButton("Друкувати рецепт (PDF)")
        btn_rx_pdf.clicked.connect(self._print_prescription)
        btn_row.addWidget(btn_rx_pdf)
        btn_row.addStretch()
        v.addLayout(btn_row)

        tab.setLayout(v)
        return tab

    # ------------------------------------------------------------------
    # ЗАВАНТАЖЕННЯ ДАНИХ
    # ------------------------------------------------------------------

    def _load_data(self):
        self._load_visits()
        self._load_prescriptions()

    def _load_visits(self):
        visits = self.db.get_patient_visits(self.patient_id)
        self.visits_table.setRowCount(len(visits))
        for row, v in enumerate(visits):
            dt_str = v.get('visit_date', '')
            try:
                dt = datetime.strptime(dt_str[:16], '%Y-%m-%d %H:%M')
                dt_fmt = dt.strftime('%d.%m.%Y  %H:%M')
            except Exception:
                dt_fmt = dt_str[:16]

            icpc = ''
            if v.get('icpc2_code'):
                icpc = f"{v['icpc2_code']}  {v.get('icpc2_desc','')}"

            vals = [
                dt_fmt,
                f"{v.get('doctor_name','')}  |  {v.get('specialty','')}",
                v.get('visit_type', ''),
                icpc,
                (v.get('complaints', '') or '')[:60],
            ]
            for col, val in enumerate(vals):
                item = QTableWidgetItem(str(val))
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                if col == 0:
                    item.setData(Qt.UserRole, v['id'])
                self.visits_table.setItem(row, col, item)

    def _load_prescriptions(self):
        rxs = self.db.get_patient_prescriptions(self.patient_id)
        self.rx_table.setRowCount(len(rxs))
        for row, rx in enumerate(rxs):
            vals = [
                rx.get('prescription_number', ''),
                f"{rx.get('medication_name','')}  {rx.get('form','')}",
                rx.get('dosage', ''),
                rx.get('frequency', ''),
                rx.get('status', ''),
                _fmt_date(rx.get('created_at', '')),
            ]
            for col, val in enumerate(vals):
                item = QTableWidgetItem(str(val))
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                if col == 0:
                    item.setData(Qt.UserRole, rx['id'])
                self.rx_table.setItem(row, col, item)

    # ------------------------------------------------------------------
    # СЛОТИ — Консультації
    # ------------------------------------------------------------------

    def _on_visit_select(self):
        row = self.visits_table.currentRow()
        if row < 0:
            self.visit_detail.clear()
            return
        item = self.visits_table.item(row, 0)
        if not item:
            return
        visit_id = item.data(Qt.UserRole)
        v = self.db.get_visit(visit_id)
        if not v:
            return

        diags = self.db.get_visit_diagnoses(visit_id)
        diag_str = '; '.join(
            f"{d['code']} {d['description_ua']}" for d in diags
        ) or '—'

        self.visit_detail.setHtml(
            f"<b>Скарги:</b> {v.get('complaints','') or '—'}<br>"
            f"<b>Анамнез:</b> {v.get('anamnesis','') or '—'}<br>"
            f"<b>Об'єктивно:</b> {v.get('objective_data','') or '—'}<br>"
            f"<b>Діагнози:</b> {diag_str}<br>"
            f"<b>План лікування:</b> {v.get('treatment_plan','') or '—'}"
        )

    # ------------------------------------------------------------------
    # СЛОТИ — Нова консультація
    # ------------------------------------------------------------------

    def _add_diagnosis_dialog(self):
        from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout,
                                     QLineEdit, QListWidget, QListWidgetItem,
                                     QPushButton, QLabel)

        dlg = QDialog(self)
        dlg.setWindowTitle("Пошук та вибір діагнозу МКХ-10")
        dlg.setMinimumSize(560, 420)
        dlg.setWindowFlags(dlg.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        v = QVBoxLayout()
        v.setSpacing(8)

        search = QLineEdit()
        search.setPlaceholderText("Код або назва діагнозу...")
        v.addWidget(search)

        lst = QListWidget()
        v.addWidget(lst, 1)

        type_combo = QComboBox()
        type_combo.addItems(['основний', 'супутній', 'ускладнення'])
        v.addWidget(QLabel("Тип діагнозу:"))
        v.addWidget(type_combo)

        btn_row = QHBoxLayout()
        btn_ok = QPushButton("Додати")
        btn_cancel = QPushButton("Скасувати")
        btn_cancel.setStyleSheet(
            "background-color:#6c757d;color:white;padding:6px 16px;border-radius:4px;")
        btn_row.addWidget(btn_ok)
        btn_row.addWidget(btn_cancel)
        v.addLayout(btn_row)
        dlg.setLayout(v)

        def populate(q=''):
            lst.clear()
            codes = self.db.search_icd10(q) if q else self.db.get_all_icd10()
            for c in codes[:80]:
                item = QListWidgetItem(f"{c['code']}  —  {c['description_ua']}")
                item.setData(Qt.UserRole, c['id'])
                item.setData(Qt.UserRole + 1, c['code'])
                item.setData(Qt.UserRole + 2, c['description_ua'])
                lst.addItem(item)

        populate()
        search.textChanged.connect(populate)

        def add():
            sel = lst.currentItem()
            if not sel:
                QMessageBox.warning(dlg, 'Увага', 'Оберіть діагноз!')
                return
            icd_id   = sel.data(Qt.UserRole)
            icd_code = sel.data(Qt.UserRole + 1)
            icd_desc = sel.data(Qt.UserRole + 2)
            dtype    = type_combo.currentText()
            self.current_visit_diagnoses.append({
                'icd10_id':      icd_id,
                'code':          icd_code,
                'description_ua':icd_desc,
                'diagnosis_type':dtype,
                'description':   '',
            })
            self.diag_list.addItem(f"[{dtype}]  {icd_code}  {icd_desc}")
            dlg.accept()

        btn_ok.clicked.connect(add)
        btn_cancel.clicked.connect(dlg.reject)
        lst.doubleClicked.connect(add)
        dlg.exec_()

    def _remove_diagnosis(self):
        row = self.diag_list.currentRow()
        if row >= 0:
            self.diag_list.takeItem(row)
            if row < len(self.current_visit_diagnoses):
                self.current_visit_diagnoses.pop(row)

    def _save_visit(self):
        doctor_id = self.user.get('doctor_id')
        if not doctor_id:
            # Для адміна — беремо першого лікаря
            doctors = self.db.get_all_doctors()
            if not doctors:
                QMessageBox.warning(self, 'Помилка', 'У базі немає лікарів!')
                return
            doctor_id = doctors[0]['id']

        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        data = {
            'appointment_id': None,
            'patient_id':     self.patient_id,
            'doctor_id':      doctor_id,
            'visit_date':     now_str,
            'complaints':     self.complaints_edit.toPlainText().strip() or None,
            'anamnesis':      self.anamnesis_edit.toPlainText().strip() or None,
            'objective_data': self.objective_edit.toPlainText().strip() or None,
            'treatment_plan': self.plan_edit.toPlainText().strip() or None,
            'visit_type':     self.vtype_combo.currentText(),
            'notes':          None,
            'icpc2_id':       self.icpc2_combo.currentData(),
        }

        try:
            visit_id = self.db.add_visit(data)

            for d in self.current_visit_diagnoses:
                self.db.add_diagnosis({
                    'visit_id':      visit_id,
                    'icd10_id':      d['icd10_id'],
                    'diagnosis_type':d['diagnosis_type'],
                    'description':   d.get('description', ''),
                })

            self.db.log_action(
                self.user['id'], 'CREATE', 'visits',
                visit_id, f"Консультація пацієнта {self.patient_id}"
            )

            QMessageBox.information(self, 'Збережено', 'Консультацію збережено!')

            # Очищуємо форму
            self.complaints_edit.clear()
            self.anamnesis_edit.clear()
            self.objective_edit.clear()
            self.plan_edit.clear()
            self.diag_list.clear()
            self.current_visit_diagnoses.clear()

            # Оновлюємо вкладки
            self._load_visits()
            self.tabs.setCurrentIndex(1)

            # Пропонуємо додати рецепт
            if QMessageBox.question(
                    self, 'Рецепт',
                    'Бажаєте виписати електронний рецепт для цієї консультації?',
                    QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
                self._open_prescription_form(visit_id, doctor_id)

        except Exception as e:
            QMessageBox.critical(self, 'Помилка', str(e))

    def _open_prescription_form(self, visit_id: int, doctor_id: int):
        from ui.doctor.prescription_form import PrescriptionForm
        dlg = PrescriptionForm(
            self.db, self.user, visit_id, self.patient_id, doctor_id, parent=self)
        dlg.exec_()
        self._load_prescriptions()

    # ------------------------------------------------------------------
    # СЛОТИ — Рецепти
    # ------------------------------------------------------------------

    def _print_prescription(self):
        row = self.rx_table.currentRow()
        if row < 0:
            QMessageBox.warning(self, 'Увага', 'Оберіть рецепт зі списку')
            return
        item = self.rx_table.item(row, 0)
        rx_id = item.data(Qt.UserRole)
        rx_data = self.db.get_prescription(rx_id)
        if not rx_data:
            return

        path, _ = QFileDialog.getSaveFileName(
            self, 'Зберегти рецепт як PDF',
            f"Рецепт_{rx_data.get('prescription_number','')}.pdf",
            'PDF Files (*.pdf)'
        )
        if not path:
            return

        from reports.pdf_generator import generate_prescription_pdf, REPORTLAB_AVAILABLE
        if not REPORTLAB_AVAILABLE:
            QMessageBox.warning(self, 'Помилка',
                'reportlab не встановлено. Виконайте: pip install reportlab')
            return

        ok = generate_prescription_pdf(rx_data, path)
        if ok:
            QMessageBox.information(self, 'Готово', f'PDF збережено:\n{path}')
        else:
            QMessageBox.critical(self, 'Помилка', 'Не вдалося сформувати PDF')
