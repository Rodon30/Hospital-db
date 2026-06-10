# reports/pdf_generator.py
# Генерація PDF-документів: електронний рецепт та звіт для НСЗУ

import os
from datetime import datetime
from typing import Dict, List

# Реєстрація шрифту з підтримкою кирилиці
try:
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    _FONT_PATHS = [
        'C:/Windows/Fonts/arial.ttf',
        'C:/Windows/Fonts/ARIAL.TTF',
        '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf',
        '/System/Library/Fonts/Helvetica.ttc',
    ]
    _BOLD_PATHS = [
        'C:/Windows/Fonts/arialbd.ttf',
        'C:/Windows/Fonts/ARIALBD.TTF',
        '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf',
    ]

    FONT_REGISTERED = False
    FONT_NAME  = 'Helvetica'
    FONT_BOLD  = 'Helvetica-Bold'

    for _p in _FONT_PATHS:
        if os.path.exists(_p):
            pdfmetrics.registerFont(TTFont('ArialUA', _p))
            FONT_NAME = 'ArialUA'
            FONT_REGISTERED = True
            break

    for _p in _BOLD_PATHS:
        if os.path.exists(_p):
            pdfmetrics.registerFont(TTFont('ArialUA-Bold', _p))
            FONT_BOLD = 'ArialUA-Bold'
            break

    REPORTLAB_AVAILABLE = True

except ImportError:
    REPORTLAB_AVAILABLE = False
    FONT_NAME = 'Helvetica'
    FONT_BOLD = 'Helvetica-Bold'

try:
    import qrcode as _qrcode
    import io as _io_qr
    QRCODE_AVAILABLE = True
except ImportError:
    QRCODE_AVAILABLE = False


def _fmt_date(s: str) -> str:
    if not s:
        return '—'
    try:
        return datetime.strptime(s[:10], '%Y-%m-%d').strftime('%d.%m.%Y')
    except Exception:
        return s


def _make_qr_image(text: str, size_cm: float = 2.5):
    """Генерує QR-код як BytesIO (PNG). RLImage приймає BytesIO безпосередньо."""
    if not QRCODE_AVAILABLE or not REPORTLAB_AVAILABLE:
        return None
    try:
        qr = _qrcode.QRCode(error_correction=_qrcode.constants.ERROR_CORRECT_M,
                            box_size=4, border=2)
        qr.add_data(text)
        qr.make(fit=True)
        img = qr.make_image(fill_color='black', back_color='white')
        buf = _io_qr.BytesIO()
        img.save(buf, format='PNG')
        buf.seek(0)
        return buf
    except Exception:
        return None


