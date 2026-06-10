-- ============================================================
-- СХЕМА БАЗИ ДАНИХ МЕДИЧНОГО КАБІНЕТУ
-- МІС «Медичний кабінет» | SQLite
-- Версія 1.0 | 2026
-- ============================================================

PRAGMA foreign_keys = ON;

-- 1. РОЛІ КОРИСТУВАЧІВ
CREATE TABLE IF NOT EXISTS roles (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL UNIQUE,
    description TEXT
);

-- 2. КОРИСТУВАЧІ СИСТЕМИ
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    login         TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    role_id       INTEGER NOT NULL,
    doctor_id     INTEGER,
    full_name     TEXT    NOT NULL,
    is_active     INTEGER NOT NULL DEFAULT 1,
    created_at    TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    FOREIGN KEY (role_id)   REFERENCES roles(id),
    FOREIGN KEY (doctor_id) REFERENCES doctors(id)
);

-- 3. ЛІКАРІ
CREATE TABLE IF NOT EXISTS doctors (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    last_name      TEXT NOT NULL,
    first_name     TEXT NOT NULL,
    middle_name    TEXT,
    specialty      TEXT NOT NULL,
    license_number TEXT UNIQUE,
    department     TEXT,
    phone          TEXT,
    email          TEXT,
    is_active      INTEGER NOT NULL DEFAULT 1
);

-- 4. ПАЦІЄНТИ (ЄМК)
CREATE TABLE IF NOT EXISTS patients (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    ipn              TEXT UNIQUE,        -- ІПН / РНОКПП (10 цифр)
    emk_number       TEXT UNIQUE,        -- Номер ЄМК в eHealth
    last_name        TEXT NOT NULL,
    first_name       TEXT NOT NULL,
    middle_name      TEXT,
    date_of_birth    TEXT,               -- YYYY-MM-DD
    gender           TEXT CHECK(gender IN ('М','Ж')),
    address          TEXT,
    phone            TEXT,
    email            TEXT,
    blood_type       TEXT,
    allergies        TEXT,
    chronic_diseases TEXT,
    is_anonymous     INTEGER NOT NULL DEFAULT 0,
    family_doctor_id INTEGER,
    registration_date TEXT NOT NULL DEFAULT (date('now','localtime')),
    FOREIGN KEY (family_doctor_id) REFERENCES doctors(id)
);

-- 5. ДОВІДНИК МКХ-10 (діагнози)
CREATE TABLE IF NOT EXISTS icd10_codes (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    code           TEXT NOT NULL UNIQUE,
    description_ua TEXT NOT NULL,
    category       TEXT
);

-- 6. ДОВІДНИК ICPC-2 (причини звернень)
CREATE TABLE IF NOT EXISTS icpc2_codes (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    code           TEXT NOT NULL UNIQUE,
    description_ua TEXT NOT NULL,
    chapter        TEXT
);

-- 7. МЕДИКАМЕНТИ
CREATE TABLE IF NOT EXISTS medications (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    name                 TEXT NOT NULL,
    international_name   TEXT,
    form                 TEXT,   -- таблетки, капсули, ін'єкції, інгалятор
    dosage               TEXT,
    atc_code             TEXT,
    manufacturer         TEXT,
    is_available_program INTEGER NOT NULL DEFAULT 0, -- «Доступні ліки»
    requires_prescription INTEGER NOT NULL DEFAULT 1
);

-- 8. СКЛАД МЕДИКАМЕНТІВ
CREATE TABLE IF NOT EXISTS medication_stock (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    medication_id INTEGER NOT NULL,
    quantity      INTEGER NOT NULL DEFAULT 0,
    unit          TEXT    NOT NULL DEFAULT 'шт.',
    expiry_date   TEXT,
    batch_number  TEXT,
    supplier      TEXT,
    received_date TEXT NOT NULL DEFAULT (date('now','localtime')),
    FOREIGN KEY (medication_id) REFERENCES medications(id)
);

-- 9. ЗАПИСИ (РОЗКЛАД)
CREATE TABLE IF NOT EXISTS appointments (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id       INTEGER NOT NULL,
    doctor_id        INTEGER NOT NULL,
    scheduled_at     TEXT    NOT NULL,       -- YYYY-MM-DD HH:MM:SS
    duration_minutes INTEGER NOT NULL DEFAULT 30,
    status           TEXT    NOT NULL DEFAULT 'заплановано'
                     CHECK(status IN ('заплановано','підтверджено','завершено','скасовано','не з''явився')),
    visit_reason     TEXT,
    notes            TEXT,
    created_by       INTEGER,
    created_at       TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    FOREIGN KEY (patient_id)  REFERENCES patients(id),
    FOREIGN KEY (doctor_id)   REFERENCES doctors(id),
    FOREIGN KEY (created_by)  REFERENCES users(id)
);

-- 10. КОНСУЛЬТАЦІЇ (ВІЗИТИ)
CREATE TABLE IF NOT EXISTS visits (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    appointment_id INTEGER,
    patient_id     INTEGER NOT NULL,
    doctor_id      INTEGER NOT NULL,
    visit_date     TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    complaints     TEXT,
    anamnesis      TEXT,
    objective_data TEXT,   -- об'єктивні дані огляду
    treatment_plan TEXT,
    visit_type     TEXT    NOT NULL DEFAULT 'первинний'
                   CHECK(visit_type IN ('первинний','повторний','профілактичний','невідкладний')),
    notes          TEXT,
    icpc2_id       INTEGER,
    FOREIGN KEY (appointment_id) REFERENCES appointments(id),
    FOREIGN KEY (patient_id)     REFERENCES patients(id),
    FOREIGN KEY (doctor_id)      REFERENCES doctors(id),
    FOREIGN KEY (icpc2_id)       REFERENCES icpc2_codes(id)
);

