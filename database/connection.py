# database/connection.py
# DatabaseManager — єдина точка доступу до SQLite БД медичного кабінету

import sqlite3
import os
import hashlib
import hmac
import random
import string
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any


def _hash_password(password: str) -> str:
    """Безпечне хешування пароля (PBKDF2-HMAC-SHA256 + salt)."""
    import os as _os
    salt = _os.urandom(16)
    key = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 100_000)
    return salt.hex() + '$' + key.hex()


def _verify_password(password: str, stored: str) -> bool:
    """Перевірка пароля з захистом від timing-атак."""
    try:
        salt_hex, key_hex = stored.split('$', 1)
        salt = bytes.fromhex(salt_hex)
        key = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 100_000)
        return hmac.compare_digest(key.hex(), key_hex)
    except Exception:
        return False


def _generate_prescription_number() -> str:
    digits = ''.join(random.choices(string.digits, k=8))
    return f"RP-{digits}"


def _format_date_ua(date_str: str) -> str:
    """Перетворює YYYY-MM-DD → DD.MM.YYYY."""
    if not date_str:
        return ''
    try:
        return datetime.strptime(date_str[:10], '%Y-%m-%d').strftime('%d.%m.%Y')
    except Exception:
        return date_str


class DatabaseManager:
    """Менеджер реляційної бази даних SQLite для МІС медичного кабінету."""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self._conn: Optional[sqlite3.Connection] = None

    # ------------------------------------------------------------------
    # З'ЄДНАННЯ
    # ------------------------------------------------------------------

    def get_connection(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = sqlite3.connect(self.db_path)
            self._conn.row_factory = sqlite3.Row
            self._conn.execute("PRAGMA foreign_keys = ON")
            self._conn.execute("PRAGMA journal_mode = WAL")
        return self._conn

    def initialize(self):
        """Ініціалізація схеми та початкових даних."""
        conn = self.get_connection()
        schema_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'schema.sql')
        with open(schema_path, 'r', encoding='utf-8') as f:
            conn.executescript(f.read())
        conn.commit()
        self._seed_initial_data()

    def close(self):
        if self._conn:
            self._conn.close()
            self._conn = None

    # ------------------------------------------------------------------
    # ПОЧАТКОВІ ДАНІ (seed)
    # ------------------------------------------------------------------

    def _seed_initial_data(self):
        conn = self.get_connection()

        # --- Ролі ---
        roles = [
            ('admin',     'Адміністратор системи'),
            ('doctor',    'Лікар'),
            ('registrar', 'Реєстратор'),
            ('nurse',     'Медсестра'),
        ]
        conn.executemany(
            "INSERT OR IGNORE INTO roles (name, description) VALUES (?,?)", roles)

        # --- Лікарі ---
        doctors = [
            ('Іванченко', 'Михайло', 'Петрович', 'Терапевт',    'ЛЦ-001', 'Загальна практика'),
            ('Коваленко', 'Олена',   'Василівна', 'Педіатр',     'ЛЦ-002', 'Педіатрія'),
            ('Мельник',   'Андрій',  'Юрійович',  'Кардіолог',   'ЛЦ-003', 'Кардіологія'),
        ]
        conn.executemany("""
            INSERT OR IGNORE INTO doctors
                (last_name,first_name,middle_name,specialty,license_number,department)
            VALUES (?,?,?,?,?,?)""", doctors)

        # --- Користувачі ---
        users_raw = [
            ('admin',      'admin123',   'admin',     None,    'Системний адміністратор'),
            ('ivanchenko', 'doctor123',  'doctor',    'ЛЦ-001','Іванченко Михайло Петрович'),
            ('registrar',  'reg123',     'registrar', None,    'Реєстратор Ольга Сидоренко'),
        ]
        for login, pwd, role_name, lic, fullname in users_raw:
            ph = _hash_password(pwd)
            if lic:
                conn.execute("""
                    INSERT OR IGNORE INTO users
                        (login, password_hash, role_id, doctor_id, full_name)
                    SELECT ?,?, (SELECT id FROM roles WHERE name=?),
                           (SELECT id FROM doctors WHERE license_number=?), ?
                """, (login, ph, role_name, lic, fullname))
            else:
                conn.execute("""
                    INSERT OR IGNORE INTO users
                        (login, password_hash, role_id, full_name)
                    SELECT ?,?, (SELECT id FROM roles WHERE name=?), ?
                """, (login, ph, role_name, fullname))

        # --- МКХ-10 ---
        icd10 = [
            ('J06.9', 'Гостра інфекція верхніх дихальних шляхів, не уточнена',       'J06'),
            ('J18.9', 'Пневмонія, не уточнена',                                       'J18'),
            ('I10',   'Есенціальна (первинна) гіпертензія',                           'I10'),
            ('E11.9', 'Цукровий діабет 2 типу без ускладнень',                        'E11'),
            ('K29.7', 'Гастрит, не уточнений',                                        'K29'),
            ('M54.5', 'Біль у нижній частині спини',                                  'M54'),
            ('J45.9', 'Астма, не уточнена',                                           'J45'),
            ('F32.9', 'Депресивний епізод, не уточнений',                             'F32'),
            ('Z00.0', 'Загальний медичний огляд',                                     'Z00'),
            ('A09',   'Гастроентерит інфекційного та неуточненого походження',        'A09'),
            ('B34.9', 'Вірусна інфекція, не уточнена',                                'B34'),
            ('L30.9', 'Дерматит, не уточнений',                                       'L30'),
            ('G43.9', 'Мігрень, не уточнена',                                         'G43'),
            ('N39.0', 'Інфекція сечовивідних шляхів без встановленої локалізації',    'N39'),
            ('R51',   'Головний біль',                                                 'R51'),
            ('R05',   'Кашель',                                                        'R05'),
            ('R50.9', 'Лихоманка, не уточнена',                                       'R50'),
            ('J02.9', 'Гострий фарингіт, не уточнений',                               'J02'),
            ('J03.9', 'Гострий тонзиліт, не уточнений',                               'J03'),
            ('K35.9', 'Гострий апендицит, не уточнений',                              'K35'),
        ]
        conn.executemany(
            "INSERT OR IGNORE INTO icd10_codes (code,description_ua,category) VALUES (?,?,?)", icd10)

        # --- ICPC-2 ---
        icpc2 = [
            ('R74', 'Гостра інфекція верхніх дихальних шляхів', 'R - Дихальна система'),
            ('K86', 'Артеріальна гіпертензія без ускладнень',   'K - Серцево-судинна система'),
            ('T90', 'Цукровий діабет, незалежний від інсуліну', 'T - Ендокринна система'),
            ('D73', 'Гастроентерит, передбачувана інфекційна',  'D - Травна система'),
            ('L84', 'Синдром поперекового болю',                'L - Опорно-рухова система'),
            ('A97', 'Профілактичне обстеження',                 'A - Загальні та неспецифічні'),
            ('R96', 'Астма',                                    'R - Дихальна система'),
            ('P76', 'Депресивний розлад',                       'P - Психологічні'),
            ('U71', 'Інфекція сечовивідних шляхів',             'U - Сечовидільна система'),
            ('S88', 'Контактний дерматит',                      'S - Шкіра'),
        ]
        conn.executemany(
            "INSERT OR IGNORE INTO icpc2_codes (code,description_ua,chapter) VALUES (?,?,?)", icpc2)

        # --- Медикаменти ---
        meds = [
            ('Амоксицилін',   'Amoxicillin',    'капсули',   '500 мг',      'J01CA04', 'Фармак',      0, 1),
            ('Ібупрофен',     'Ibuprofen',      'таблетки',  '200 мг',      'M01AE01', 'Фармак',      1, 0),
            ('Метформін',     'Metformin',      'таблетки',  '500 мг',      'A10BA02', 'Дарниця',     1, 1),
            ('Лізиноприл',    'Lisinopril',     'таблетки',  '10 мг',       'C09AA03', 'Дарниця',     1, 1),
            ('Пантопразол',   'Pantoprazole',   'таблетки',  '20 мг',       'A02BC02', 'Фармак',      1, 1),
            ('Сальбутамол',   'Salbutamol',     'інгалятор', '100 мкг/доза','R03AC02', 'GlaxoSmith',  1, 1),
            ('Парацетамол',   'Paracetamol',    'таблетки',  '500 мг',      'N02BE01', 'Фармак',      1, 0),
            ('Но-шпа',        'Drotaverine',    'таблетки',  '40 мг',       'A03AD02', 'Хіноін',      0, 0),
            ('Кларитроміцин', 'Clarithromycin', 'таблетки',  '500 мг',      'J01FA09', 'Фармак',      0, 1),
            ('Аторвастатин',  'Atorvastatin',   'таблетки',  '10 мг',       'C10AA05', 'Дарниця',     1, 1),
        ]
        conn.executemany("""
            INSERT OR IGNORE INTO medications
                (name,international_name,form,dosage,atc_code,manufacturer,
                 is_available_program,requires_prescription)
            VALUES (?,?,?,?,?,?,?,?)""", meds)

        # --- Склад ---
        stock = [
            (1, 50,  'уп.', '2027-06-01', 'Б-001'),
            (2, 100, 'уп.', '2027-12-01', 'Б-002'),
            (3, 60,  'уп.', '2027-09-01', 'Б-003'),
            (4, 40,  'уп.', '2027-08-01', 'Б-004'),
            (7, 200, 'уп.', '2027-03-01', 'Б-007'),
        ]
        conn.executemany("""
            INSERT OR IGNORE INTO medication_stock
                (medication_id,quantity,unit,expiry_date,batch_number)
            VALUES (?,?,?,?,?)""", stock)

        # --- Послуги ---
        services = [
            ('Первинний прийом терапевта',   'T001', 300.0, 'НСЗУ-T001'),
            ('Повторний прийом терапевта',    'T002', 200.0, 'НСЗУ-T002'),
            ('Первинний прийом педіатра',     'P001', 300.0, 'НСЗУ-P001'),
            ('ЕКГ',                          'D001', 150.0, 'НСЗУ-D001'),
            ('Загальний аналіз крові',        'L001', 120.0, 'НСЗУ-L001'),
            ('Загальний аналіз сечі',         'L002', 100.0, 'НСЗУ-L002'),
            ('УЗД органів черевної порожнини','U001', 450.0, 'НСЗУ-U001'),
            ('Вакцинація',                   'V001',   0.0, 'НСЗУ-V001'),
        ]
        conn.executemany(
            "INSERT OR IGNORE INTO services (name,code,price,nszu_code) VALUES (?,?,?,?)", services)

        # --- Тестові пацієнти ---
        patients = [
            ('1234567890', 'ЄМК-000001', 'Петренко',   'Іван',    'Михайлович',
             '1985-03-15', 'М', 'м. Київ, вул. Хрещатик, 1',     '+380501234567',
             'petrenko@email.com', 'A(II)+',  'Немає',     'Немає'),
            ('0987654321', 'ЄМК-000002', 'Коваль',     'Олена',   'Сергіївна',
             '1990-07-22', 'Ж', 'м. Київ, вул. Лесі Українки, 15','+380671234567',
             '',                  'B(III)+', 'Пеніцилін', 'Бронхіальна астма'),
            ('1122334455', 'ЄМК-000003', 'Бондаренко', 'Микола',  'Васильович',
             '1965-11-30', 'М', 'м. Київ, вул. Володимирська, 33','+380631234567',
             '',                  'O(I)+',   'Немає',
             'Артеріальна гіпертензія, ЦД 2 типу'),
        ]
        conn.executemany("""
            INSERT OR IGNORE INTO patients
                (ipn,emk_number,last_name,first_name,middle_name,date_of_birth,
                 gender,address,phone,email,blood_type,allergies,chronic_diseases)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""", patients)

        conn.commit()

    # ------------------------------------------------------------------
    # АВТЕНТИФІКАЦІЯ
    # ------------------------------------------------------------------

    def authenticate_user(self, login: str, password: str) -> Optional[Dict]:
        conn = self.get_connection()
        cur = conn.execute("""
            SELECT u.id, u.login, u.full_name, u.role_id, u.doctor_id, r.name AS role_name
            FROM users u JOIN roles r ON u.role_id = r.id
            WHERE u.login = ? AND u.is_active = 1
        """, (login,))
        row = cur.fetchone()
        if row and _verify_password(password, dict(row)['password_hash'] if 'password_hash' in row.keys() else ''):
            return dict(row)
        # Fallback: fetch with password_hash included
        cur2 = conn.execute("""
            SELECT u.id, u.login, u.full_name, u.role_id, u.doctor_id,
                   u.password_hash, r.name AS role_name
            FROM users u JOIN roles r ON u.role_id = r.id
            WHERE u.login = ? AND u.is_active = 1
        """, (login,))
        row2 = cur2.fetchone()
        if row2 and _verify_password(password, row2['password_hash']):
            d = dict(row2)
            d.pop('password_hash', None)
            return d
        return None

    # ------------------------------------------------------------------
    # ПАЦІЄНТИ
    # ------------------------------------------------------------------

    def get_all_patients(self) -> List[Dict]:
        cur = self.get_connection().execute("""
            SELECT id, ipn, emk_number, last_name, first_name, middle_name,
                   date_of_birth, gender, phone
            FROM patients ORDER BY last_name, first_name""")
        return [dict(r) for r in cur.fetchall()]

    def search_patients(self, query: str) -> List[Dict]:
        q = f"%{query}%"
        cur = self.get_connection().execute("""
            SELECT id, ipn, emk_number, last_name, first_name, middle_name,
                   date_of_birth, gender, phone
            FROM patients
            WHERE ipn LIKE ? OR emk_number LIKE ?
               OR last_name LIKE ? OR first_name LIKE ?
               OR (last_name||' '||first_name||' '||COALESCE(middle_name,'')) LIKE ?
            ORDER BY last_name, first_name""",
            (q, q, q, q, q))
        return [dict(r) for r in cur.fetchall()]

    def get_patient(self, patient_id: int) -> Optional[Dict]:
        cur = self.get_connection().execute("""
            SELECT p.*,
                   d.last_name||' '||d.first_name||' '||COALESCE(d.middle_name,'') AS family_doctor_name
            FROM patients p
            LEFT JOIN doctors d ON p.family_doctor_id = d.id
            WHERE p.id = ?""", (patient_id,))
        row = cur.fetchone()
        return dict(row) if row else None

    def add_patient(self, data: Dict) -> int:
        conn = self.get_connection()
        cur = conn.execute("""
            INSERT INTO patients
                (ipn,emk_number,last_name,first_name,middle_name,date_of_birth,
                 gender,address,phone,email,blood_type,allergies,chronic_diseases,
                 is_anonymous,family_doctor_id)
            VALUES (:ipn,:emk_number,:last_name,:first_name,:middle_name,:date_of_birth,
                    :gender,:address,:phone,:email,:blood_type,:allergies,:chronic_diseases,
                    :is_anonymous,:family_doctor_id)""", data)
        conn.commit()
        return cur.lastrowid

    def update_patient(self, patient_id: int, data: Dict) -> None:
        conn = self.get_connection()
        conn.execute("""
            UPDATE patients SET
                ipn=:ipn, emk_number=:emk_number, last_name=:last_name,
                first_name=:first_name, middle_name=:middle_name,
                date_of_birth=:date_of_birth, gender=:gender, address=:address,
                phone=:phone, email=:email, blood_type=:blood_type,
                allergies=:allergies, chronic_diseases=:chronic_diseases,
                family_doctor_id=:family_doctor_id
            WHERE id=:id""", {**data, 'id': patient_id})
        conn.commit()

    def generate_emk_number(self) -> str:
        cur = self.get_connection().execute(
            "SELECT emk_number FROM patients WHERE emk_number LIKE 'ЄМК-%' "
            "ORDER BY id DESC LIMIT 1")
        row = cur.fetchone()
        if row:
            try:
                num = int(row['emk_number'].split('-')[1]) + 1
            except Exception:
                num = 1
        else:
            num = 1
        return f"ЄМК-{num:06d}"

    # ------------------------------------------------------------------
    # ЛІКАРІ
    # ------------------------------------------------------------------

    def get_all_doctors(self) -> List[Dict]:
        cur = self.get_connection().execute("""
            SELECT id, last_name, first_name, middle_name, specialty, department,
                   license_number, phone
            FROM doctors WHERE is_active=1 ORDER BY last_name""")
        return [dict(r) for r in cur.fetchall()]

    def get_doctor(self, doctor_id: int) -> Optional[Dict]:
        cur = self.get_connection().execute(
            "SELECT * FROM doctors WHERE id=?", (doctor_id,))
        row = cur.fetchone()
        return dict(row) if row else None

    # ------------------------------------------------------------------
    # ЗАПИСИ (APPOINTMENTS)
    # ------------------------------------------------------------------

    def get_appointments(self, doctor_id: int = None, date_str: str = None) -> List[Dict]:
        sql = """
            SELECT a.*,
                   p.last_name||' '||p.first_name||' '||COALESCE(p.middle_name,'') AS patient_name,
                   p.phone AS patient_phone,
                   d.last_name||' '||d.first_name AS doctor_name
            FROM appointments a
            JOIN patients p ON a.patient_id = p.id
            JOIN doctors  d ON a.doctor_id  = d.id
            WHERE 1=1"""
        params: list = []
        if doctor_id:
            sql += " AND a.doctor_id=?"
            params.append(doctor_id)
        if date_str:
            sql += " AND DATE(a.scheduled_at)=?"
            params.append(date_str)
        sql += " ORDER BY a.scheduled_at"
        cur = self.get_connection().execute(sql, params)
        return [dict(r) for r in cur.fetchall()]

    def add_appointment(self, data: Dict) -> int:
        conn = self.get_connection()
        cur = conn.execute("""
            INSERT INTO appointments
                (patient_id,doctor_id,scheduled_at,duration_minutes,
                 visit_reason,notes,created_by)
            VALUES (:patient_id,:doctor_id,:scheduled_at,:duration_minutes,
                    :visit_reason,:notes,:created_by)""", data)
        conn.commit()
        return cur.lastrowid

    def update_appointment_status(self, appointment_id: int, status: str) -> None:
        conn = self.get_connection()
        conn.execute("UPDATE appointments SET status=? WHERE id=?", (status, appointment_id))
        conn.commit()

    # ------------------------------------------------------------------
    # ВІЗИТИ
    # ------------------------------------------------------------------

    def get_patient_visits(self, patient_id: int) -> List[Dict]:
        cur = self.get_connection().execute("""
            SELECT v.*,
                   d.last_name||' '||d.first_name||' '||COALESCE(d.middle_name,'') AS doctor_name,
                   d.specialty,
                   i.code AS icpc2_code, i.description_ua AS icpc2_desc
            FROM visits v
            JOIN doctors     d ON v.doctor_id = d.id
            LEFT JOIN icpc2_codes i ON v.icpc2_id = i.id
            WHERE v.patient_id=?
            ORDER BY v.visit_date DESC""", (patient_id,))
        return [dict(r) for r in cur.fetchall()]

    def get_visit(self, visit_id: int) -> Optional[Dict]:
        cur = self.get_connection().execute("""
            SELECT v.*,
                   p.last_name||' '||p.first_name||' '||COALESCE(p.middle_name,'') AS patient_name,
                   p.date_of_birth, p.ipn,
                   d.last_name||' '||d.first_name||' '||COALESCE(d.middle_name,'') AS doctor_name
            FROM visits v
            JOIN patients p ON v.patient_id = p.id
            JOIN doctors  d ON v.doctor_id  = d.id
            WHERE v.id=?""", (visit_id,))
        row = cur.fetchone()
        return dict(row) if row else None

    def add_visit(self, data: Dict) -> int:
        conn = self.get_connection()
        cur = conn.execute("""
            INSERT INTO visits
                (appointment_id,patient_id,doctor_id,visit_date,complaints,
                 anamnesis,objective_data,treatment_plan,visit_type,notes,icpc2_id)
            VALUES (:appointment_id,:patient_id,:doctor_id,:visit_date,:complaints,
                    :anamnesis,:objective_data,:treatment_plan,:visit_type,:notes,:icpc2_id)""",
            data)
        conn.commit()
        return cur.lastrowid

    def update_visit(self, visit_id: int, data: Dict) -> None:
        conn = self.get_connection()
        conn.execute("""
            UPDATE visits SET
                complaints=:complaints, anamnesis=:anamnesis,
                objective_data=:objective_data, treatment_plan=:treatment_plan,
                visit_type=:visit_type, notes=:notes, icpc2_id=:icpc2_id
            WHERE id=:id""", {**data, 'id': visit_id})
        conn.commit()

    # ------------------------------------------------------------------
    # ДІАГНОЗИ
    # ------------------------------------------------------------------

    def get_visit_diagnoses(self, visit_id: int) -> List[Dict]:
        cur = self.get_connection().execute("""
            SELECT d.*, i.code, i.description_ua
            FROM diagnoses d JOIN icd10_codes i ON d.icd10_id = i.id
            WHERE d.visit_id=? ORDER BY d.diagnosis_type""", (visit_id,))
        return [dict(r) for r in cur.fetchall()]

    def add_diagnosis(self, data: Dict) -> int:
        conn = self.get_connection()
        cur = conn.execute("""
            INSERT INTO diagnoses (visit_id,icd10_id,diagnosis_type,description)
            VALUES (:visit_id,:icd10_id,:diagnosis_type,:description)""", data)
        conn.commit()
        return cur.lastrowid

    def delete_diagnosis(self, diagnosis_id: int) -> None:
        conn = self.get_connection()
        conn.execute("DELETE FROM diagnoses WHERE id=?", (diagnosis_id,))
        conn.commit()

    # ------------------------------------------------------------------
    # МКХ-10 / ICPC-2
    # ------------------------------------------------------------------

    def search_icd10(self, query: str) -> List[Dict]:
        q = f"%{query}%"
        cur = self.get_connection().execute("""
            SELECT id, code, description_ua FROM icd10_codes
            WHERE code LIKE ? OR description_ua LIKE ?
            ORDER BY code LIMIT 100""", (q, q))
        return [dict(r) for r in cur.fetchall()]

    def get_all_icd10(self) -> List[Dict]:
        cur = self.get_connection().execute(
            "SELECT id, code, description_ua FROM icd10_codes ORDER BY code")
        return [dict(r) for r in cur.fetchall()]

    def get_all_icpc2(self) -> List[Dict]:
        cur = self.get_connection().execute(
            "SELECT id, code, description_ua FROM icpc2_codes ORDER BY code")
        return [dict(r) for r in cur.fetchall()]

    # ------------------------------------------------------------------
    # РЕЦЕПТИ
    # ------------------------------------------------------------------

    def get_patient_prescriptions(self, patient_id: int) -> List[Dict]:
        cur = self.get_connection().execute("""
            SELECT pr.*,
                   m.name AS medication_name, m.form, m.dosage AS med_dosage,
                   m.is_available_program,
                   d.last_name||' '||d.first_name AS doctor_name,
                   v.visit_date
            FROM prescriptions pr
            JOIN medications m ON pr.medication_id = m.id
            JOIN doctors     d ON pr.doctor_id     = d.id
            JOIN visits      v ON pr.visit_id      = v.id
            WHERE pr.patient_id=?
            ORDER BY pr.created_at DESC""", (patient_id,))
        return [dict(r) for r in cur.fetchall()]

    def add_prescription(self, data: Dict) -> int:
        data.setdefault('prescription_number', _generate_prescription_number())
        conn = self.get_connection()
        cur = conn.execute("""
            INSERT INTO prescriptions
                (visit_id,patient_id,doctor_id,medication_id,dosage,frequency,
                 duration_days,instructions,is_eprescription,is_available_program,
                 prescription_number,valid_until)
            VALUES (:visit_id,:patient_id,:doctor_id,:medication_id,:dosage,:frequency,
                    :duration_days,:instructions,:is_eprescription,:is_available_program,
                    :prescription_number,:valid_until)""", data)
        conn.commit()
        return cur.lastrowid

    def reduce_medication_stock(self, medication_id: int, quantity: int = 1) -> bool:
        """FIFO-зменшення залишку медикаменту на складі."""
        conn = self.get_connection()
        conn.execute("""
            UPDATE medication_stock
            SET quantity = MAX(0, quantity - ?)
            WHERE id = (
                SELECT id FROM medication_stock
                WHERE medication_id = ? AND quantity > 0
                ORDER BY COALESCE(expiry_date, '9999-12-31') ASC
                LIMIT 1)""", (quantity, medication_id))
        changed = conn.execute("SELECT changes()").fetchone()[0]
        conn.commit()
        return changed > 0

    def get_prescription(self, prescription_id: int) -> Optional[Dict]:
        cur = self.get_connection().execute("""
            SELECT pr.*,
                   m.name AS medication_name, m.form, m.dosage AS med_dosage,
                   m.atc_code, m.is_available_program,
                   p.last_name||' '||p.first_name||' '||COALESCE(p.middle_name,'') AS patient_name,
                   p.date_of_birth, p.ipn AS patient_ipn,
                   d.last_name||' '||d.first_name||' '||COALESCE(d.middle_name,'') AS doctor_name,
                   d.license_number, d.specialty
            FROM prescriptions pr
            JOIN medications m ON pr.medication_id = m.id
            JOIN patients    p ON pr.patient_id    = p.id
            JOIN doctors     d ON pr.doctor_id     = d.id
            WHERE pr.id=?""", (prescription_id,))
        row = cur.fetchone()
        return dict(row) if row else None

    # ------------------------------------------------------------------
    # МЕДИКАМЕНТИ
    # ------------------------------------------------------------------

    def get_all_medications(self) -> List[Dict]:
        cur = self.get_connection().execute(
            "SELECT id, name, form, dosage, is_available_program FROM medications ORDER BY name")
        return [dict(r) for r in cur.fetchall()]

    def search_medications(self, query: str) -> List[Dict]:
        q = f"%{query}%"
        cur = self.get_connection().execute("""
            SELECT id, name, form, dosage, is_available_program, international_name
            FROM medications WHERE name LIKE ? OR international_name LIKE ?
            ORDER BY name LIMIT 20""", (q, q))
        return [dict(r) for r in cur.fetchall()]

    def get_medication_stock(self) -> List[Dict]:
        cur = self.get_connection().execute("""
            SELECT ms.*, m.name AS medication_name, m.form, m.dosage
            FROM medication_stock ms JOIN medications m ON ms.medication_id = m.id
            ORDER BY m.name""")
        return [dict(r) for r in cur.fetchall()]

    # ------------------------------------------------------------------
    # ФІНАНСИ
    # ------------------------------------------------------------------

    def add_billing(self, data: Dict) -> int:
        conn = self.get_connection()
        cur = conn.execute("""
            INSERT INTO billing (visit_id,service_id,amount,is_paid,payment_type)
            VALUES (:visit_id,:service_id,:amount,:is_paid,:payment_type)""", data)
        conn.commit()
        return cur.lastrowid

    def get_billing_report(self, start_date: str, end_date: str) -> List[Dict]:
        cur = self.get_connection().execute("""
            SELECT b.*, v.visit_date, s.name AS service_name, s.nszu_code,
                   p.last_name||' '||p.first_name AS patient_name, p.ipn AS patient_ipn,
                   d.last_name||' '||d.first_name AS doctor_name
            FROM billing b
            JOIN visits   v ON b.visit_id   = v.id
            JOIN services s ON b.service_id = s.id
            JOIN patients p ON v.patient_id = p.id
            JOIN doctors  d ON v.doctor_id  = d.id
            WHERE DATE(v.visit_date) BETWEEN ? AND ?
            ORDER BY v.visit_date""", (start_date, end_date))
        return [dict(r) for r in cur.fetchall()]

    def get_nszu_report_data(self, start_date: str, end_date: str) -> Dict:
        conn = self.get_connection()
        v = dict(conn.execute("""
            SELECT COUNT(*) AS total_visits,
                   SUM(CASE WHEN visit_type='первинний'  THEN 1 ELSE 0 END) AS primary_visits,
                   SUM(CASE WHEN visit_type='повторний'  THEN 1 ELSE 0 END) AS repeat_visits,
                   SUM(CASE WHEN visit_type='профілактичний' THEN 1 ELSE 0 END) AS prev_visits
            FROM visits WHERE DATE(visit_date) BETWEEN ? AND ?
        """, (start_date, end_date)).fetchone())

        b = dict(conn.execute("""
            SELECT COALESCE(SUM(amount),0)                                         AS total_amount,
                   COALESCE(SUM(CASE WHEN payment_type='НСЗУ' THEN amount ELSE 0 END),0) AS nszu_amount,
                   COALESCE(SUM(CASE WHEN payment_type='готівка' THEN amount ELSE 0 END),0) AS cash_amount
            FROM billing bi JOIN visits v ON bi.visit_id=v.id
            WHERE DATE(v.visit_date) BETWEEN ? AND ?
        """, (start_date, end_date)).fetchone())

        diag = [dict(r) for r in conn.execute("""
            SELECT i.code, i.description_ua, COUNT(*) AS cnt
            FROM diagnoses di JOIN icd10_codes i ON di.icd10_id=i.id
            JOIN visits v ON di.visit_id=v.id
            WHERE DATE(v.visit_date) BETWEEN ? AND ?
            GROUP BY i.code ORDER BY cnt DESC LIMIT 10
        """, (start_date, end_date)).fetchall()]

        rx = dict(conn.execute("""
            SELECT COUNT(*) AS total_rx,
                   SUM(CASE WHEN is_available_program=1 THEN 1 ELSE 0 END) AS avail_meds
            FROM prescriptions WHERE DATE(created_at) BETWEEN ? AND ?
        """, (start_date, end_date)).fetchone())

        return {
            'visits': v, 'billing': b,
            'top_diagnoses': diag, 'prescriptions': rx,
            'period': {'start': start_date, 'end': end_date},
        }

    def get_all_services(self) -> List[Dict]:
        cur = self.get_connection().execute("SELECT * FROM services ORDER BY name")
        return [dict(r) for r in cur.fetchall()]

    # ------------------------------------------------------------------
    # ЛОГИ БЕЗПЕКИ
    # ------------------------------------------------------------------

    def log_action(self, user_id: int, action: str,
                   table_name: str = None, record_id: int = None,
                   details: str = None) -> None:
        conn = self.get_connection()
        conn.execute("""
            INSERT INTO security_logs (user_id,action,table_name,record_id,details)
            VALUES (?,?,?,?,?)""", (user_id, action, table_name, record_id, details))
        conn.commit()

    def get_security_logs(self, limit: int = 200) -> List[Dict]:
        cur = self.get_connection().execute("""
            SELECT sl.*, u.login, u.full_name
            FROM security_logs sl LEFT JOIN users u ON sl.user_id=u.id
            ORDER BY sl.timestamp DESC LIMIT ?""", (limit,))
        return [dict(r) for r in cur.fetchall()]

    # ------------------------------------------------------------------
    # ЗГОДИ ПАЦІЄНТІВ
    # ------------------------------------------------------------------

    def add_consent(self, patient_id: int, consent_type: str, user_id: int) -> None:
        conn = self.get_connection()
        conn.execute("""
            INSERT INTO patient_consents (patient_id,consent_type,signed_by_user_id)
            VALUES (?,?,?)""", (patient_id, consent_type, user_id))
        conn.commit()