def generate_prescription_pdf(data: Dict, output_path: str) -> bool:
    """
    Генерує PDF-файл електронного рецепта (ePrescription).
    data — словник з полями prescription + patient + doctor + medication.
    Повертає True при успіху.
    """
    if not REPORTLAB_AVAILABLE:
        return False

    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import cm
    from reportlab.lib import colors
    from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer,
                                    Table, TableStyle, HRFlowable)
    from reportlab.lib.styles import ParagraphStyle

    def style(size=10, bold=False, align='LEFT', color=colors.black):
        return ParagraphStyle(
            name='s',
            fontName=FONT_BOLD if bold else FONT_NAME,
            fontSize=size,
            leading=size * 1.4,
            alignment={'LEFT': 0, 'CENTER': 1, 'RIGHT': 2}[align],
            textColor=color,
        )

    doc = SimpleDocTemplate(
        output_path, pagesize=A4,
        leftMargin=2*cm, rightMargin=2*cm,
        topMargin=2*cm, bottomMargin=2*cm,
    )

    story = []

    # Заголовок (з QR-кодом праворуч, якщо доступний qrcode)
    qr_data = (
        f"RP:{data.get('prescription_number','')}"
        f"\nIPN:{data.get('patient_ipn','')}"
        f"\nDR:{data.get('license_number','')}"
        f"\nDT:{data.get('created_at','')[:10]}"
    )
    qr_img = _make_qr_image(qr_data)

    if qr_img and QRCODE_AVAILABLE:
        from reportlab.platypus import Image as RLImage
        title_para = Paragraph(
            "ЕЛЕКТРОННИЙ РЕЦЕПТ (ePrescription)",
            style(14, bold=True, align='LEFT')
        )
        num_para = Paragraph(
            f"Рецепт № <b>{data.get('prescription_number','—')}</b>",
            style(11, color=colors.HexColor('#1a5276')),
        )
        qr_cell = RLImage(qr_img, width=2.5*cm, height=2.5*cm)
        header_tbl = Table(
            [[title_para, qr_cell], [num_para, '']],
            colWidths=[14*cm, 2.5*cm],
        )
        header_tbl.setStyle(TableStyle([
            ('SPAN',          (1, 0), (1, 1)),
            ('VALIGN',        (0, 0), (-1, -1), 'MIDDLE'),
            ('ALIGN',         (1, 0), (1, 1), 'RIGHT'),
            ('LEFTPADDING',   (0, 0), (-1, -1), 0),
            ('RIGHTPADDING',  (0, 0), (-1, -1), 0),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ]))
        story.append(header_tbl)
    else:
        story.append(Paragraph("ЕЛЕКТРОННИЙ РЕЦЕПТ (ePrescription)", style(14, bold=True, align='CENTER')))
        story.append(Paragraph(
            f"Рецепт № <b>{data.get('prescription_number','—')}</b>",
            style(11, align='CENTER', color=colors.HexColor('#1a5276')),
        ))

    story.append(HRFlowable(width='100%', thickness=1, color=colors.HexColor('#1a5276')))
    story.append(Spacer(1, 0.3*cm))

    # Дати
    created = _fmt_date(data.get('created_at', ''))
    valid   = _fmt_date(data.get('valid_until', ''))
    story.append(Paragraph(
        f"Дата виписки: <b>{created}</b> &nbsp;&nbsp;&nbsp; Дійсний до: <b>{valid}</b>",
        style(10),
    ))
    story.append(Spacer(1, 0.4*cm))

    # Пацієнт
    story.append(Paragraph("ІНФОРМАЦІЯ ПРО ПАЦІЄНТА", style(10, bold=True,
                                                              color=colors.HexColor('#1a5276'))))
    patient_data = [
        ['ПІБ:',           data.get('patient_name', '—')],
        ['ІПН/РНОКПП:',   data.get('patient_ipn', '—')],
        ['Дата народження:', _fmt_date(data.get('date_of_birth', ''))],
    ]
    pt = Table(patient_data, colWidths=[4.5*cm, 12*cm])
    pt.setStyle(TableStyle([
        ('FONTNAME',  (0,0), (-1,-1), FONT_NAME),
        ('FONTNAME',  (0,0), (0,-1),  FONT_BOLD),
        ('FONTSIZE',  (0,0), (-1,-1), 10),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
    ]))
    story.append(pt)
    story.append(Spacer(1, 0.4*cm))

    # Призначення
    story.append(Paragraph("ПРИЗНАЧЕННЯ", style(10, bold=True,
                                                 color=colors.HexColor('#1a5276'))))
    med_name = data.get('medication_name', '—')
    med_form = data.get('form', '')
    med_dosage = data.get('med_dosage', '')
    rx_data = [
        ['Препарат:',    f"{med_name}  {med_form}  {med_dosage}".strip()],
        ['Дозування:',   data.get('dosage', '—')],
        ['Частота:',     data.get('frequency', '—')],
        ['Тривалість:',  f"{data.get('duration_days','—')} днів"],
        ['Інструкції:',  data.get('instructions', '—') or '—'],
        ['Програма «Доступні ліки»:',
         'ТАК' if data.get('is_available_program') else 'НІ'],
    ]
    rt = Table(rx_data, colWidths=[5*cm, 11.5*cm])
    rt.setStyle(TableStyle([
        ('FONTNAME', (0,0), (-1,-1), FONT_NAME),
        ('FONTNAME', (0,0), (0,-1),  FONT_BOLD),
        ('FONTSIZE', (0,0), (-1,-1), 10),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#eaf2fb')),
    ]))
    story.append(rt)
    story.append(Spacer(1, 0.5*cm))

    # Лікар
    story.append(Paragraph("ЛІКАР", style(10, bold=True,
                                          color=colors.HexColor('#1a5276'))))
    dr_data = [
        ['ПІБ:',          data.get('doctor_name', '—')],
        ['Спеціальність:', data.get('specialty', '—')],
        ['Ліцензія:',     data.get('license_number', '—')],
    ]
    dt = Table(dr_data, colWidths=[4.5*cm, 12*cm])
    dt.setStyle(TableStyle([
        ('FONTNAME', (0,0), (-1,-1), FONT_NAME),
        ('FONTNAME', (0,0), (0,-1),  FONT_BOLD),
        ('FONTSIZE', (0,0), (-1,-1), 10),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
    ]))
    story.append(dt)
    story.append(Spacer(1, 1.5*cm))

    # Підпис
    story.append(HRFlowable(width='50%', thickness=0.5, color=colors.grey))
    story.append(Paragraph("Підпис лікаря", style(9, color=colors.grey)))
    story.append(Spacer(1, 0.5*cm))
    story.append(Paragraph(
        "Цей документ є електронним рецептом згідно з Наказом МОЗ України № 587",
        style(8, color=colors.grey, align='CENTER'),
    ))

    doc.build(story)
    return True


