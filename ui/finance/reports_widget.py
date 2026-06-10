# ui/finance/reports_widget.py
# Модуль «Фінанси та звітність» — звіти для НСЗУ, склад, PDF-експорт

from datetime import datetime, date, timedelta

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTabWidget,
    QGroupBox, QLabel, QDateEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView,
    QFileDialog, QMessageBox, QComboBox, QSpinBox,
    QDialog, QFormLayout,
)
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QFont


def _fmt_date(s):
    if not s:
        return '—'
    try:
        return datetime.strptime(s[:10], '%Y-%m-%d').strftime('%d.%m.%Y')
    except Exception:
        return s


class ReportsWidget(QWidget):
    """Головний віджет «Фінанси та звітність»."""

    def __init__(self, db, user: dict):
        super().__init__()
        self.db = db
        self.user = user
        self._last_report_data = None
        self._setup_ui()

    def _setup_ui(self):
        main = QVBoxLayout()
        main.setContentsMargins(12, 12, 12, 12)
        main.setSpacing(8)

        self.inner_tabs = QTabWidget()
        self.inner_tabs.setFont(QFont("Arial", 10))
        self.inner_tabs.addTab(self._make_nszu_tab(), "Звіт для НСЗУ")
        self.inner_tabs.addTab(self._make_billing_tab(), "Деталізація послуг")
        self.inner_tabs.addTab(self._make_stock_tab(), "Склад медикаментів")
        self.inner_tabs.addTab(self._make_logs_tab(), "Журнал доступу")
        self.inner_tabs.addTab(self._make_avail_meds_tab(), "Програма «Доступні ліки»")
        self.inner_tabs.addTab(self._make_workload_tab(), "Навантаження лікарів")

        main.addWidget(self.inner_tabs)
        self.setLayout(main)

    # ------------------------------------------------------------------
    # ВКЛАДКА: ЗВІТ НСЗУ
    # ------------------------------------------------------------------

    def _make_nszu_tab(self):
        tab = QWidget()
        v = QVBoxLayout()
        v.setContentsMargins(10, 10, 10, 10)
        v.setSpacing(10)

        # Фільтр дат
        filter_box = QGroupBox("Параметри звіту")
        fl = QHBoxLayout()
        fl.setSpacing(12)

        fl.addWidget(QLabel("Дата з:"))
        first_day = QDate(QDate.currentDate().year(), QDate.currentDate().month(), 1)
        self.nszu_from = QDateEdit(first_day)
        self.nszu_from.setCalendarPopup(True)
        self.nszu_from.setDisplayFormat("dd.MM.yyyy")
        fl.addWidget(self.nszu_from)

        fl.addWidget(QLabel("до:"))
        self.nszu_to = QDateEdit(QDate.currentDate())
        self.nszu_to.setCalendarPopup(True)
        self.nszu_to.setDisplayFormat("dd.MM.yyyy")
        fl.addWidget(self.nszu_to)

        gen_btn = QPushButton("Сформувати звіт")
        gen_btn.setMinimumHeight(32)
        gen_btn.clicked.connect(self._generate_nszu)
        fl.addWidget(gen_btn)

        pdf_btn = QPushButton("Експорт у PDF")
        pdf_btn.setMinimumHeight(32)
        pdf_btn.clicked.connect(self._export_nszu_pdf)
        fl.addWidget(pdf_btn)
        fl.addStretch()

        filter_box.setLayout(fl)
        v.addWidget(filter_box)

        # Зведена таблиця
        self.nszu_summary = QTableWidget()
        self.nszu_summary.setColumnCount(2)
        self.nszu_summary.setHorizontalHeaderLabels(['Показник', 'Значення'])
        self.nszu_summary.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.nszu_summary.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.nszu_summary.setEditTriggers(QTableWidget.NoEditTriggers)
        self.nszu_summary.setAlternatingRowColors(True)
        self.nszu_summary.setMaximumHeight(260)
        v.addWidget(self.nszu_summary)

        # Топ діагнозів
        diag_label = QLabel("ТОП-10 ДІАГНОЗІВ (МКХ-10):")
        diag_label.setFont(QFont("Arial", 10, QFont.Bold))
        v.addWidget(diag_label)

        self.nszu_diag_table = QTableWidget()
        self.nszu_diag_table.setColumnCount(3)
        self.nszu_diag_table.setHorizontalHeaderLabels(['Код МКХ-10', 'Назва', 'Кількість'])
        self.nszu_diag_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.nszu_diag_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.nszu_diag_table.setAlternatingRowColors(True)
        v.addWidget(self.nszu_diag_table, 1)

        tab.setLayout(v)
        return tab

    def _generate_nszu(self):
        qd_from = self.nszu_from.date()
        qd_to   = self.nszu_to.date()
        start = f"{qd_from.year():04d}-{qd_from.month():02d}-{qd_from.day():02d}"
        end   = f"{qd_to.year():04d}-{qd_to.month():02d}-{qd_to.day():02d}"

        data = self.db.get_nszu_report_data(start, end)
        self._last_report_data = data

        v  = data.get('visits', {})
        b  = data.get('billing', {})
        rx = data.get('prescriptions', {})

        rows = [
            ('Загалом консультацій',              str(v.get('total_visits', 0) or 0)),
            ('  — первинних',                     str(v.get('primary_visits', 0) or 0)),
            ('  — повторних',                     str(v.get('repeat_visits', 0) or 0)),
            ('  — профілактичних',                str(v.get('prev_visits', 0) or 0)),
            ('',                                  ''),
            ('Загальна сума послуг (грн)',         f"{b.get('total_amount', 0) or 0:.2f}"),
            ('  — фінансування НСЗУ (грн)',        f"{b.get('nszu_amount', 0) or 0:.2f}"),
            ('  — готівкові надходження (грн)',    f"{b.get('cash_amount', 0) or 0:.2f}"),
            ('',                                  ''),
            ('Виписано рецептів',                 str(rx.get('total_rx', 0) or 0)),
            ('  — програма «Доступні ліки»',      str(rx.get('avail_meds', 0) or 0)),
        ]

        self.nszu_summary.setRowCount(len(rows))
        for i, (k, val) in enumerate(rows):
            self.nszu_summary.setItem(i, 0, QTableWidgetItem(k))
            self.nszu_summary.setItem(i, 1, QTableWidgetItem(val))

        diags = data.get('top_diagnoses', [])
        self.nszu_diag_table.setRowCount(len(diags))
        for i, d in enumerate(diags):
            self.nszu_diag_table.setItem(i, 0, QTableWidgetItem(d.get('code', '')))
            self.nszu_diag_table.setItem(i, 1, QTableWidgetItem(d.get('description_ua', '')))
            self.nszu_diag_table.setItem(i, 2, QTableWidgetItem(str(d.get('cnt', 0))))

    def _export_nszu_pdf(self):
        if not self._last_report_data:
            QMessageBox.warning(self, 'Увага', 'Спочатку сформуйте звіт')
            return
        path, _ = QFileDialog.getSaveFileName(
            self, 'Зберегти звіт НСЗУ як PDF',
            f"НСЗУ_звіт_{date.today().strftime('%Y%m%d')}.pdf",
            'PDF Files (*.pdf)'
        )
        if not path:
            return

        from reports.pdf_generator import generate_nszu_report_pdf, REPORTLAB_AVAILABLE
        if not REPORTLAB_AVAILABLE:
            QMessageBox.warning(self, 'Помилка',
                'reportlab не встановлено. Виконайте: pip install reportlab')
            return

        ok = generate_nszu_report_pdf(self._last_report_data, path)
        if ok:
            QMessageBox.information(self, 'Готово', f'PDF збережено:\n{path}')
            self.db.log_action(
                self.user['id'], 'EXPORT', 'reports',
                details=f"Звіт НСЗУ PDF: {path}"
            )
        else:
            QMessageBox.critical(self, 'Помилка', 'Не вдалося сформувати PDF')

    # ------------------------------------------------------------------
    # ВКЛАДКА: ДЕТАЛІЗАЦІЯ ПОСЛУГ
    # ------------------------------------------------------------------

    def _make_billing_tab(self):
        tab = QWidget()
        v = QVBoxLayout()
        v.setContentsMargins(10, 10, 10, 10)
        v.setSpacing(8)

        # Фільтр
        fg = QGroupBox("Фільтр")
        fl = QHBoxLayout()
        fl.setSpacing(10)

        fl.addWidget(QLabel("З:"))
        self.bill_from = QDateEdit(QDate.currentDate().addDays(-30))
        self.bill_from.setCalendarPopup(True)
        self.bill_from.setDisplayFormat("dd.MM.yyyy")
        fl.addWidget(self.bill_from)

        fl.addWidget(QLabel("до:"))
        self.bill_to = QDateEdit(QDate.currentDate())
        self.bill_to.setCalendarPopup(True)
        self.bill_to.setDisplayFormat("dd.MM.yyyy")
        fl.addWidget(self.bill_to)

        load_btn = QPushButton("Завантажити")
        load_btn.clicked.connect(self._load_billing)
        fl.addWidget(load_btn)
        fl.addStretch()

        fg.setLayout(fl)
        v.addWidget(fg)

        COLS = ['Дата', 'Пацієнт', 'ІПН', 'Послуга', 'Код НСЗУ', 'Сума', 'Тип оплати', 'Лікар']
        self.bill_table = QTableWidget()
        self.bill_table.setColumnCount(len(COLS))
        self.bill_table.setHorizontalHeaderLabels(COLS)
        self.bill_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.bill_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.bill_table.setAlternatingRowColors(True)
        self.bill_table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.bill_table.horizontalHeader().setStretchLastSection(True)
        v.addWidget(self.bill_table, 1)

        # Рядок «Додати послугу»
        add_row = QHBoxLayout()
        add_btn = QPushButton("+ Додати послугу до візиту")
        add_btn.clicked.connect(self._add_service_dialog)
        add_row.addWidget(add_btn)
        add_row.addStretch()
        v.addLayout(add_row)

        tab.setLayout(v)
        return tab

    def _load_billing(self):
        qd_from = self.bill_from.date()
        qd_to   = self.bill_to.date()
        start = f"{qd_from.year():04d}-{qd_from.month():02d}-{qd_from.day():02d}"
        end   = f"{qd_to.year():04d}-{qd_to.month():02d}-{qd_to.day():02d}"
        rows  = self.db.get_billing_report(start, end)
        self.bill_table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            vals = [
                _fmt_date(r.get('visit_date', '')),
                r.get('patient_name', ''),
                r.get('patient_ipn', '') or '—',
                r.get('service_name', ''),
                r.get('nszu_code', '') or '—',
                f"{r.get('amount', 0) or 0:.2f}",
                r.get('payment_type', ''),
                r.get('doctor_name', ''),
            ]
            for col, val in enumerate(vals):
                item = QTableWidgetItem(str(val))
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                self.bill_table.setItem(i, col, item)

    def _add_service_dialog(self):
        visits = self.db.get_patient_visits(0) if False else []
        # Спрощений діалог додавання послуги
        dlg = QDialog(self)
        dlg.setWindowTitle("Додати послугу")
        dlg.setMinimumWidth(420)
        dlg.setWindowFlags(dlg.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        form = QFormLayout()
        form.setSpacing(10)

        services = self.db.get_all_services()
        svc_combo = QComboBox()
        for s in services:
            svc_combo.addItem(f"{s['name']}  ({s['price']:.0f} грн)", s['id'])

        pay_combo = QComboBox()
        pay_combo.addItems(['НСЗУ', 'готівка', 'безготівка', 'безкоштовно'])

        amount_spin = QSpinBox()
        amount_spin.setRange(0, 99999)
        amount_spin.setSuffix(" грн")

        def on_svc(idx):
            s_id = svc_combo.currentData()
            for s in services:
                if s['id'] == s_id:
                    amount_spin.setValue(int(s['price']))
                    break
        svc_combo.currentIndexChanged.connect(on_svc)
        on_svc(0)

        form.addRow("Послуга:", svc_combo)
        form.addRow("Сума:", amount_spin)
        form.addRow("Тип оплати:", pay_combo)

        btn_row = QHBoxLayout()
        btn_ok = QPushButton("Зберегти")
        btn_cancel = QPushButton("Скасувати")
        btn_cancel.setStyleSheet(
            "background-color:#6c757d;color:white;padding:6px 16px;border-radius:4px;")
        btn_row.addWidget(btn_ok)
        btn_row.addWidget(btn_cancel)

        outer = QVBoxLayout()
        outer.addLayout(form)
        outer.addLayout(btn_row)
        dlg.setLayout(outer)

        btn_cancel.clicked.connect(dlg.reject)
        btn_ok.clicked.connect(dlg.accept)
        dlg.exec_()

    # ------------------------------------------------------------------
    # ВКЛАДКА: СКЛАД
    # ------------------------------------------------------------------

    def _make_stock_tab(self):
        tab = QWidget()
        v = QVBoxLayout()
        v.setContentsMargins(10, 10, 10, 10)
        v.setSpacing(8)

        refresh_btn = QPushButton("Оновити")
        refresh_btn.setFixedWidth(100)
        refresh_btn.clicked.connect(self._load_stock)
        h = QHBoxLayout()
        h.addWidget(refresh_btn)
        h.addStretch()
        v.addLayout(h)

        COLS = ['Препарат', 'Форма', 'Дозування', 'Кількість',
                'Одиниця', 'Термін придатності', 'Партія']
        self.stock_table = QTableWidget()
        self.stock_table.setColumnCount(len(COLS))
        self.stock_table.setHorizontalHeaderLabels(COLS)
        self.stock_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.stock_table.setAlternatingRowColors(True)
        self.stock_table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.stock_table.horizontalHeader().setStretchLastSection(True)
        v.addWidget(self.stock_table, 1)

        tab.setLayout(v)
        self._load_stock()
        return tab

    def _load_stock(self):
        stock = self.db.get_medication_stock()
        today = date.today()
        self.stock_table.setRowCount(len(stock))
        for i, s in enumerate(stock):
            exp = s.get('expiry_date', '')
            vals = [
                s.get('medication_name', ''),
                s.get('form', '') or '',
                s.get('dosage', '') or '',
                str(s.get('quantity', 0)),
                s.get('unit', ''),
                _fmt_date(exp),
                s.get('batch_number', '') or '',
            ]
            for col, val in enumerate(vals):
                item = QTableWidgetItem(str(val))
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                # Червоний — якщо термін < 30 днів
                if col == 5 and exp:
                    try:
                        d = datetime.strptime(exp[:10], '%Y-%m-%d').date()
                        if (d - today).days < 30:
                            item.setForeground(
                                __import__('PyQt5.QtGui', fromlist=['QColor']).QColor('#c0392b'))
                    except Exception:
                        pass
                self.stock_table.setItem(i, col, item)

    # ------------------------------------------------------------------
    # ВКЛАДКА: ЖУРНАЛ ДОСТУПУ
    # ------------------------------------------------------------------

    def _make_logs_tab(self):
        tab = QWidget()
        v = QVBoxLayout()
        v.setContentsMargins(10, 10, 10, 10)
        v.setSpacing(8)

        refresh_btn = QPushButton("Оновити")
        refresh_btn.setFixedWidth(100)
        refresh_btn.clicked.connect(self._load_logs)
        h = QHBoxLayout()
        h.addWidget(refresh_btn)
        h.addStretch()
        v.addLayout(h)

        COLS = ['Час', 'Користувач', 'Дія', 'Таблиця', 'ID запису', 'Деталі']
        self.logs_table = QTableWidget()
        self.logs_table.setColumnCount(len(COLS))
        self.logs_table.setHorizontalHeaderLabels(COLS)
        self.logs_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.logs_table.setAlternatingRowColors(True)
        self.logs_table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.logs_table.horizontalHeader().setStretchLastSection(True)
        self.logs_table.setColumnWidth(0, 140)
        v.addWidget(self.logs_table, 1)

        tab.setLayout(v)
        self._load_logs()
        return tab

    def _load_logs(self):
        logs = self.db.get_security_logs(200)
        self.logs_table.setRowCount(len(logs))
        for i, lg in enumerate(logs):
            vals = [
                lg.get('timestamp', '')[:16],
                lg.get('full_name', '') or lg.get('login', '') or '—',
                lg.get('action', ''),
                lg.get('table_name', '') or '',
                str(lg.get('record_id', '') or ''),
                lg.get('details', '') or '',
            ]
            for col, val in enumerate(vals):
                item = QTableWidgetItem(str(val))
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                self.logs_table.setItem(i, col, item)

    # ------------------------------------------------------------------
    # ВКЛАДКА: ПРОГРАМА «ДОСТУПНІ ЛІКИ»
    # ------------------------------------------------------------------

    def _make_avail_meds_tab(self):
        tab = QWidget()
        v = QVBoxLayout()
        v.setContentsMargins(10, 10, 10, 10)
        v.setSpacing(8)

        ctrl = QHBoxLayout()
        from PyQt5.QtWidgets import QDateEdit
        from PyQt5.QtCore import QDate
        self.av_from = QDateEdit(QDate.currentDate().addMonths(-1))
        self.av_from.setCalendarPopup(True)
        self.av_to   = QDateEdit(QDate.currentDate())
        self.av_to.setCalendarPopup(True)
        av_btn = QPushButton("Оновити")
        av_btn.clicked.connect(self._load_avail_meds)
        ctrl.addWidget(QLabel("З:")); ctrl.addWidget(self.av_from)
        ctrl.addWidget(QLabel("По:")); ctrl.addWidget(self.av_to)
        ctrl.addWidget(av_btn)
        ctrl.addStretch()
        v.addLayout(ctrl)

        COLS = ['Препарат', 'Форма', 'Рецептів (e-рец.)', 'Рецептів (заг.)', 'Пацієнтів (унік.)', 'Залишок на складі']
        self.av_table = QTableWidget()
        self.av_table.setColumnCount(len(COLS))
        self.av_table.setHorizontalHeaderLabels(COLS)
        self.av_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.av_table.setAlternatingRowColors(True)
        self.av_table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.av_table.horizontalHeader().setStretchLastSection(False)
        self.av_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        v.addWidget(self.av_table, 1)
        tab.setLayout(v)
        self._load_avail_meds()
        return tab

    def _load_avail_meds(self):
        from services.nszu_service import NszuService
        from PyQt5.QtCore import QDate
        start = self.av_from.date().toString('yyyy-MM-dd') if hasattr(self, 'av_from') else None
        end   = self.av_to.date().toString('yyyy-MM-dd')   if hasattr(self, 'av_to')   else None
        rows = NszuService(self.db).get_available_meds_stats(start, end)
        self.av_table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            vals = [
                row.get('medication_name', '—'),
                row.get('form', '') or '—',
                str(row.get('eprescriptions', 0)),
                str(row.get('total_prescriptions', 0)),
                str(row.get('unique_patients', 0)),
                str(row.get('total_stock', 0) or 0),
            ]
            for col, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                self.av_table.setItem(i, col, item)

    # ------------------------------------------------------------------
    # ВКЛАДКА: НАВАНТАЖЕННЯ ЛІКАРІВ
    # ------------------------------------------------------------------

    def _make_workload_tab(self):
        tab = QWidget()
        v = QVBoxLayout()
        v.setContentsMargins(10, 10, 10, 10)
        v.setSpacing(8)

        ctrl = QHBoxLayout()
        from PyQt5.QtWidgets import QDateEdit
        from PyQt5.QtCore import QDate
        self.wl_from = QDateEdit(QDate.currentDate().addMonths(-1))
        self.wl_from.setCalendarPopup(True)
        self.wl_to   = QDateEdit(QDate.currentDate())
        self.wl_to.setCalendarPopup(True)
        wl_btn = QPushButton("Оновити")
        wl_btn.clicked.connect(self._load_workload)
        ctrl.addWidget(QLabel("З:")); ctrl.addWidget(self.wl_from)
        ctrl.addWidget(QLabel("По:")); ctrl.addWidget(self.wl_to)
        ctrl.addWidget(wl_btn)
        ctrl.addStretch()
        v.addLayout(ctrl)

        COLS = ['Лікар', 'Спеціальність', 'Консультацій', 'Унік. пацієнтів', 'Рецептів', 'Сума рахунків, грн']
        self.wl_table = QTableWidget()
        self.wl_table.setColumnCount(len(COLS))
        self.wl_table.setHorizontalHeaderLabels(COLS)
        self.wl_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.wl_table.setAlternatingRowColors(True)
        self.wl_table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.wl_table.horizontalHeader().setStretchLastSection(False)
        self.wl_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        v.addWidget(self.wl_table, 1)
        tab.setLayout(v)
        self._load_workload()
        return tab

    def _load_workload(self):
        from services.nszu_service import NszuService
        start = self.wl_from.date().toString('yyyy-MM-dd') if hasattr(self, 'wl_from') else None
        end   = self.wl_to.date().toString('yyyy-MM-dd')   if hasattr(self, 'wl_to')   else None
        rows = NszuService(self.db).get_doctor_workload(start, end)
        self.wl_table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            vals = [
                row.get('doctor_name', '—'),
                row.get('specialty', '') or '—',
                str(row.get('total_visits', 0)),
                str(row.get('unique_patients', 0)),
                str(row.get('prescriptions_issued', 0)),
                f"{row.get('billing_total', 0) or 0:.2f}",
            ]
            for col, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                self.wl_table.setItem(i, col, item)
