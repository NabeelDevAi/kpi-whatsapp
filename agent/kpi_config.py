"""KPI list definitions and phone number mapping (SRS §2.3, §2.4, FR-008).

Imported by Django settings. Items with type HEADER are display-only category
labels and are never collected; only type KPI items enter the pending list.
"""

HEADER = "HEADER"
KPI = "KPI"

KPI_LISTS = {
    "LIST_1": {
        "name": "KPI List 1 — Fajr / Weekly Activities",
        "items": [
            {"id": "hdr_fajr", "type": HEADER,
             "name_ur": "فجر کے لئے جگائیں", "name_en": "Fajr Wake-up"},
            {"id": "fajr_subcircles", "type": KPI, "category": "hdr_fajr",
             "name_ur": "ذیلی حلقوں/مقامات کی تعداد",
             "name_en": "Number of sub-circles/locations"},
            {"id": "fajr_participants", "type": KPI, "category": "hdr_fajr",
             "name_ur": "کل شرکاء کی تعداد",
             "name_en": "Total participants"},

            {"id": "hdr_tafseer", "type": HEADER,
             "name_ur": "تفسیر سننے/سنانے کا حلقہ", "name_en": "Tafseer Circle"},
            {"id": "tafseer_subcircles", "type": KPI, "category": "hdr_tafseer",
             "name_ur": "ذیلی حلقوں/مقامات کی تعداد",
             "name_en": "Number of sub-circles/locations"},

            {"id": "hdr_dars", "type": HEADER,
             "name_ur": "درس", "name_en": "Dars"},
            {"id": "dars_mosques", "type": KPI, "category": "hdr_dars",
             "name_ur": "مساجد کی تعداد", "name_en": "Number of mosques"},
            {"id": "dars_near_mosques", "type": KPI, "category": "hdr_dars",
             "name_ur": "مساجد کے قریب تعداد", "name_en": "Number near mosques"},
            {"id": "dars_home", "type": KPI, "category": "hdr_dars",
             "name_ur": "گھر درس کی تعداد", "name_en": "Home dars count"},
            {"id": "dars_chowk", "type": KPI, "category": "hdr_dars",
             "name_ur": "چوک/علاقہ درس کی تعداد", "name_en": "Chowk/area dars count"},

            {"id": "hdr_risala", "type": HEADER,
             "name_ur": "ہفتہ وار رسالہ", "name_en": "Weekly Risala"},
            {"id": "risala_study_count", "type": KPI, "category": "hdr_risala",
             "name_ur": "مطالعہ کی تعداد (پڑھا/سنا)",
             "name_en": "Study count (read/heard)"},
        ],
    },
    "LIST_2": {
        "name": "KPI List 2 — Madaris & Educational Stats",
        "items": [
            {"id": "hdr_basic", "type": HEADER,
             "name_ur": "بنیادی معلومات (تعداد)",
             "name_en": "Basic Information (Count)"},
            {"id": "madaris_boys", "type": KPI, "category": "hdr_basic",
             "name_ur": "مدارس (بوائز)", "name_en": "Madaris Boys"},
            {"id": "madaris_short_time", "type": KPI, "category": "hdr_basic",
             "name_ur": "مدارس شارٹ ٹائم", "name_en": "Madaris Short Time"},
            {"id": "madaris_total", "type": KPI, "category": "hdr_basic",
             "name_ur": "کل مدارس کی تعداد", "name_en": "Total Madaris count"},
            {"id": "hifz_classes", "type": KPI, "category": "hdr_basic",
             "name_ur": "حفظ کلاسز", "name_en": "Hifz Classes"},
            {"id": "short_time_classes", "type": KPI, "category": "hdr_basic",
             "name_ur": "شارٹ ٹائم کلاسز", "name_en": "Short Time Classes"},
            {"id": "nazra_classes", "type": KPI, "category": "hdr_basic",
             "name_ur": "ناظرہ کلاسز", "name_en": "Nazra Classes"},
            {"id": "classes_total", "type": KPI, "category": "hdr_basic",
             "name_ur": "کل کلاسز کی تعداد", "name_en": "Total Classes count"},
            {"id": "hifz_students_ft", "type": KPI, "category": "hdr_basic",
             "name_ur": "طلبہ حفظ (فل ٹائم)", "name_en": "Hifz students (full time)"},
            {"id": "nazra_students_ft", "type": KPI, "category": "hdr_basic",
             "name_ur": "طلبہ ناظرہ (فل ٹائم)", "name_en": "Nazra students (full time)"},
            {"id": "hifz_students_st", "type": KPI, "category": "hdr_basic",
             "name_ur": "طلبہ حفظ (شارٹ ٹائم)", "name_en": "Hifz students (short time)"},
            {"id": "nazra_students_st", "type": KPI, "category": "hdr_basic",
             "name_ur": "طلبہ ناظرہ (شارٹ ٹائم)", "name_en": "Nazra students (short time)"},
            {"id": "students_total", "type": KPI, "category": "hdr_basic",
             "name_ur": "کل طلبہ کی تعداد", "name_en": "Total students count"},
            {"id": "mudarriseen_boys", "type": KPI, "category": "hdr_basic",
             "name_ur": "مدرسین (بوائز)", "name_en": "Mudarriseen Boys"},
            {"id": "mudarriseen_short_time", "type": KPI, "category": "hdr_basic",
             "name_ur": "مدرسین شارٹ ٹائم", "name_en": "Mudarriseen Short Time"},
            {"id": "nazmeen", "type": KPI, "category": "hdr_basic",
             "name_ur": "ناظمین", "name_en": "Nazmeen"},
            {"id": "muftisheen", "type": KPI, "category": "hdr_basic",
             "name_ur": "مفتشین", "name_en": "Muftisheen"},
            {"id": "division_incharges", "type": KPI, "category": "hdr_basic",
             "name_ur": "ڈویژن ذمہ داران", "name_en": "Division in-charges"},
            {"id": "district_incharges", "type": KPI, "category": "hdr_basic",
             "name_ur": "ضلع/میٹروپولیٹن ذمہ داران",
             "name_en": "District/Metropolitan in-charges"},
            {"id": "other_staff", "type": KPI, "category": "hdr_basic",
             "name_ur": "دیگر مدنی عملہ", "name_en": "Other Madani staff"},
            {"id": "staff_total", "type": KPI, "category": "hdr_basic",
             "name_ur": "کل مدنی عملہ کی تعداد", "name_en": "Total Madani staff count"},
            {"id": "nazra_completions", "type": KPI, "category": "hdr_basic",
             "name_ur": "کل ناظرہ تکمیل (آغاز سے اب تک)",
             "name_en": "Total Nazra completions (since start)"},
            {"id": "hifz_completions", "type": KPI, "category": "hdr_basic",
             "name_ur": "کل حفظ تکمیل (آغاز سے اب تک)",
             "name_en": "Total Hifz completions (since start)"},
            {"id": "completions_total", "type": KPI, "category": "hdr_basic",
             "name_ur": "کل تکمیل (ناظرہ + حفظ)",
             "name_en": "Total completions (Nazra + Hifz)"},
        ],
    },
}

PHONE_KPI_MAPPING = {
    "+923001111111": "LIST_1",
    "+923002222222": "LIST_2",
}


def get_kpi_list_for_phone(phone_number):
    """Return (kpi_list_id, kpi_list_dict) for a phone number, or (None, None)."""
    list_id = PHONE_KPI_MAPPING.get(phone_number)
    if list_id is None:
        return None, None
    return list_id, KPI_LISTS[list_id]


def kpi_items(kpi_list):
    """Only the collectible KPI items (FR-008: headers excluded)."""
    return [i for i in kpi_list["items"] if i["type"] == KPI]


def kpi_ids(kpi_list):
    """Ordered list of collectible KPI ids."""
    return [i["id"] for i in kpi_items(kpi_list)]


def kpi_by_id(kpi_list, kpi_id):
    for item in kpi_list["items"]:
        if item["id"] == kpi_id:
            return item
    return None