def generate_nszu_report_pdf(report_data: Dict, output_path: str,
                              facility_name: str = "Медичний кабінет") -> bool:
    """Генерує PDF-звіт для НСЗУ (статистичний звіт за період)."""
    if not REPORTLAB_AVAILABLE:
        return False

    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import cm
    from reportlab.lib import colors
    from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer,
                                    Table, TableStyle, HRFlowable)
    from reportlab.lib.styles import ParagraphStyle

    def s(size=10, bold=False, align='LEFT'):
        return ParagraphStyle(
            name='x',
            fontName=FONT_BOLD if bold else FONT_NAME,
            fontSize=size, leading=size*1.4,
            alignment={'LEFT':0,'CENTER':1,'RIGHT':2}[align],
        )

    doc = SimpleDocTemplate(
        output_path, pagesize=A4,
        leftMargin=2*cm, rightMargin=2*cm,
        topMargin=2*cm, bottomMargin=2*cm,
    )
    story = []

    period = report_data.get('period', {})
    start  = _fmt_date(period.get('start', ''))
    end    = _fmt_date(period.get('end', ''))

    story.append(Paragraph("ЗВІТ ДЛЯ НСЗУ", s(14, bold=True, align='CENTER')))
    story.append(Paragraph(
        f"Медичний заклад: <b>{facility_name}</b>", s(11, align='CENTER')))
    story.append(Paragraph(
        f"Звітний період: <b>{start} — {end}</b>", s(11, align='CENTER')))
    story.append(HRFlowable(width='100%', thickness=1,
                             color=colors.HexColor('#1a5276')))
    story.append(Spacer(1, 0.4*cm))

    # --- Консультації ---
    v = report_data.get('visits', {})
    story.append(Paragraph("1. ЗАГАЛЬНА СТАТИСТИКА КОНСУЛЬТАЦІЙ", s(11, bold=True)))
    stats_data = [
        ['Показник', 'Кількість'],
        ['Усього консультацій',    str(v.get('total_visits', 0) or 0)],
        ['Первинних',              str(v.get('primary_visits', 0) or 0)],
        ['Повторних',              str(v.get('repeat_visits', 0) or 0)],
        ['Профілактичних',         str(v.get('prev_visits', 0) or 0)],
    ]
    _add_table(story, stats_data, [11*cm, 5.5*cm])

    story.append(Spacer(1, 0.4*cm))

    # --- Фінанси ---
    b = report_data.get('billing', {})
    story.append(Paragraph("2. ФІНАНСОВІ ПОКАЗНИКИ", s(11, bold=True)))
    fin_data = [
        ['Показник', 'Сума (грн)'],
        ['Загальна сума',   f"{b.get('total_amount', 0) or 0:.2f}"],
        ['Фінансування НСЗУ', f"{b.get('nszu_amount', 0) or 0:.2f}"],
        ['Готівкові платежі', f"{b.get('cash_amount', 0) or 0:.2f}"],
    ]
    _add_table(story, fin_data, [11*cm, 5.5*cm])

    story.append(Spacer(1, 0.4*cm))

    # --- Діагнози ---
    story.append(Paragraph("3. ТОП-10 ДІАГНОЗІВ (МКХ-10)", s(11, bold=True)))
    diag_list = report_data.get('top_diagnoses', [])
    if diag_list:
        diag_data = [['Код МКХ-10', 'Назва', 'Кількість']]
        for d in diag_list:
            diag_data.append([
                d.get('code', ''),
                d.get('description_ua', '')[:50],
                str(d.get('cnt', 0)),
            ])
        _add_table(story, diag_data, [3*cm, 12*cm, 2.5*cm])
    else:
        story.append(Paragraph("Дані відсутні за вибраний період.", s(10)))

    story.append(Spacer(1, 0.4*cm))

    # --- Рецепти ---
    rx = report_data.get('prescriptions', {})
    story.append(Paragraph("4. РЕЦЕПТИ (ePrescription)", s(11, bold=True)))
    rx_data = [
        ['Показник', 'Кількість'],
        ['Всього рецептів',              str(rx.get('total_rx', 0) or 0)],
        ['Програма «Доступні ліки»',    str(rx.get('avail_meds', 0) or 0)],
    ]
    _add_table(story, rx_data, [11*cm, 5.5*cm])

    story.append(Spacer(1, 1*cm))
    story.append(Paragraph(
        f"Звіт сформовано: {datetime.now().strftime('%d.%m.%Y %H:%M')}",
        s(9, align='RIGHT'),
    ))

    doc.build(story)
    return True


def _add_table(story, data: List[List], col_widths: List):
    """Допоміжна функція для додавання стилізованої таблиці."""
    from reportlab.platypus import Table, TableStyle
    from reportlab.lib import colors

    t = Table(data, colWidths=col_widths)
    t.setStyle(TableStyle([
        ('BACKGROUND',    (0, 0), (-1, 0), colors.HexColor('#1a5276')),
        ('TEXTCOLOR',     (0, 0), (-1, 0), colors.white),
        ('FONTNAME',      (0, 0), (-1, 0), FONT_BOLD),
        ('FONTNAME',      (0, 1), (-1,-1), FONT_NAME),
        ('FONTSIZE',      (0, 0), (-1,-1), 9),
        ('ALIGN',         (0, 0), (-1,-1), 'LEFT'),
        ('GRID',          (0, 0), (-1,-1), 0.5, colors.HexColor('#aab7b8')),
        ('ROWBACKGROUNDS',(0, 1), (-1,-1),
         [colors.white, colors.HexColor('#eaf2fb')]),
        ('BOTTOMPADDING', (0, 0), (-1,-1), 4),
        ('TOPPADDING',    (0, 0), (-1,-1), 4),
    ]))
    story.append(t)
