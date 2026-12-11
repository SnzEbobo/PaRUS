with open("app.js", "r", encoding="utf-8") as f:
    js = f.read()

# Исправляем неэкранированные переносы строк внутри join("\n") в таблице пересадок
js = js.replace('.join("\n")', '.join(String.fromCharCode(10))')
js = js.replace('alert("ТАБЛИЦА ПЕРЕСАДОК (6 гонок):\n\n"', 'alert("ТАБЛИЦА ПЕРЕСАДОК (6 гонок):" + String.fromCharCode(10) +')

with open("app.js", "w", encoding="utf-8") as f:
    f.write(js)

print("APP_JS_LINE_953_FIXED")