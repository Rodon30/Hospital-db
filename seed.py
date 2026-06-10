# seed.py
# ============================================================
# Скрипт наповнення БД реалістичними тестовими даними
# Для демонстрації на захисті кваліфікаційної роботи
# Запуск: python seed.py  або  python seed.py --force
# ============================================================

import sys
import os
import random
from datetime import datetime, date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database.connection import DatabaseManager, _generate_prescription_number

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hospital.db')

# ------------------------------------------------------------------
# 20 РЕАЛІСТИЧНИХ ПАЦІЄНТІВ (українські ПІБ)
# Формат: (прізвище, ім'я, по_батькові, дата_нар., стать, телефон, адреса,
#           кров, алергії, хронічні)
# ------------------------------------------------------------------
PATIENTS_DATA = [
    ('Шевченко',   'Тарас',     'Григорович',  '1978-03-09', 'М', '+380501234001',
     'м. Київ, вул. Шевченка, 1',          'A(II)+',   'Немає',           'Гіпертонічна хвороба'),
    ('Франко',     'Леся',      'Іванівна',    '1991-05-25', 'Ж', '+380672234002',
     'м. Львів, пр. Свободи, 15',          'B(III)-',  'Пеніцилін',       'Бронхіальна астма'),
    ('Гнатенко',   'Олексій',   'Петрович',    '1965-11-12', 'М', '+380631234003',
     'м. Харків, вул. Сумська, 22',        'O(I)+',    'Немає',           'ЦД 2 типу, Ожиріння'),
    ('Мороз',      'Ірина',     'Василівна',   '1982-08-30', 'Ж', '+380501234004',
     'м. Одеса, вул. Дерибасівська, 3',    'AB(IV)+',  'Немає',           'Немає'),
    ('Павленко',   'Сергій',    'Олегович',    '1955-01-17', 'М', '+380672234005',
     'м. Дніпро, пр. Гагаріна, 44',        'A(II)-',   'Аспірин',         'ІХС, Гіпертонія'),
    ('Лисенко',    'Марина',    'Андріївна',   '2001-06-03', 'Ж', '+380631234006',
     'м. Київ, вул. Хрещатик, 10',         'O(I)+',    'Немає',           'Немає'),
    ('Кравченко',  'Микита',    'Юрійович',    '1973-09-21', 'М', '+380501234007',
     'м. Запоріжжя, вул. Перемоги, 5',     'B(III)+',  'Немає',           'Виразкова хвороба шлунку'),
    ('Бойко',      'Надія',     'Семенівна',   '1948-12-08', 'Ж', '+380672234008',
     'м. Полтава, вул. Пушкіна, 18',       'A(II)+',   'Йод',             'Гіпотиреоз, Гіпертонія'),
    ('Яковенко',   'Денис',     'Вікторович',  '1986-04-14', 'М', '+380631234009',
     'м. Вінниця, пр. Юності, 7',          'AB(IV)-',  'Немає',           'Немає'),
    ('Сидоренко',  'Оксана',    'Миколаївна',  '1969-07-29', 'Ж', '+380501234010',
     'м. Черкаси, вул. Гагаріна, 33',      'O(I)-',    'Немає',           'ЦД 2 типу'),
    ('Тимченко',   'Валентин',  'Іванович',    '1959-02-11', 'М', '+380672234011',
     'м. Суми, вул. Горького, 9',          'B(III)+',  'Сульфаніламіди',  'Хронічний гастрит, Гіпертонія'),
    ('Власенко',   'Тетяна',    'Олександрівна','1994-10-05', 'Ж', '+380631234012',
     'м. Луцьк, пр. Волі, 20',             'A(II)+',   'Немає',           'Немає'),
    ('Стеценко',   'Роман',     'Павлович',    '1977-06-16', 'М', '+380501234013',
     'м. Рівне, вул. Соборна, 12',         'O(I)+',    'Немає',           'Хронічний бронхіт'),
    ('Гриценко',   'Людмила',   'Федорівна',   '1939-03-24', 'Ж', '+380672234014',
     'м. Житомир, вул. Київська, 6',       'B(III)-',  'Новокаїн',        'ХСН, Гіпертонія, ЦД 2 типу'),
    ('Савченко',   'Артем',     'Богданович',  '2005-08-18', 'М', '+380631234015',
     'м. Івано-Франківськ, вул. Незалежності, 25', 'AB(IV)+', 'Немає',   'Немає'),
    ('Нікітенко',  'Валерія',   'Сергіївна',   '1988-12-31', 'Ж', '+380501234016',
     'м. Чернігів, пр. Миру, 14',          'O(I)+',    'Пеніцилін',       'Немає'),
    ('Данченко',   'Максим',    'Ігорович',    '1971-05-07', 'М', '+380672234017',
     'м. Херсон, вул. Перекопська, 8',     'A(II)+',   'Немає',           'Псоріаз'),
    ('Олійник',    'Ганна',     'Василівна',   '1964-09-13', 'Ж', '+380631234018',
     'м. Ужгород, вул. Кирила і Мефодія, 3','B(III)+', 'Немає',           'Ревматоїдний артрит'),
    ('Карпенко',   'Владислав', 'Миколайович', '1996-01-22', 'М', '+380501234019',
     'м. Тернопіль, вул. Руська, 16',      'O(I)-',    'Немає',           'Немає'),
    ('Дяченко',    'Світлана',  'Борисівна',   '1952-07-04', 'Ж', '+380672234020',
     'м. Кропивницький, пр. Університетський, 11', 'A(II)-', 'Аспірин, НПЗП',
     'ІХС, Гіпертонія, Остеопороз'),
]

