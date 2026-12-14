"""Render clinical records and legacy generated notes for the doctor workspace."""
import json
import re
from datetime import datetime, timedelta, timezone

LABELS = {
    "age": "Tuổi", "sex": "Giới tính", "pregnancy_status": "Tình trạng thai kỳ",
    "conditions": "Bệnh nền", "surgical_history": "Tiền sử phẫu thuật",
    "current_medications": "Thuốc đang dùng", "allergies": "Dị ứng", "family_history": "Tiền sử gia đình",
    "chief_complaint": "Triệu chứng chính", "onset": "Thời điểm khởi phát",
    "duration": "Thời gian kéo dài", "episode_duration": "Thời lượng mỗi đợt", "frequency": "Tần suất",
    "course": "Diễn tiến", "location": "Vị trí", "character": "Tính chất", "severity": "Mức độ",
    "associated_symptoms": "Triệu chứng kèm theo", "aggravating_factors": "Yếu tố làm nặng",
    "relieving_factors": "Yếu tố làm giảm", "onset_pattern": "Kiểu khởi phát",
    "vitals": "Sinh hiệu", "temperature": "Nhiệt độ", "lab_results": "Kết quả xét nghiệm",
    "imaging": "Chẩn đoán hình ảnh", "other": "Thông tin bổ sung",
    "value": "Giá trị", "unit": "Đơn vị", "name": "Tên", "result": "Kết quả",
    "summary": "Tóm tắt", "conclusion": "Nhận định", "instructions": "Hướng dẫn", "follow_up": "Theo dõi",
}
INPUT_STATUS = {"MISSING": "Chưa ghi nhận", "UNKNOWN": "Người bệnh chưa rõ",
                "DECLINED": "Người bệnh chưa muốn cung cấp", "UNAVAILABLE": "Chưa có dữ liệu",
                "PENDING": "Chưa xác nhận"}
LEGACY_FIELD = re.compile(
    r"(?P<name>Diễn biến đã lưu|Bàn giao đã được bác sĩ xác nhận|"
    r"(?:patient_info|medical_history|clinical_data)\.\w+):\s*(?=[{\[])",
)
HANDOFF_FIELDS = ("summary", "conclusion", "instructions", "follow_up")
LEGACY_LABEL = re.compile(r"\b(?:(?:patient_info|medical_history|clinical_data)\.\w+|"
    r"onset|duration|episode_duration|frequency|course|location|character|severity|associated_symptoms|"
    r"aggravating_factors|relieving_factors)(?=:)")
LEGACY_DOCTOR_ENTRY = re.compile(r"\bBác sĩ \(tin [^,()\r\n]+, (?P<time>\d{4}-\d{2}-\d{2}T[^)\s]+)\):")
LEGACY_LINE_BREAK = re.compile(
    r"(?<=[.!?])[ \t]+(?=(?:" + "|".join(map(re.escape, LABELS.values())) + r"):|Ghi nhận của bác sĩ lúc )"
)
VN = timezone(timedelta(hours=7))


def clinical_label(field):
    key = field.rsplit(".", 1)[-1]
    return LABELS.get(key, key.replace("_", " "))


def clinical_value(value):
    if value is None:
        return "chưa ghi nhận"
    if isinstance(value, bool):
        return "có" if value else "không"
    if isinstance(value, dict):
        if set(value) == {"value", "unit"}:
            return f"{clinical_value(value['value'])} {clinical_value(value['unit'])}"
        return ", ".join(f"{clinical_label(key)}: {clinical_value(item)}" for key, item in value.items())
    if isinstance(value, list):
        return ", ".join(map(clinical_value, value))
    return str(value)


def local_datetime(value):
    return value.astimezone(VN).strftime("%H:%M ngày %d/%m/%Y")


def describe_change(event):
    label = clinical_label(event.get("key") or event["field"])
    action = "Hiệu chỉnh" if event.get("type") == "CORRECTION" else "Cập nhật"
    text = f"{action} {label.lower()} từ {clinical_value(event.get('old_value'))} thành {clinical_value(event.get('new_value'))}"
    timestamp = event.get("time")
    return f"{text} ({local_datetime(datetime.fromisoformat(timestamp))})" if timestamp else text


def format_doctor_note(text):
    """Convert known legacy generated structures. Leave free text in the author's words."""
    if not text:
        return text
    decoder = json.JSONDecoder()
    clean = []
    end = 0
    for match in LEGACY_FIELD.finditer(text):
        if match.start() < end:
            continue
        try:
            item, length = decoder.raw_decode(text[match.end():])
            name = match["name"]
            if name == "Diễn biến đã lưu":
                replacement = describe_change(item)
            elif name == "Bàn giao đã được bác sĩ xác nhận":
                replacement = "Bàn giao trước đó\n" + "\n".join(
                    f"{clinical_label(key)}: {format_doctor_note(item[key])}" for key in HANDOFF_FIELDS if item.get(key))
            else:
                replacement = f"{clinical_label(name)}: {clinical_value(item)}"
        except (ValueError, TypeError, AttributeError, KeyError):
            continue
        clean.extend((text[end:match.start()], replacement))
        end = match.end() + length
    clean.append(text[end:])
    formatted = LEGACY_LABEL.sub(lambda match: clinical_label(match[0]), "".join(clean))

    def doctor_entry(match):
        try:
            timestamp = datetime.fromisoformat(match["time"])
        except ValueError:
            return "Ghi nhận của bác sĩ:"
        if timestamp.tzinfo is None:
            return "Ghi nhận của bác sĩ:"
        return f"Ghi nhận của bác sĩ lúc {local_datetime(timestamp)}:"

    formatted = LEGACY_DOCTOR_ENTRY.sub(doctor_entry, formatted)
    formatted = formatted.replace("Nhiệt độ: Người bệnh cho biết không có.", "Nhiệt độ: Chưa ghi nhận số đo.")
    if formatted != text or formatted.startswith("Triệu chứng chính:"):
        formatted = LEGACY_LINE_BREAK.sub("\n", formatted)
    return formatted
