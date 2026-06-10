# services/nszu_service.py
# ============================================================
# РІВЕНЬ БІЗНЕС-ЛОГІКИ — Складні SQL-запити для НСЗУ звітності
# Усі запити використовують JOIN 4-5 таблиць + GROUP BY + CASE
# ============================================================

from typing import Dict, List
from database.connection import DatabaseManager


class NszuService:
    """
    Бізнес-логіка для формування звітності НСЗУ.

    Місце в 3-рівневій архітектурі:
    ┌──────────────────────────────────────────────┐
    │  Рівень UI (ReportsWidget)  →  викликає      │
    ├──────────────────────────────────────────────┤
    │  NszuService (Бізнес-логіка)  ←  ЦЕЙ КЛАС   │
    ├──────────────────────────────────────────────┤
    │  DatabaseManager / SQLite (Рівень даних)     │
    └──────────────────────────────────────────────┘

    Реалізує JOIN 4-5 таблиць з агрегацією для:
    - Програми «Доступні ліки»
    - Навантаження лікарів
    - Захворюваності за МКХ-10
    - Фінансової розбивки
    """

    def __init__(self, db: DatabaseManager):
        self.db = db

    # ------------------------------------------------------------------
    # ПРОГРАМА «ДОСТУПНІ ЛІКИ» — JOIN 5 таблиць
    # prescriptions → medications → patients → doctors → visits
    # ------------------------------------------------------------------

    def get_available_meds_stats(self, start_date: str, end_date: str) -> List[Dict]:
        """
        Статистика програми «Доступні ліки».
        JOIN 5 таблиць: prescriptions ↔ medications ↔ patients ↔ doctors ↔ visits
        """
        rows = self.db.get_connection().execute("""
            SELECT
                m.name                                                   AS medication_name,
                m.international_name,
                m.atc_code,
                m.form,
                COUNT(pr.id)                                             AS total_prescriptions,
                COUNT(DISTINCT pr.patient_id)                            AS unique_patients,
                SUM(CASE WHEN pr.status = 'виданий'  THEN 1 ELSE 0 END) AS dispensed,
                SUM(CASE WHEN pr.status = 'активний' THEN 1 ELSE 0 END) AS active,
                ROUND(AVG(pr.duration_days), 1)                          AS avg_duration_days,
                d.last_name || ' ' || d.first_name                       AS prescribing_doctor,
                d.specialty
            FROM prescriptions pr
            JOIN medications m ON pr.medication_id = m.id
            JOIN patients    p ON pr.patient_id    = p.id
            JOIN doctors     d ON pr.doctor_id     = d.id
            JOIN visits      v ON pr.visit_id      = v.id
            WHERE pr.is_available_program = 1
              AND DATE(pr.created_at) BETWEEN :start AND :end
            GROUP BY m.id, d.id
            ORDER BY total_prescriptions DESC
        """, {'start': start_date, 'end': end_date}).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # НАВАНТАЖЕННЯ ЛІКАРІВ — LEFT JOIN 3 таблиць + CASE-агрегація
    # doctors → visits → prescriptions
    # ------------------------------------------------------------------

    def get_doctor_workload(self, start_date: str, end_date: str) -> List[Dict]:
        """
        Навантаження лікарів за період.
        LEFT JOIN 3 таблиць + CASE WHEN агрегація по типах прийому.
        """
        rows = self.db.get_connection().execute("""
            SELECT
                d.id                                                          AS doctor_id,
                d.last_name || ' ' || d.first_name || ' ' ||
                    COALESCE(d.middle_name, '')                               AS doctor_name,
                d.specialty,
                d.department,
                COUNT(DISTINCT v.id)                                          AS total_visits,
                SUM(CASE WHEN v.visit_type = 'первинний'      THEN 1 ELSE 0 END) AS primary_v,
                SUM(CASE WHEN v.visit_type = 'повторний'      THEN 1 ELSE 0 END) AS repeat_v,
                SUM(CASE WHEN v.visit_type = 'профілактичний' THEN 1 ELSE 0 END) AS prev_v,
                SUM(CASE WHEN v.visit_type = 'невідкладний'   THEN 1 ELSE 0 END) AS urgent_v,
                COUNT(DISTINCT v.patient_id)                                  AS unique_patients,
                COUNT(DISTINCT pr.id)                                         AS prescriptions_issued
            FROM doctors d
            LEFT JOIN visits        v  ON d.id = v.doctor_id
                AND DATE(v.visit_date) BETWEEN :start AND :end
            LEFT JOIN prescriptions pr ON d.id = pr.doctor_id
                AND DATE(pr.created_at) BETWEEN :start AND :end
            WHERE d.is_active = 1
            GROUP BY d.id
            ORDER BY total_visits DESC
        """, {'start': start_date, 'end': end_date}).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # ЗАХВОРЮВАНІСТЬ МКХ-10 — JOIN 4 таблиць
    # diagnoses → icd10_codes → visits → patients
    # ------------------------------------------------------------------

    def get_disease_incidence(self, start_date: str, end_date: str) -> List[Dict]:
        """
        Захворюваність за МКХ-10 з розподілом за статтю.
        JOIN 4 таблиць: diagnoses ↔ icd10_codes ↔ visits ↔ patients
        """
        rows = self.db.get_connection().execute("""
            SELECT
                i.code                                              AS icd10_code,
                i.description_ua,
                i.category,
                dg.diagnosis_type,
                COUNT(dg.id)                                        AS total_cases,
                COUNT(DISTINCT v.patient_id)                        AS unique_patients,
                SUM(CASE WHEN p.gender = 'М' THEN 1 ELSE 0 END)    AS male_cases,
                SUM(CASE WHEN p.gender = 'Ж' THEN 1 ELSE 0 END)    AS female_cases
            FROM diagnoses   dg
            JOIN icd10_codes i ON dg.icd10_id = i.id
            JOIN visits      v ON dg.visit_id  = v.id
            JOIN patients    p ON v.patient_id = p.id
            WHERE DATE(v.visit_date) BETWEEN :start AND :end
            GROUP BY i.code, dg.diagnosis_type
            ORDER BY total_cases DESC
            LIMIT 20
        """, {'start': start_date, 'end': end_date}).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # ФІНАНСОВА РОЗБИВКА — JOIN 4 таблиць
    # billing → services → visits → doctors
    # ------------------------------------------------------------------

    def get_financial_breakdown(self, start_date: str, end_date: str) -> List[Dict]:
        """
        Фінансова розбивка по послугах та спеціальностях.
        JOIN 4 таблиць: billing ↔ services ↔ visits ↔ doctors
        """
        rows = self.db.get_connection().execute("""
            SELECT
                s.name                                               AS service_name,
                s.code                                               AS service_code,
                s.nszu_code,
                d.specialty,
                COUNT(b.id)                                          AS service_count,
                ROUND(SUM(b.amount), 2)                              AS total_amount,
                ROUND(SUM(CASE WHEN b.payment_type = 'НСЗУ'
                               THEN b.amount ELSE 0 END), 2)         AS nszu_amount,
                ROUND(SUM(CASE WHEN b.payment_type = 'готівка'
                               THEN b.amount ELSE 0 END), 2)         AS cash_amount,
                ROUND(AVG(b.amount), 2)                              AS avg_amount
            FROM billing  b
            JOIN services s ON b.service_id = s.id
            JOIN visits   v ON b.visit_id   = v.id
            JOIN doctors  d ON v.doctor_id  = d.id
            WHERE DATE(v.visit_date) BETWEEN :start AND :end
            GROUP BY s.id, d.specialty
            ORDER BY total_amount DESC
        """, {'start': start_date, 'end': end_date}).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # ЗВЕДЕНИЙ ЗВІТ — усі секції
    # ------------------------------------------------------------------

    def get_full_report(self, start_date: str, end_date: str) -> Dict:
        """Зведений звіт для PDF-генерації: базова статистика + всі розрізи."""
        base = self.db.get_nszu_report_data(start_date, end_date)
        return {
            **base,
            'available_meds':      self.get_available_meds_stats(start_date, end_date),
            'doctor_workload':     self.get_doctor_workload(start_date, end_date),
            'disease_incidence':   self.get_disease_incidence(start_date, end_date),
            'financial_breakdown': self.get_financial_breakdown(start_date, end_date),
        }