# ------------------------------------------------------------------
# РЕАЛІСТИЧНІ КЛІНІЧНІ СЦЕНАРІЇ ДЛЯ ВІЗИТІВ
# ------------------------------------------------------------------
VISIT_SCENARIOS = [
    {
        'complaints':     'Кашель, нежить, підвищена температура до 37.8°C, загальна слабкість',
        'anamnesis':      "Захворів 3 дні тому після переохолодження. Самостійно приймав парацетамол.",
        'objective_data': 'Стан задовільний. Зів гіперемований. Т 37.6°C. ЧСС 88 уд/хв. Дихання везикулярне.',
        'treatment':      'Амоксицилін 500мг 3р/д 7 днів. Рясне тепле пиття. Парацетамол при Т>38.',
        'visit_type':     'первинний',
    },
    {
        'complaints':     'Головний біль, відчуття тиску у скронях, запаморочення',
        'anamnesis':      "Гіпертонічна хвороба протягом 5 років. Регулярно вимірює АТ.",
        'objective_data': 'АТ 160/95 мм рт.ст. ЧСС 82 уд/хв. Т 36.6°C. Пульс ритмічний.',
        'treatment':      'Лізиноприл 10мг 1р/д постійно. Контроль АТ щоденно. Обмеження солі.',
        'visit_type':     'повторний',
    },
    {
        'complaints':     'Підвищений рівень цукру за результатами самоконтролю, спрага',
        'anamnesis':      "ЦД 2 типу 7 років. Отримує Метформін. Дієта порушує.",
        'objective_data': 'Глюкоза крові 9.2 ммоль/л. ІМТ 31.2. АТ 130/80. Т 36.7°C.',
        'treatment':      'Метформін 500мг 2р/д, збільшити до 1000мг ввечері. Дієта №9. HbA1c через 3 міс.',
        'visit_type':     'повторний',
    },
    {
        'complaints':     'Болі у животі після їжі, нудота, печія',
        'anamnesis':      "Болі протягом 2 тижнів. Вживає гостру їжу. Стрес на роботі.",
        'objective_data': 'Живіт м\'який, болючий при пальпації в епігастрії. Т 36.6°C.',
        'treatment':      'Пантопразол 20мг 1р/д вранці 28 днів. Дієта. Виключити алкоголь.',
        'visit_type':     'первинний',
    },
    {
        'complaints':     'Болі у попереку, що посилюються при русі та тривалому сидінні',
        'anamnesis':      "Болі 1 тиждень після підйому ваги. Сидяча робота.",
        'objective_data': 'Хворобливість при пальпації паравертебральних м\'язів L4-L5. Т 36.5°C.',
        'treatment':      'Ібупрофен 400мг 3р/д після їжі 5 днів. ЛФК. Ортопедичний матрац.',
        'visit_type':     'первинний',
    },
    {
        'complaints':     'Без скарг. Плановий профілактичний огляд.',
        'anamnesis':      "Профілактичний огляд 1 раз на рік. Хронічних захворювань немає.",
        'objective_data': 'Загальний стан задовільний. АТ 120/75. ЧСС 72. Т 36.6°C. Без патології.',
        'treatment':      'Здоровий спосіб життя. Фізична активність 150 хв/тиж. Контроль через рік.',
        'visit_type':     'профілактичний',
    },
    {
        'complaints':     'Задишка при помірному фізичному навантаженні, сухий кашель',
        'anamnesis':      "Бронхіальна астма 10 років. Напади частішають у весняний сезон.",
        'objective_data': 'SpO2 96%. Дихання жорстке, поодинокі сухі хрипи. ЧД 18/хв.',
        'treatment':      'Сальбутамол 100 мкг за потребою. Направлення до пульмонолога.',
        'visit_type':     'повторний',
    },
    {
        'complaints':     'Підвищена температура 38.2°C, біль у горлі, кашель',
        'anamnesis':      "Захворів 2 дні тому. Контакт із хворим у сім\'ї.",
        'objective_data': 'Т 38.2°C. Зів яскраво гіперемований, нальоти на мигдаликах. ЧСС 96.',
        'treatment':      'Кларитроміцин 500мг 2р/д 7 днів. Постільний режим 3 дні.',
        'visit_type':     'первинний',
    },
    {
        'complaints':     'Різі при сечовипусканні, часте сечовипускання, субфебрилітет',
        'anamnesis':      "Скарги 2 дні. Переохолодження. Аналіз сечі не здавала.",
        'objective_data': 'Т 37.3°C. Симптом Пастернацького негативний з обох боків.',
        'treatment':      'Амоксицилін 500мг 3р/д 7 днів. Рясне пиття. ЗАС через 10 днів.',
        'visit_type':     'первинний',
    },
    {
        'complaints':     'Висипання на шкірі передпліч та тулуба, свербіж',
        'anamnesis':      "Висип з\'явився після контакту з побутовою хімією.",
        'objective_data': 'Еритематозні папули на шкірі передпліч. Регіонарні лімфовузли не збільшені.',
        'treatment':      'Виключити алерген. Лоратадин 10мг 1р/д 7 днів. Дерматолог за потреби.',
        'visit_type':     'первинний',
    },
]