-- 11. ДІАГНОЗИ (МКХ-10) ДО ВІЗИТУ  [зв'язок «багато-до-багатьох» visits ↔ icd10_codes]
CREATE TABLE IF NOT EXISTS diagnoses (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    visit_id       INTEGER NOT NULL,
    icd10_id       INTEGER NOT NULL,
    diagnosis_type TEXT NOT NULL DEFAULT 'основний'
                   CHECK(diagnosis_type IN ('основний','супутній','ускладнення')),
    description    TEXT,
    FOREIGN KEY (visit_id)  REFERENCES visits(id)  ON DELETE CASCADE,
    FOREIGN KEY (icd10_id)  REFERENCES icd10_codes(id)
);

-- 12. ЕЛЕКТРОННІ РЕЦЕПТИ (ePrescription)
CREATE TABLE IF NOT EXISTS prescriptions (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    visit_id             INTEGER NOT NULL,
    patient_id           INTEGER NOT NULL,
    doctor_id            INTEGER NOT NULL,
    medication_id        INTEGER NOT NULL,
    dosage               TEXT NOT NULL,
    frequency            TEXT NOT NULL,
    duration_days        INTEGER,
    instructions         TEXT,
    is_eprescription     INTEGER NOT NULL DEFAULT 1,
    is_available_program INTEGER NOT NULL DEFAULT 0,
    prescription_number  TEXT UNIQUE,
    status               TEXT NOT NULL DEFAULT 'активний'
                         CHECK(status IN ('активний','виданий','скасований','прострочений')),
    created_at           TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    valid_until          TEXT,
    FOREIGN KEY (visit_id)      REFERENCES visits(id),
    FOREIGN KEY (patient_id)    REFERENCES patients(id),
    FOREIGN KEY (doctor_id)     REFERENCES doctors(id),
    FOREIGN KEY (medication_id) REFERENCES medications(id)
);

-- 13. КАТАЛОГ МЕДИЧНИХ ПОСЛУГ
CREATE TABLE IF NOT EXISTS services (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    code        TEXT    UNIQUE,
    price       REAL    NOT NULL DEFAULT 0,
    nszu_code   TEXT,
    description TEXT
);

-- 14. ФІНАНСОВИЙ ОБЛІК (BILLING)
CREATE TABLE IF NOT EXISTS billing (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    visit_id     INTEGER NOT NULL,
    service_id   INTEGER NOT NULL,
    amount       REAL    NOT NULL,
    is_paid      INTEGER NOT NULL DEFAULT 0,
    payment_type TEXT    NOT NULL DEFAULT 'НСЗУ'
                 CHECK(payment_type IN ('НСЗУ','готівка','безготівка','безкоштовно')),
    nszu_reported INTEGER NOT NULL DEFAULT 0,
    created_at   TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    FOREIGN KEY (visit_id)   REFERENCES visits(id),
    FOREIGN KEY (service_id) REFERENCES services(id)
);

-- 15. ЛОГИ БЕЗПЕКИ (аудит доступу до ЄМК)
CREATE TABLE IF NOT EXISTS security_logs (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER,
    action     TEXT NOT NULL,
    table_name TEXT,
    record_id  INTEGER,
    details    TEXT,
    timestamp  TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    FOREIGN KEY (user_id) REFERENCES users(id)
);

-- 16. ЗГОДИ ПАЦІЄНТІВ НА ОБРОБКУ ПЕРСОНАЛЬНИХ ДАНИХ
CREATE TABLE IF NOT EXISTS patient_consents (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id       INTEGER NOT NULL,
    consent_type     TEXT    NOT NULL,  -- 'персональні дані', 'ЄМК', 'телемедицина'
    signed_at        TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    is_active        INTEGER NOT NULL DEFAULT 1,
    signed_by_user_id INTEGER,
    FOREIGN KEY (patient_id)        REFERENCES patients(id),
    FOREIGN KEY (signed_by_user_id) REFERENCES users(id)
);

-- ============================================================
-- ІНДЕКСИ ДЛЯ ОПТИМІЗАЦІЇ ЗАПИТІВ
-- ============================================================
CREATE INDEX IF NOT EXISTS idx_patients_ipn       ON patients(ipn);
CREATE INDEX IF NOT EXISTS idx_patients_emk       ON patients(emk_number);
CREATE INDEX IF NOT EXISTS idx_patients_name      ON patients(last_name, first_name);
CREATE INDEX IF NOT EXISTS idx_visits_patient     ON visits(patient_id);
CREATE INDEX IF NOT EXISTS idx_visits_doctor      ON visits(doctor_id);
CREATE INDEX IF NOT EXISTS idx_visits_date        ON visits(visit_date);
CREATE INDEX IF NOT EXISTS idx_diagnoses_visit    ON diagnoses(visit_id);
CREATE INDEX IF NOT EXISTS idx_prescriptions_pat  ON prescriptions(patient_id);
CREATE INDEX IF NOT EXISTS idx_appointments_date  ON appointments(scheduled_at);
CREATE INDEX IF NOT EXISTS idx_security_timestamp ON security_logs(timestamp);
