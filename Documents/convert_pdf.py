import pdfplumber
import json
import re

pdf_path = "calendar.pdf"  # Укажите имя вашего PDF-файла
output_path = "Calendar.json"

events = []

with pdfplumber.open(pdf_path) as pdf:
    for page in pdf.pages:
        tables = page.extract_tables()
        for table in tables:
            for row in table:
                # Пропускаем пустые строки и шапку таблицы
                if not row or not row[0] or "Номер" in str(row[0]) or "заявки" in str(row[0]):
                    continue
                
                # Очищаем переносы строк (\n) внутри ячеек
                clean_row = [re.sub(r'\s+', ' ', str(cell)).strip() if cell else "" for cell in row]
                
                # Проверяем, что в строке достаточно столбцов (в таблице ВФПС их 15)
                if len(clean_row) >= 15:
                    event = {
                        "application_number": clean_row[0],
                        "name": clean_row[1],
                        "classes": clean_row[2],
                        "start_date": clean_row[3],
                        "end_date": clean_row[4],
                        "location": clean_row[5],
                        "status_event": clean_row[6],
                        "ekp_inclusion": clean_row[7],
                        "application_status": clean_row[8],
                        "federal_district": clean_row[9],
                        "organizer": clean_row[10],
                        "id": clean_row[11],
                        "age_category": clean_row[12],
                        "email": clean_row[13],
                        "phone": clean_row[14]
                    }
                    events.append(event)

result = {
    "document_title": "План-календарь ВФПС, версия 3, утвержденный 21.10.2025",
    "total_events": len(events),
    "events": events
}

# ensure_ascii=False сохраняет кириллицу, json.dump автоматически экранирует все кавычки
with open(output_path, "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

print(f"Успешно сконвертировано событий: {len(events)}. Сохранено в {output_path}")