def _random_date(start: date, end: date) -> date:
    delta = (end - start).days
    return start + timedelta(days=random.randint(0, max(delta, 0)))


def _random_ipn() -> str:
    """Генерує тестовий ІПН з префіксом 99 (не може бути реальним)."""
    return '99' + ''.join(str(random.randint(0, 9)) for _ in range(8))


def seed(db: DatabaseManager, force: bool = False) -> None:
    """
    Наповнює БД 20 реалістичними пацієнтами з візитами, діагнозами та рецептами.
    Реалізує M:N зв'язок visits ↔ icd10_codes через таблицю diagnoses.
    """
    conn = db.get_connection()

    # Перевіряємо чи вже є тестові дані
    existing = conn.execute(
        "SELECT COUNT(*) FROM patients WHERE ipn LIKE '99%'"
    ).fetchone()[0]

    if existing >= 15 and not force:
        print(f"  Вже є {existing} тестових пацієнтів. Пропускаємо (--force для перезаписування).")
        return

    # Отримуємо довідники з БД
    doctors  = db.get_all_doctors()
    meds     = db.get_all_medications()
    services = db.get_all_services()
    icd10    = db.get_all_icd10()
    icpc2    = db.get_all_icpc2()

    if not doctors:
        print("ПОМИЛКА: Спочатку запустіть main.py для ініціалізації БД!")
        return

    med_ids  = [m['id'] for m in meds]
    svc_list = services[:4] if services else []  # перші 4 послуги для рахунків
    icd_ids  = [c['id'] for c in icd10]
    icpc_ids = [c['id'] for c in icpc2]
    med_map  = {m['id']: m for m in meds}

    today        = date.today()
    start_period = date(today.year - 1, 1, 1)

    cnt = {'patients': 0, 'visits': 0, 'diagnoses': 0,
           'prescriptions': 0, 'billing': 0}

    random.seed(42)  # Фіксований seed для відтворюваності

    for i, p_row in enumerate(PATIENTS_DATA):
        (ln, fn, mn, dob, gender, phone, address, blood, allergies, chronic) = p_row

        ipn = _random_ipn()
        emk = db.generate_emk_number()

        pid = db.add_patient({
            'ipn':              ipn,
            'emk_number':       emk,
            'last_name':        ln,
            'first_name':       fn,
            'middle_name':      mn,
            'date_of_birth':    dob,
            'gender':           gender,
            'address':          address,
            'phone':            phone,
            'email':            None,
            'blood_type':       blood,
            'allergies':        allergies,
            'chronic_diseases': chronic,
            'is_anonymous':     0,
            'family_doctor_id': doctors[i % len(doctors)]['id'],
        })
        db.add_consent(pid, 'персональні дані', 1)
        cnt['patients'] += 1

        # Кожен пацієнт отримує 2–5 консультацій
        num_visits = random.randint(2, 5)

        for v_idx in range(num_visits):
            v_date   = _random_date(start_period, today)
            doctor   = random.choice(doctors)
            scenario = VISIT_SCENARIOS[v_idx % len(VISIT_SCENARIOS)]

            visit_dt = datetime.combine(
                v_date,
                datetime.min.time().replace(
                    hour=random.randint(8, 17),
                    minute=random.choice([0, 15, 30, 45])
                )
            ).strftime('%Y-%m-%d %H:%M:%S')

            # --- Консультація ---
            vid = db.add_visit({
                'appointment_id': None,
                'patient_id':     pid,
                'doctor_id':      doctor['id'],
                'visit_date':     visit_dt,
                'complaints':     scenario['complaints'],
                'anamnesis':      scenario['anamnesis'],
                'objective_data': scenario['objective_data'],
                'treatment_plan': scenario['treatment'],
                'visit_type':     scenario['visit_type'],
                'notes':          None,
                'icpc2_id':       random.choice(icpc_ids) if icpc_ids else None,
            })
            cnt['visits'] += 1

            # --- Діагнози (M:N: visits ↔ icd10_codes) ---
            # Основний діагноз
            primary_icd = random.choice(icd_ids)
            db.add_diagnosis({
                'visit_id':      vid,
                'icd10_id':      primary_icd,
                'diagnosis_type':'основний',
                'description':   '',
            })
            cnt['diagnoses'] += 1

            # Супутній діагноз (50% візитів)
            if random.random() < 0.5 and len(icd_ids) > 1:
                secondary = random.choice([x for x in icd_ids if x != primary_icd])
                db.add_diagnosis({
                    'visit_id':      vid,
                    'icd10_id':      secondary,
                    'diagnosis_type':'супутній',
                    'description':   '',
                })
                cnt['diagnoses'] += 1

            # --- Рецепт (40% консультацій) ---
            if random.random() < 0.4 and med_ids:
                med_id  = random.choice(med_ids)
                med_obj = med_map.get(med_id, {})
                valid_d = (v_date + timedelta(days=30)).strftime('%Y-%m-%d')

                db.add_prescription({
                    'visit_id':             vid,
                    'patient_id':           pid,
                    'doctor_id':            doctor['id'],
                    'medication_id':        med_id,
                    'dosage':               med_obj.get('dosage', '1 таблетка'),
                    'frequency':            random.choice(['1 раз на добу', '2 рази на добу', '3 рази на добу']),
                    'duration_days':        random.choice([5, 7, 10, 14, 30]),
                    'instructions':         'Приймати після їжі',
                    'is_eprescription':     1,
                    'is_available_program': int(med_obj.get('is_available_program', 0)),
                    'prescription_number':  _generate_prescription_number(),
                    'valid_until':          valid_d,
                })
                cnt['prescriptions'] += 1

            # --- Запис до лікаря (60% консультацій) ---
            if random.random() < 0.6:
                sched = datetime.combine(
                    v_date,
                    datetime.min.time().replace(hour=random.randint(8, 16))
                ).strftime('%Y-%m-%d %H:%M:%S')
                conn.execute("""
                    INSERT OR IGNORE INTO appointments
                        (patient_id, doctor_id, scheduled_at, duration_minutes,
                         visit_reason, status, created_by)
                    VALUES (?, ?, ?, 30, ?, 'завершено', 1)
                """, (pid, doctor['id'], sched, scenario['complaints'][:50]))

            # --- Фінансовий запис (50% консультацій) ---
            if random.random() < 0.5 and svc_list:
                svc = random.choice(svc_list)
                pay = random.choice(['НСЗУ', 'НСЗУ', 'готівка'])
                conn.execute("""
                    INSERT INTO billing
                        (visit_id, service_id, amount, is_paid, payment_type)
                    VALUES (?, ?, ?, 1, ?)
                """, (vid, svc['id'], svc['price'], pay))
                cnt['billing'] += 1

        conn.commit()

    print(f"\n  Пацієнтів додано:       {cnt['patients']}")
    print(f"  Консультацій:           {cnt['visits']}")
    print(f"  Діагнозів МКХ-10 (M:N): {cnt['diagnoses']}")
    print(f"  Рецептів виписано:      {cnt['prescriptions']}")
    print(f"  Фінансових записів:     {cnt['billing']}")


if __name__ == '__main__':
    print("=" * 55)
    print("  Seed: наповнення МІС тестовими даними")
    print("=" * 55)

    force = '--force' in sys.argv

    db = DatabaseManager(DB_PATH)
    db.initialize()
    seed(db, force=force)
    db.close()

    print("\n=== Seed завершено! Запустіть python main.py ===")
