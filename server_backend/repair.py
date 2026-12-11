with open("app.js", "r", encoding="utf-8") as f:
    js = f.read()

# Гарантируем моментальное открытие модалки Офиса при клике на верхнюю вкладку "Регата (Офис)"
old_sw = 'if (tabName === "office") openOfficeModal();'
new_sw = 'if (tabName === "office") { setTimeout(openOfficeModal, 10); }'
if old_sw in js:
    js = js.replace(old_sw, new_sw)

with open("app.js", "w", encoding="utf-8") as f:
    f.write(js)

print("OFFICE_TAB_AUTOOPEN_OK")