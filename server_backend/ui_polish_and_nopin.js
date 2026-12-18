(function () {
    // 1. Глобальный фикс контраста (убираем белое на белом) и скрытие PIN-заглушек
    const style = document.createElement("style");
    style.textContent = [
        "select, input, textarea { background-color: #1e293b !important; color: #f8fafc !important; border: 1px solid #475569 !important; }",
        "select option { background-color: #0f172a !important; color: #f8fafc !important; }",
        ".modal-backdrop, #pin-gate-modal, [id*='pin-modal'] { display: none !important; pointer-events: none !important; }",
        ".boat-label-chip { font-size: 10px !important; padding: 1px 4px !important; opacity: 0.9; }"
    ].join("\n");
    document.head.appendChild(style);

    // 2. Авто-вход в кабинеты без запроса PIN-кода
    window.checkPinGate = function () { return true; };
    window.requireRolePin = function (role, cb) { if (typeof cb === "function") cb(); return true; };
    localStorage.setItem("parus_auth_pin", "0001");
    localStorage.setItem("parus_role", "chief_judge");

    // 3. Перенос меню Слесарки внутрь рабочей области Слесарки (чтобы не перекрывало Эфир)
    function relocateSlesarkaDrawer() {
        const drawer = document.getElementById("slesarka-smart-drawer");
        const slesarkaBody = document.getElementById("slesarka-content") || document.getElementById("slesarka-modal");
        if (drawer && slesarkaBody && drawer.parentElement !== slesarkaBody) {
            drawer.style.position = "relative";
            drawer.style.bottom = "auto";
            drawer.style.right = "auto";
            drawer.style.width = "100%";
            drawer.style.boxSizing = "border-box";
            drawer.style.marginBottom = "12px";
            slesarkaBody.prepend(drawer);
        }
        // Снимаем случайное затемнение экрана, если открыт кабинет
        document.querySelectorAll(".overlay, .modal-overlay").forEach(function (el) {
            if (el.innerText && el.innerText.indexOf("PIN") !== -1) {
                el.style.display = "none";
            }
        });
    }

    setInterval(relocateSlesarkaDrawer, 800);
})();