# services/prescription_service.py
# ============================================================
# РІВЕНЬ БІЗНЕС-ЛОГІКИ (Business Logic Tier) — 3-tier architecture
# Відповідає за: валідацію, складський облік FIFO, аудит
# ============================================================

from typing import Dict, List, Optional
from database.connection import DatabaseManager, _generate_prescription_number


class PrescriptionService:
    """
    Бізнес-логіка для виписки електронних рецептів (ePrescription).

    Місце в 3-рівневій архітектурі:
    ┌──────────────────────────────────────────┐
    │  Рівень UI (PyQt5)  →  викликає сервіс  │  ← ui/doctor/prescription_form.py
    ├──────────────────────────────────────────┤
    │  Рівень бізнес-логіки  ←  ЦЕЙ КЛАС      │  ← services/prescription_service.py
    ├──────────────────────────────────────────┤
    │  Рівень даних (DatabaseManager / SQLite) │  ← database/connection.py
    └──────────────────────────────────────────┘

    Реалізує:
    1. Валідацію обов'язкових полів та меж значень
    2. Перевірку наявності препарату на складі
    3. Атомарне створення рецепта + списання зі складу (FIFO)
    4. Автоматичний аудит кожної операції в security_logs
    """

    REQUIRED_FIELDS = [
        'visit_id', 'patient_id', 'doctor_id',
        'medication_id', 'dosage', 'frequency',
    ]

    def __init__(self, db: DatabaseManager):
        self.db = db

    # ------------------------------------------------------------------
    # 1. ВАЛІДАЦІЯ
    # ------------------------------------------------------------------

    def validate(self, data: Dict) -> List[str]:
        """
        Технічна перевірка даних рецепта.
        Повертає список рядків з помилками (порожній = все ОК).
        """
        errors: List[str] = []

        for field in self.REQUIRED_FIELDS:
            if not data.get(field):
                errors.append(f"Поле '{field}' є обов'язковим")

        duration = data.get('duration_days')
        if duration is not None:
            try:
                d = int(duration)
                if not (1 <= d <= 365):
                    errors.append("Тривалість лікування: від 1 до 365 днів")
            except (ValueError, TypeError):
                errors.append("Тривалість лікування має бути цілим числом")

        return errors

    # ------------------------------------------------------------------
    # 2. СКЛАДСЬКИЙ ОБЛІК
    # ------------------------------------------------------------------

    def get_stock(self, medication_id: int) -> int:
        """Загальна кількість препарату на складі (всі партії)."""
        row = self.db.get_connection().execute(
            "SELECT COALESCE(SUM(quantity), 0) AS total "
            "FROM medication_stock WHERE medication_id = ?",
            (medication_id,)
        ).fetchone()
        return int(row['total']) if row else 0

    def _reduce_stock_fifo(self, conn, medication_id: int) -> bool:
        """
        Списання 1 одиниці за принципом FIFO
        (партія з найближчим терміном придатності списується першою).
        Захист від від'ємного залишку через MAX(0, quantity - 1).
        Повертає True якщо запис складу змінено.
        """
        conn.execute("""
            UPDATE medication_stock
            SET quantity = MAX(0, quantity - 1)
            WHERE id = (
                SELECT id FROM medication_stock
                WHERE medication_id = ?
                  AND quantity > 0
                ORDER BY COALESCE(expiry_date, '9999-12-31') ASC
                LIMIT 1
            )
        """, (medication_id,))
        changed = conn.execute("SELECT changes()").fetchone()[0]
        return changed > 0

    # ------------------------------------------------------------------
    # 3. ОСНОВНИЙ МЕТОД — АТОМАРНА ВИПИСКА РЕЦЕПТА
    # ------------------------------------------------------------------

    def create_prescription(self, data: Dict, user_id: int) -> Dict:
        """
        Атомарна транзакція: валідація → INSERT prescription → FIFO-списання складу → аудит.

        Повертає dict:
          success=True  → {prescription_id, prescription_number, stock_before,
                           stock_reduced, warning?}
          success=False → {errors: [...]}
        """
        # КРОК 1: Валідація
        errors = self.validate(data)
        if errors:
            return {'success': False, 'errors': errors}

        # КРОК 2: Перевірка наявності на складі
        stock = self.get_stock(data['medication_id'])
        stock_warning: Optional[str] = None
        if stock == 0:
            stock_warning = (
                "Препарат відсутній на складі. "
                "Рецепт виписано, але списання не відбулось."
            )

        conn = self.db.get_connection()
        try:
            data.setdefault('prescription_number', _generate_prescription_number())

            # КРОК 3: INSERT рецепта
            cur = conn.execute("""
                INSERT INTO prescriptions
                    (visit_id, patient_id, doctor_id, medication_id,
                     dosage, frequency, duration_days, instructions,
                     is_eprescription, is_available_program,
                     prescription_number, valid_until)
                VALUES
                    (:visit_id, :patient_id, :doctor_id, :medication_id,
                     :dosage, :frequency, :duration_days, :instructions,
                     :is_eprescription, :is_available_program,
                     :prescription_number, :valid_until)
            """, data)
            rx_id = cur.lastrowid

            # КРОК 4: Списання зі складу FIFO (якщо є залишок)
            stock_reduced = False
            if stock > 0:
                stock_reduced = self._reduce_stock_fifo(conn, data['medication_id'])

            conn.commit()

            # КРОК 5: Аудит (security_logs)
            self.db.log_action(
                user_id, 'CREATE_PRESCRIPTION', 'prescriptions', rx_id,
                f"Рецепт {data['prescription_number']} | "
                f"пацієнт={data['patient_id']} | "
                f"препарат={data['medication_id']} | "
                f"склад до={stock} | списано={'так' if stock_reduced else 'ні'}"
            )

            result: Dict = {
                'success': True,
                'prescription_id': rx_id,
                'prescription_number': data['prescription_number'],
                'stock_before': stock,
                'stock_reduced': stock_reduced,
            }
            if stock_warning:
                result['warning'] = stock_warning
            return result

        except Exception as e:
            try:
                conn.rollback()
            except Exception:
                pass
            return {'success': False, 'errors': [str(e)]}

    # ------------------------------------------------------------------
    # ДОПОМІЖНИЙ МЕТОД — СКАСУВАННЯ РЕЦЕПТА
    # ------------------------------------------------------------------

    def cancel_prescription(self, prescription_id: int, user_id: int) -> bool:
        """Скасування рецепта + повернення одиниці на склад."""
        conn = self.db.get_connection()
        try:
            rx = self.db.get_prescription(prescription_id)
            if not rx or rx['status'] == 'скасований':
                return False

            conn.execute(
                "UPDATE prescriptions SET status='скасований' WHERE id=?",
                (prescription_id,)
            )
            # Повернення на склад
            conn.execute("""
                UPDATE medication_stock
                SET quantity = quantity + 1
                WHERE medication_id = ?
                  AND id = (
                      SELECT id FROM medication_stock
                      WHERE medication_id = ?
                      ORDER BY COALESCE(expiry_date, '9999-12-31') ASC
                      LIMIT 1
                  )
            """, (rx['medication_id'], rx['medication_id']))
            conn.commit()

            self.db.log_action(
                user_id, 'CANCEL_PRESCRIPTION', 'prescriptions',
                prescription_id, f"Скасовано: {rx.get('prescription_number','')}"
            )
            return True
        except Exception:
            try:
                conn.rollback()
            except Exception:
                pass
            return False
