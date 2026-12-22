let v5AuthSession = { verified: false, role: "", user: null, activeRegatta: null, calendar: new Array() };

let rulerActive = false, rulerStart = null, rulerLayer = L.layerGroup().addTo(map), lastRightClickMs = 0;



function initRulerByDoubleRightClick() {

    const mapEl = document.getElementById("map");

    if (!mapEl || mapEl.dataset.rulerBound) return;

    mapEl.dataset.rulerBound = "1";

    mapEl.addEventListener("contextmenu", function (e) { e.preventDefault(); });

    mapEl.addEventListener("mousedown", function (e) {

        if (e.button !== 2) return;

        const now = Date.now();

        if (now - lastRightClickMs < 380) {

            lastRightClickMs = 0;

            const rect = mapEl.getBoundingClientRect();

            const pt = map.containerPointToLatLng([e.clientX - rect.left, e.clientY - rect.top]);

            if (!rulerActive) {

                rulerActive = true;

                rulerStart = pt;

                rulerLayer.clearLayers();

                L.circleMarker(rulerStart, { radius: 5, color: "#facc15", fillColor: "#facc15", fillOpacity: 1 }).addTo(rulerLayer);

            } else {

                rulerActive = false;

                rulerStart = null;

                rulerLayer.clearLayers();

            }

        } else {

            lastRightClickMs = now;

        }

    });

    map.on("mousemove", function (ev) {

        if (!rulerActive || !rulerStart) return;

        rulerLayer.clearLayers();

        const p2 = ev.latlng;

        L.circleMarker(rulerStart, { radius: 5, color: "#facc15", fillColor: "#facc15", fillOpacity: 1 }).addTo(rulerLayer);

        L.polyline([rulerStart, p2], { color: "#facc15", weight: 2.5, dashArray: "6,6" }).addTo(rulerLayer);

        const distM = haversineM(rulerStart.lat, rulerStart.lng, p2.lat, p2.lng);

        const distTxt = distM >= 1000 ? (distM / 1000).toFixed(2) + " км" : Math.round(distM) + " м";

        const loaTxt = (distM / 2.31).toFixed(1) + " LOA(Опт)";

        L.marker(p2, {

            interactive: false,

            icon: L.divIcon({

                className: "",

                html: `<div style="background:rgba(15,23,42,0.95);border:1px solid #facc15;color:#fde047;padding:2px 7px;border-radius:5px;font-size:11px;font-weight:800;white-space:nowrap;box-shadow:0 2px 8px #000;">📏 ${distTxt} · ${loaTxt}</div>`,

                iconAnchor: [-10, 12]

            })

        }).addTo(rulerLayer);

    });

}



function mountV5TopNav() {

    if (document.getElementById("v5-top-nav")) return;

    const topbar = document.querySelector(".topbar");

    if (!topbar) return;

    const oldTabs = topbar.querySelector(".tabs") || topbar.querySelector(".tab-btn")?.parentElement;

    if (oldTabs) oldTabs.style.display = "none";

    ["btn-stop-regatta", "top-racer-pin", "btn-rotate-pins"].forEach(id => {

        const el = document.getElementById(id);

        if (el && el.parentElement) el.parentElement.style.display = "none";

    });



    const nav = document.createElement("div");

    nav.id = "v5-top-nav";

    nav.style.cssText = "display:flex;align-items:center;gap:6px;background:#111827;padding:4px 8px;border-radius:8px;border:1px solid #1e293b;";

    const items = [

        { id: "efir", label: "📡 ЭФИР", bg: "#16a34a" },

        { id: "regatta", label: "⛵ ТЕКУЩАЯ РЕГАТА", bg: "#0284c7" },

        { id: "office", label: "🏛 ОФИС", bg: "#0284c7" },

        { id: "slesarka", label: "🔧 СЛЕСАРКА", bg: "#d97706" }

    ];

    items.forEach(function (it) {

        const b = document.createElement("button");

        b.id = "v5-nav-" + it.id;

        b.className = "btn btn-sm";

        b.style.background = it.id === "efir" ? it.bg : "#1e293b";

        b.textContent = it.label;

        b.onclick = function () { switchV5MainSection(it.id); };

        nav.appendChild(b);

    });

    const brand = topbar.querySelector(".brand");

    if (brand && brand.nextSibling) topbar.insertBefore(nav, brand.nextSibling);

    else topbar.appendChild(nav);

}



function switchV5MainSection(sec) {

    ["efir", "regatta", "office", "slesarka"].forEach(function (k) {

        const el = document.getElementById("v5-nav-" + k);

        if (el) el.style.background = (k === sec) ? (k === "efir" ? "#16a34a" : (k === "slesarka" ? "#d97706" : "#0284c7")) : "#1e293b";

    });

    const modal = document.getElementById("v5-workspace-modal");

    if (sec === "efir") {

        if (modal) modal.classList.add("hidden");

        switchTab("live");

    } else if (sec === "regatta") {

        if (modal) modal.classList.add("hidden");

        switchTab("course");

    } else if (sec === "office") {

        openV5OfficeAsPanel("judge");

    } else if (sec === "slesarka") {

        openV5SlesarkaModal();

    }

}



function ensureV5StylesAndModal() {

    if (!document.getElementById("v5-dynamic-css")) {

        const st = document.createElement("style");

        st.id = "v5-dynamic-css";

        st.textContent = `

            @keyframes pinBlinkFrame { 0%, 100% { border-color: #facc15; box-shadow: 0 0 8px #facc15; } 50% { border-color: #ffffff; box-shadow: 0 0 2px #fff; } }

            .pin-live-blink { border: 2px dashed #facc15 !important; animation: pinBlinkFrame 0.9s infinite !important; cursor: pointer; }

            .slesarka-mini-efir { position: fixed; right: 16px; bottom: 16px; width: 320px; height: 200px; min-width: 240px; min-height: 150px; resize: both; overflow: hidden; background: #090d16; border: 2px solid #0284c7; border-radius: 10px; z-index: 2600; box-shadow: 0 10px 30px rgba(0,0,0,0.85); display: flex; flex-direction: column; }

        `;

        document.head.appendChild(st);

    }

    if (!document.getElementById("v5-workspace-modal")) {

        const m = document.createElement("div");

        m.id = "v5-workspace-modal";

        m.className = "modal-backdrop hidden";

        m.innerHTML = `<div class="modal-box office-box" style="width:95vw;max-width:1360px;height:90vh;">

            <div class="modal-header" id="v5-modal-hdr"></div>

            <div class="office-subtabs" id="v5-modal-subtabs"></div>

            <div class="office-content" id="v5-modal-body"></div>

        </div>`;

        document.body.appendChild(m);

    }

}



let slesarkaUnlocked = true;

let activeSlesarkaTab = "access";

async function openV5SlesarkaModal(tabId) {

    if (tabId) activeSlesarkaTab = tabId;

    ensureV5StylesAndModal();

    const m = document.getElementById("v5-workspace-modal");

    const hdr = document.getElementById("v5-modal-hdr");

    const tabs = document.getElementById("v5-modal-subtabs");

    const body = document.getElementById("v5-modal-body");

    m.classList.remove("hidden");

    tabs.innerHTML = "";

    hdr.innerHTML = "<b>🔧 СЛЕСАРКА · Admin IDE PaRUS v5.0 (Уровень 3 · ROOT)</b><div class='row-inline'><button class='btn btn-secondary btn-xs' onclick='toggleMiniEfirShade()'>📺 Слесарка-ЭФИР</button><button class='btn btn-danger btn-xs' onclick=\"switchV5MainSection('efir')\">Закрыть ✕</button></div>";

    if (false) {

        body.innerHTML = "<div class='panel-section' style='max-width:420px;margin:40px auto;text-align:center;'><h3>🔐 Вход в «Слесарку» (Уровень 3 · ROOT)</h3><p class='hint-lbl' style='margin:8px 0 14px;'>Введите Мастер-PIN системного администратора (по умолчанию 9999)</p><input id='sl-master-inp' type='password' class='dark-input' maxlength='6' placeholder='••••' style='font-size:28px;text-align:center;letter-spacing:10px;font-weight:900;'><div id='sl-master-err' style='color:#f87171;font-size:12px;margin-top:8px;'></div></div>";

        const inp = document.getElementById("sl-master-inp");

        inp.focus();

        inp.oninput = async function () {

            if (inp.value.trim().length >= 4) {

                try {

                    const res = await apiJson("/api/v5/auth/verify_pin", { method: "POST", body: JSON.stringify({ pin: inp.value.trim() }) });

                    if (res.level === 3) { slesarkaUnlocked = true; sessionStorage.setItem("parus_sl_ok", "1"); openV5SlesarkaModal(); }

                } catch (_) { document.getElementById("sl-master-err").textContent = "Неверный Мастер-PIN"; }

            }

        };

        return;

    }

    const navItems = [

        { id: "access", lbl: "⚙️ 1. Состав бригады" },

        { id: "sensors", lbl: "📡 2. Датчики и WS" },

        { id: "hud", lbl: "🎨 3. Конструктор Эфира" },

        { id: "alerts", lbl: "🚨 4. 14 Тревог ППГ" },

        { id: "consts", lbl: "⚙️ 5. Константы ядра" },

        { id: "db", lbl: "🗄️ 6. БД, Бэкапы и ToDo" }

    ];

    const sideHtml = navItems.map(it => "<button class='btn btn-sm " + (activeSlesarkaTab === it.id ? "btn-primary" : "btn-secondary") + "' style='width:100%;text-align:left;margin-bottom:6px;' onclick=\"openV5SlesarkaModal('" + it.id + "')\">" + it.lbl + "</button>").join("");

    body.innerHTML = "<div style='display:grid;grid-template-columns:210px 1fr;gap:12px;height:100%;'><div style='background:#090d16;border:1px solid #1e293b;border-radius:8px;padding:8px;'>" + sideHtml + "</div><div id='sl-ide-pane' style='overflow-y:auto;'></div></div>" + buildMiniEfirHtml();

    initDraggableMiniEfir();

    updateMiniEfirFeed();

    await renderSlesarkaPane(document.getElementById("sl-ide-pane"));

}

async function renderSlesarkaPane(pane) {

    if (!pane) return;

    if (activeSlesarkaTab === "access") {

        const data = await apiJson("/api/v5/slesarka/pins");

        const pPins = data.personal_pins || new Array(), mandates = data.mandates || data.session_pins || {};

        const rowsHtml = pPins.map(p => {

            const clsBlink = p.is_online_now ? "pin-live-blink" : "";

            const stBtn = p.is_active ? "<button class='btn btn-success btn-xs " + clsBlink + "' onclick=\"onSlesarkaPinStatusClick(" + p.id + ", " + (p.is_online_now ? 1 : 0) + ", '" + p.pin_code + "')\">ВКЛ" + (p.is_online_now ? " · В СЕТИ" : "") + "</button>" : "<button class='btn btn-danger btn-xs' onclick='toggleSlesarkaPin(" + p.id + ")'>ВЫКЛ</button>";

            const kickBtn = p.is_online_now ? " <button class='btn btn-warning btn-xs' onclick='kickSlesarkaPin(" + p.id + ")'>Kick</button>" : "";

            const swBtn = p.is_active ? " <button class='btn btn-secondary btn-xs' onclick='toggleSlesarkaPin(" + p.id + ")'>Стоп</button>" : "";

            return "<tr><td>" + p.role + "</td><td><b>" + p.full_name + "</b></td><td>" + (p.judge_category || "-") + "</td><td>" + (p.age_text || "-") + "</td><td>" + (p.city || "-") + "</td><td><b style='color:#38bdf8;font-family:Consolas,monospace;'>" + p.pin_code + "</b></td><td>" + (p.valid_to || "-") + "</td><td>" + stBtn + kickBtn + swBtn + "</td></tr>";

        }).join("");

        const sessHtml = Object.entries(mandates).map(([rk, code]) => "<span class='badge' style='margin:2px;'>" + rk + ": <b style='color:#fde047;'>" + code + "</b></span>").join("");

        pane.innerHTML = "<div class='panel-section' style='margin-bottom:10px;'><h3>🔑 Уровень 2 · Именные паспорта специалистов</h3><div class='row-inline' style='flex-wrap:wrap;margin-bottom:8px;gap:6px;'><select id='sl-role' class='dark-input' style='width:145px;'><option value='chief_judge'>Главный судья</option><option value='protest'>Председатель ПК</option><option value='secretary'>Главный секретарь</option><option value='coach'>Тренер</option></select><input id='sl-name' class='dark-input' style='width:190px;' placeholder='ФИО'><select id='sl-cat' class='dark-input' style='width:90px;'><option>ССВК</option><option>СС1К</option><option>СС2К</option><option>Тренер</option></select><input id='sl-birth' class='dark-input' style='width:120px;' type='date'><input id='sl-city' class='dark-input' style='width:115px;' placeholder='Город'><input id='sl-pin' class='dark-input' style='width:85px;' placeholder='PIN'><button class='btn btn-success btn-sm' id='sl-add-btn'>+ Выдать</button></div><table class='sr-table'><thead><tr><th>Роль</th><th>ФИО</th><th>Кат.</th><th>Возраст</th><th>Город</th><th>PIN</th><th>До</th><th>Статус</th></tr></thead><tbody>" + rowsHtml + "</tbody></table></div><div class='panel-section'><h3>🎟 Уровень 1 · Сессионные мандаты регаты #" + (data.active_regatta_id || 1) + "</h3><div style='margin-bottom:8px;'>" + sessHtml + "</div><button class='btn btn-primary btn-xs' onclick=\"apiJson('/api/regatta/rotate_pins',{method:'POST'}).then(()=>openV5SlesarkaModal('access'))\">🔄 Перевыпустить мандаты</button></div>";

        document.getElementById("sl-add-btn").onclick = async function () {

            const full_name = document.getElementById("sl-name").value.trim(), pin_code = document.getElementById("sl-pin").value.trim();

            if (!full_name || !pin_code) return alert("Укажите ФИО и PIN!");

            await apiJson("/api/v5/slesarka/pins", { method: "POST", body: JSON.stringify({ role: document.getElementById("sl-role").value, full_name: full_name, judge_category: document.getElementById("sl-cat").value, birth_date: document.getElementById("sl-birth").value, city: document.getElementById("sl-city").value, pin_code: pin_code }) });

            openV5SlesarkaModal("access");

        };

    } else if (activeSlesarkaTab === "sensors") {

        pane.innerHTML = "<div class='panel-section'><h3>📡 Живой монитор датчиков, GPS, IMU и WebSocket-устройств</h3><div id='sl-sensors-table' style='overflow-x:auto;font-size:11px;'></div></div>";

        runSmartJudgeWatchdog();

    } else if (activeSlesarkaTab === "hud") {

        pane.innerHTML = "<div class='panel-section'><h3>🎨 Конструктор Эфира и Интерфейса (UI Layout Builder)</h3><div class='btn-row' style='margin-bottom:10px;'><button class='btn btn-warning btn-sm' id='sl-drag-hud-btn' onclick='toggleHudDragMode()'>✋ Включить перетаскивание плашек в Эфире</button><button class='btn btn-secondary btn-xs' onclick='resetHudPositions()'>↺ Сбросить позиции</button></div><div class='row-inline' style='flex-wrap:wrap;gap:12px;font-size:12px;'><label class='mini-chk'><input type='checkbox' checked onchange=\"toggleUiWidget('.sailgp-hud-top',this.checked)\">Лидерборд Эфира</label><label class='mini-chk'><input type='checkbox' checked onchange=\"toggleUiWidget('#cam-3d-badge',this.checked)\">Бейдж камеры 3D</label><label class='mini-chk'><input type='checkbox' checked onchange=\"toggleUiWidget('#broadcast-cards',this.checked)\">Карточки событий</label><label class='mini-chk'><input type='checkbox' checked onchange=\"toggleUiWidget('.sidebar',this.checked)\">Боковая панель</label></div></div>";

    } else {

        await renderSlesarkaPaneExtra(pane);

    }

}

async function kickSlesarkaPin(id) { await apiJson("/api/v5/slesarka/kick/" + id, { method: "POST" }); openV5SlesarkaModal(); }

function updateMiniEfirFeed() {

    const el = document.getElementById("sl-miniefir-body");

    if (!el || !lastState) return;

    const boats = rankFleet(Object.values(lastState.boats || {}));

    const rc = lastState.race || {};

    el.innerHTML = `<div style="color:#4ade80;font-weight:700;margin-bottom:4px;">Гонка #${rc.race_number || 1} · Ветер ${Math.round(rc.wind_dir_deg || 0)}° · Флот: ${boats.length}</div>` +

        boats.slice(0, 8).map((b, i) => `<div>#${i + 1} <b>${b.sail_number}</b> (${b.boat_class}) — ${((b.telemetry?.sog || 0) * 1.852).toFixed(1)} км/ч</div>`).join("");

}



async function toggleSlesarkaPin(id) {

    await apiJson(`/api/v5/slesarka/pins/${id}/toggle`, { method: "PATCH" });

    openV5SlesarkaModal();

}



async function onSlesarkaPinStatusClick(id, isOnline, pinCode) {

    if (isOnline) {

        const res = await apiJson("/api/v5/auth/verify_pin", { method: "POST", body: JSON.stringify({ pin: pinCode }) });

        v5AuthSession = { verified: true, role: res.role, user: res.user, activeRegatta: res.active_regatta, calendar: res.calendar || new Array() };

        openV5OfficeModal("judge");

    } else {

        toggleSlesarkaPin(id);

    }

}



let activeOfficeZone = "judge";

let activeJudgeRoleTab = "chief_judge";



function openV5OfficeModal(zone) {

    ensureV5StylesAndModal();

    activeOfficeZone = zone || activeOfficeZone;

    const m = document.getElementById("v5-workspace-modal");

    const hdr = document.getElementById("v5-modal-hdr");

    const tabs = document.getElementById("v5-modal-subtabs");

    m.classList.remove("hidden");



    const cjTitle = (v5AuthSession.verified && v5AuthSession.user) ? ` · Верифицирован: ${v5AuthSession.user.full_name}` : "";

    hdr.innerHTML = `<b>🏛 ОФИС РЕГАТЫ · PaRUS v5.0${cjTitle}</b>

        <button class="btn btn-danger btn-xs" onclick="switchV5MainSection('efir')">В Эфир ✕</button>`;



    const zones = [

        { id: "judge", label: "⚖️ Судейка" },

        { id: "coach", label: "🎓 Тренерская" },

        { id: "locker", label: "🎽 Раздевалка" },

        { id: "org", label: "🏢 Организаторская" }

    ];

    tabs.innerHTML = zones.map(z => `<button class="otab-btn ${activeOfficeZone === z.id ? 'active' : ''}" onclick="openV5OfficeModal('${z.id}')">${z.label}</button>`).join("");



    if (activeOfficeZone === "judge") renderV5JudgeZone();

    else if (activeOfficeZone === "coach") renderV5CoachZone();

    else if (activeOfficeZone === "locker") renderV5LockerZone();

    else renderV5OrgZone();

}



async function renderV5JudgeZone() {

    const body = document.getElementById("v5-modal-body");

    if (v5AuthSession.verified && v5AuthSession.role === "coach") {

        body.innerHTML = "<div class='panel-section' style='max-width:460px;margin:40px auto;text-align:center;'><h3>⛔ Доступ ограничен регламентом ВФПС</h3><p class='hint-lbl' style='margin:10px 0;'>Вы вошли под PIN-кодом <b>Тренера</b> (" + (v5AuthSession.user ? v5AuthSession.user.full_name : "") + "). Раздел «Судейка» доступен только судейской коллегии.</p><button class='btn btn-primary' onclick=\"openV5OfficeModal('coach')\">Перейти в «Тренерскую»</button> <button class='btn btn-secondary' onclick='v5AuthSession.verified=true;renderV5JudgeZone()'>Ввести PIN судьи</button></div>";

        return;

    }

    if (!v5AuthSession.verified) {

        body.innerHTML = `

            <div class="panel-section" style="max-width:420px;margin:40px auto;text-align:center;">

                <h3>⚖️ Вход в «Судейку» по PIN-коду</h3>

                <p class="hint-lbl" style="margin:8px 0 14px;">Введите персональный PIN Главного судьи (по умолчанию 0001) или сессионный PIN роли</p>

                <input id="v5-judge-pin-inp" class="dark-input" maxlength="4" placeholder="0000" style="font-size:28px;text-align:center;letter-spacing:10px;font-weight:900;">

                <div id="v5-judge-pin-err" style="color:#f87171;font-size:12px;margin-top:8px;"></div>

            </div>

        `;

        const inp = document.getElementById("v5-judge-pin-inp");

        inp.focus();

        inp.maxLength = 7;

        inp.placeholder = "0001 или 01-8392";

        inp.oninput = async function () {

            const raw = inp.value.trim(), clean = raw.replace("-", "");

            if (clean.length === 4 || clean.length === 6) {

                try {

                    const res = await apiJson("/api/v5/auth/verify_pin", { method: "POST", body: JSON.stringify({ pin: raw }) });

                    let usr = res.user;

                    if (res.auth_type === "MANDATE") {

                        const savedName = sessionStorage.getItem("parus_mandate_name") || prompt("Мандат " + res.mandate + ". Введите Ваши Фамилию и Имя для подписи в протоколах:", "Судья ГК");

                        if (savedName) sessionStorage.setItem("parus_mandate_name", savedName);

                        usr = { id: 0, full_name: savedName || "Судья по мандату", judge_category: "Мандат " + res.mandate };

                    }

                    v5AuthSession = { verified: true, level: res.level, role: res.role, user: usr, activeRegatta: res.active_regatta, calendar: res.calendar || new Array() };

                    if (res.active_regatta && res.active_regatta.id) activeRegattaId = res.active_regatta.id;

                    if (res.role !== "chief_judge" && res.role !== "racer" && res.role !== "admin") activeJudgeRoleTab = res.role;

                    openV5OfficeModal("judge");

                } catch (e) {

                    if (clean.length === 6 || (clean.length === 4 && !raw.includes("-"))) document.getElementById("v5-judge-pin-err").textContent = "Неверный паспорт или мандат регаты";

                }

            }

        };

        return;

    }



    const rTabs = [

        { id: "chief_judge", label: "👑 Главный судья" },

        { id: "secretary", label: "📋 Секретарь" },

        { id: "protest", label: "⚖️ Протестовый комитет" },

        { id: "measurer", label: "📏 Мерительный комитет" },

        { id: "start_judge", label: "🚩 Старт" },

        { id: "finish_judge", label: "🏁 Финиш" },

        { id: "organizer", label: "🏗️ Организатор" }

    ];

    const barHtml = `<div class="row-inline" style="margin-bottom:12px;flex-wrap:wrap;background:#111827;padding:6px;border-radius:8px;">` +

        rTabs.map(t => `<button class="btn btn-sm ${activeJudgeRoleTab === t.id ? 'btn-primary' : 'btn-secondary'}" onclick="activeJudgeRoleTab='${t.id}';renderV5JudgeZone()">${t.label}</button>`).join("") +

        `<button class="btn btn-danger btn-xs" style="margin-left:auto;" onclick="v5AuthSession.verified=true;renderV5JudgeZone()">Выйти из PIN</button></div><div id="v5-judge-subbody"></div>`;

    body.innerHTML = barHtml;



    const sub = document.getElementById("v5-judge-subbody");

    if (activeJudgeRoleTab === "secretary") {

        sub.innerHTML = `<div class="office-subtabs" style="margin-bottom:10px;">

            <button class="otab-btn active" onclick="activeOfficeSubTab='params';loadOfficeDataInto('v5-sec-box')">1. Параметры и Классы</button>

            <button class="otab-btn" onclick="activeOfficeSubTab='entries';loadOfficeDataInto('v5-sec-box')">2. Мандатная и Участники</button>

            <button class="otab-btn" onclick="activeOfficeSubTab='protocols';loadOfficeDataInto('v5-sec-box')">3. Гонки и 4 Протокола</button>

            <button class="otab-btn" onclick="activeOfficeSubTab='standings';loadOfficeDataInto('v5-sec-box')">4. Результаты и Печать ВФПС</button>

            <button class="otab-btn" onclick="activeOfficeSubTab='docs';loadOfficeDataInto('v5-sec-box')">5. Справочники и Бланки</button>

        </div><div id="v5-sec-box"></div>`;

        loadOfficeDataInto("v5-sec-box");

    } else if (activeJudgeRoleTab === "chief_judge") {

        await renderChiefJudgeTab(sub);

    } else {

        await renderSpecialistJudgeTab(sub, activeJudgeRoleTab);

    }

}



async function loadOfficeDataInto(targetId) {

    const orig = document.getElementById("office-body");

    const box = document.getElementById(targetId);

    if (!box) return;

    if (!orig) {

        box.id = "office-body";

        await loadOfficeData();

        box.id = targetId;

    } else {

        const tmpId = orig.id;

        orig.id = "office-body-hidden";

        box.id = "office-body";

        await loadOfficeData();

        box.id = targetId;

        orig.id = tmpId;

    }

}



async function renderChiefJudgeTab(box) {

    const u = v5AuthSession.user || { id: 0, full_name: "Главный судья ГК" };

    const calOpts = (v5AuthSession.calendar || new Array()).map(c => "<option value='" + c.id + "'>" + c.date_start + ": " + c.title + " (" + c.place + ")</option>").join("");

    const pinsData = await apiJson("/api/v5/slesarka/pins");

    const sPins = pinsData.mandates || pinsData.session_pins || {};

    const alRes = await apiJson("/api/v5/slesarka/alerts").catch(() => ({ rules: new Array() }));

    const rulesMap = {};

    (alRes.rules || new Array()).forEach(r => { rulesMap[r.code] = r; });

    const alerts = evalSmartRegattaAlerts(rulesMap);



    box.innerHTML = "<div style='display:grid;grid-template-columns:1.2fr 1fr;gap:14px;'>" +

        "<div class='panel-section'><h3>👑 Управление регатой Главного судьи (" + u.full_name + ")</h3>" +

        "<label class='hint-lbl'>Создать регату из Официального календаря ВФПС:</label>" +

        "<div class='row-inline' style='margin-bottom:8px;'><select id='cj-cal-sel' class='dark-input'><option value='0'>-- Своё название регаты --</option>" + calOpts + "</select></div>" +

        "<div class='row-inline' style='margin-bottom:8px;'><input id='cj-new-name' class='dark-input' placeholder='Или введите название новой регаты'><button class='btn btn-success btn-sm' id='cj-create-btn'>+ Начать регату</button></div>" +

        "<div class='rrs-box' style='font-size:11px;margin-top:8px;'>✔ ФИО <b>" + u.full_name + "</b> автоматически вносится в «Секретаря» и во все протоколы при создании регаты.</div></div>" +

        "<div class='panel-section'><h3>🔑 PIN-коды бригады и гонщиков на регату</h3>" +

        "<div style='display:grid;grid-template-columns:1fr 1fr;gap:4px;font-size:12px;margin-bottom:8px;'>" +

        "<div>Гонщики: <b style='color:#4ade80;'>" + (sPins.racer || "----") + "</b></div>" +

        "<div>Тренер: <b style='color:#38bdf8;'>" + (sPins.coach || "----") + "</b></div>" +

        "<div>Секретарь: <b style='color:#fde047;'>" + (sPins.shore_judge || "----") + "</b></div>" +

        "<div>ПК (Ампайры): <b style='color:#fde047;'>" + (sPins.umpire || "----") + "</b></div>" +

        "<div>Меритель: <b style='color:#fde047;'>" + (sPins.measurer || "----") + "</b></div>" +

        "<div>Старт / Финиш: <b style='color:#fde047;'>" + (sPins.start_judge || "----") + " / " + (sPins.finish_judge || "----") + "</b></div></div>" +

        "<button class='btn btn-primary btn-xs' id='cj-regen-pins'>🔄 Перегенерировать PIN-коды бригады</button></div></div>" +

        "<div class='panel-section' style='margin-top:12px;'><h3>🧠 Умный судейский советник (Контроль воды и ППГ 2025–2028)</h3>" +

        "<div class='rrs-box'>" + (alerts.length ? alerts.join("<br>") : "✔ На акватории штатная обстановка. Оверкилей и выходов за зону гонок не зафиксировано.") + "</div></div>";



    document.getElementById("cj-create-btn").onclick = async function () {

        const res = await apiJson("/api/v5/judge/create_regatta", {

            method: "POST",

            body: JSON.stringify({ pin_id: u.id || 0, calendar_id: Number(document.getElementById("cj-cal-sel").value || 0), name: document.getElementById("cj-new-name").value.trim(), chief_judge_name: u.full_name })

        });

        activeRegattaId = res.regatta_id;

        pushBroadcastCard("НОВАЯ РЕГАТА", "Создана регата #" + res.regatta_id + " · Гл. судья: " + res.chief_judge_name, "velocity");

        renderChiefJudgeTab(box);

    };

    document.getElementById("cj-regen-pins").onclick = async function () {

        await apiJson("/api/v5/judge/regenerate_pins/" + activeRegattaId, { method: "POST" });

        renderChiefJudgeTab(box);

    };

}



async function renderSpecialistJudgeTab(box, roleKey) {

    if (roleKey === "protest") {

        const pkData = await apiJson("/api/v5/pk/full/" + activeRegattaId);

        const offData = await apiJson("/api/regattas/" + activeRegattaId + "/office_full").catch(() => ({ races: new Array() }));

        const raceOpts = (offData.races || new Array()).map(r => "<option value='" + r.id + "|" + r.name + "'>" + r.name + "</option>").join("") || "<option value='1|Гонка 1'>Гонка 1</option>";

        window._pkCases = pkData.protests || new Array();

        const pList = window._pkCases.map((p, i) => "<tr><td><b>#" + p.id + "</b><br><span class='hint-lbl'>" + (p.submitted_at || "") + "</span></td><td>" + (p.race_name || "Гонка 1") + "<br><span class='hint-lbl'>" + (p.case_type || "Протест") + "</span></td><td><b>" + p.protestor_sail + "</b> vs <b>" + p.protestee_sail + "</b><br><span class='hint-lbl'>" + (p.hail_info || "") + "</span></td><td>" + p.rule_cited + "</td><td>" + (p.hearing_time || "-") + "</td><td><b style='color:#fde047;'>" + p.decision + "</b></td><td><button class='btn btn-secondary btn-xs' onclick='printPkCaseForm(" + i + ")'>🖨 Бланк</button> <button class='btn btn-primary btn-xs' onclick=\"showIncidentOnMainMap('" + p.protestor_sail + "','" + p.protestee_sail + "')\">🗺 Трек</button></td></tr>").join("");

        const r42List = (pkData.rule42 || new Array()).map(r => "<div style='padding:4px 0;border-bottom:1px solid #1e293b;font-size:11px;'><b>" + r.sail_number + "</b> (" + r.race_name + ") · <span style='color:#facc15;'>" + r.action_taken + "</span> · <span class='hint-lbl'>" + r.created_at + "</span></div>").join("");

        box.innerHTML = "<div style='display:grid;grid-template-columns:1.55fr 1fr;gap:12px;'>" +

            "<div class='panel-section'><div class='section-header'><h3>⚖️ Протестовый комитет (ППГ Ч.5 / Прил. M)</h3><div class='row-inline'><input id='pk-dl-inp' class='dark-input' style='width:95px;' value='" + (pkData.deadline || "17:00") + "' placeholder='17:00'><button class='btn btn-warning btn-xs' id='pk-dl-btn'>⏱ Протест. время (Пр.61.3)</button><button class='btn btn-secondary btn-xs' onclick='printPkSummaryReport()'>📄 Отчёт ПК ВФПС</button></div></div>" +

            "<div class='row-inline' style='margin-bottom:6px;flex-wrap:wrap;gap:5px;'>" +

            "<select id='pk-race' class='dark-input' style='width:105px;'>" + raceOpts + "</select>" +

            "<select id='pk-ctype' class='dark-input' style='width:145px;'><option>Протест яхты</option><option>Протест ГК</option><option>Протест ПК / МК</option><option>Требование RDG</option><option>Возобновление Пр.66</option></select>" +

            "<input id='pk-inc' class='dark-input' style='width:95px;' placeholder='Истец'>" +

            "<input id='pk-resp' class='dark-input' style='width:95px;' placeholder='Ответчик'>" +

            "<select id='pk-hail' class='dark-input' style='width:155px;'><option>Окрик + Красный флаг</option><option>Окрик (яхта < 6 м)</option><option>Сразу после финиша</option><option>Не требовалось</option></select></div>" +

            "<div class='row-inline' style='margin-bottom:6px;flex-wrap:wrap;gap:5px;'>" +

            "<select id='pk-rule' class='dark-input' style='width:155px;' onchange='drawPkDiagram(this.value)'><option value='Пр. 10'>Пр. 10 (Встреч. галсы)</option><option value='Пр. 11'>Пр. 11 (Один галс)</option><option value='Пр. 13'>Пр. 13 (Оверштаг)</option><option value='Пр. 14'>Пр. 14 (Контакт)</option><option value='Пр. 18'>Пр. 18 (Зона 3 * LOA)</option><option value='Пр. 31'>Пр. 31 (Касание знака)</option><option value='Пр. 42'>Пр. 42 (Движение)</option><option value='Пр. 62'>Пр. 62 (RDG)</option></select>" +

            "<input id='pk-wit' class='dark-input' style='width:120px;' placeholder='Свидетели'>" +

            "<input id='pk-htime' class='dark-input' style='width:95px;' placeholder='Слуш. 16:30'>" +

            "<select id='pk-dec' class='dark-input' style='width:150px;'><option value='DSQ'>Удовлетворён (DSQ)</option><option value='RDG(a)'>Исправлен RDG(a)</option><option value='RDG(b)'>Исправлен RDG(b)</option><option value='DPI'>Штраф ПК (DPI)</option><option value='DNE'>Неискл. DNE (Пр.2/69)</option><option value='DISMISSED'>Отклонён</option></select>" +

            "<button class='btn btn-danger btn-sm' id='pk-save-btn'>⚖️ Решение в протокол</button></div>" +

            "<div style='display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-bottom:8px;'><textarea id='pk-desc' class='dark-input' rows='2' placeholder='Описание инцидента...'></textarea><textarea id='pk-facts' class='dark-input' rows='2' placeholder='Установленные факты ПК (курсы, связанность, LOA)...'></textarea></div>" +

            "<div style='overflow-x:auto;max-height:240px;'><table class='sr-table'><thead><tr><th>№ / Время</th><th>Гонка / Тип</th><th>Стороны</th><th>Правило</th><th>Слушание</th><th>Вердикт</th><th>Действия</th></tr></thead><tbody>" + pList + "</tbody></table></div></div>" +

            "<div style='display:flex;flex-direction:column;gap:10px;'>" +

            "<div class='panel-section'><h3>📐 Схема инцидента и Случаи ИСАФ</h3><div id='pk-svg-box' style='background:#090d16;border:1px solid #334155;border-radius:6px;padding:4px;text-align:center;margin-bottom:6px;'></div><div class='rrs-box' style='font-size:11px;line-height:1.4;'>• <b>Пр. 63.5:</b> Проверить окрик и красный флаг до заслушивания.<br>• <b>Пр. 18:</b> Не действует на стартовых знаках (преамбула Раздела C).<br>• Вердикты <b>DSQ / RDG / DPI / DNE</b> автоматически попадают в Протокол №4 Секретаря!</div></div>" +

            "<div class='panel-section'><h3>🟨 Журнал Правила 42 (Приложение P · Жёлтые флаги)</h3><div class='row-inline' style='margin-bottom:6px;'><input id='r42-sail' class='dark-input' style='width:110px;' placeholder='Парус'><button class='btn btn-warning btn-xs' id='r42-add-btn'>🟨 Выдать жёлтый флаг</button></div><div style='max-height:150px;overflow-y:auto;'>" + (r42List || "<span class='hint-lbl'>Наказаний по Пр. 42 нет.</span>") + "</div></div></div></div>";

        drawPkDiagram("Пр. 10");

        document.getElementById("pk-dl-btn").onclick = async function () {

            await apiJson("/api/v5/pk/deadline/" + activeRegattaId, { method: "POST", body: JSON.stringify({ deadline: document.getElementById("pk-dl-inp").value }) });

            alert("Протестовое время опубликовано на Доске объявлений!");

        };

        document.getElementById("r42-add-btn").onclick = async function () {

            const s = document.getElementById("r42-sail").value.trim().toUpperCase();

            if (!s) return;

            const res = await apiJson("/api/v5/pk/rule42/" + activeRegattaId, { method: "POST", body: JSON.stringify({ sail_number: s, judge_name: v5AuthSession.user ? v5AuthSession.user.full_name : "Ампайр ПК" }) });

            alert(s + " → " + res.action_taken);

            renderSpecialistJudgeTab(box, "protest");

        };

        document.getElementById("pk-save-btn").onclick = async function () {

            const [ridStr, rName] = (document.getElementById("pk-race").value || "1|Гонка 1").split("|");

            const inc = document.getElementById("pk-inc").value.trim().toUpperCase(), resp = document.getElementById("pk-resp").value.trim().toUpperCase();

            const rule = document.getElementById("pk-rule").value, dec = document.getElementById("pk-dec").value;

            if (!resp && !inc) return alert("Укажите номера парусов!");

            await apiJson("/api/v5/pk/protests/" + activeRegattaId, { method: "POST", body: JSON.stringify({ race_name: rName, case_type: document.getElementById("pk-ctype").value, protestor_sail: inc, protestee_sail: resp, hail_info: document.getElementById("pk-hail").value, witnesses: document.getElementById("pk-wit").value, rule_cited: rule, incident_desc: document.getElementById("pk-desc").value, facts_found: document.getElementById("pk-facts").value, hearing_time: document.getElementById("pk-htime").value, decision: dec }) });

            if (dec !== "DISMISSED" && resp) {

                await apiJson("/api/v5/pk/apply_verdict/" + Number(ridStr), { method: "POST", body: JSON.stringify({ sail_number: resp, penalty_code: dec, note: rule }) });

            }

            renderSpecialistJudgeTab(box, "protest");

        };

    } else if (roleKey === "measurer") {

        const mData = await apiJson("/api/regattas/" + activeRegattaId + "/measurements");

        const mList = (mData.measurements || new Array()).map(m => {

            const stCol = m.status === "PASSED" ? "#4ade80" : "#ef4444";

            return "<div style='padding:6px;border-bottom:1px solid #1e293b;font-size:12px;'><b>" + (m.sail_number || "БЕЗ НОМЕРА") + "</b> (" + m.boat_class + ") · Штамп: <b>" + (m.measurer_stamp || "-") + "</b> · Одежда: " + m.clothing_weight_kg + " кг · <b style='color:" + stCol + ";'>" + m.status + "</b> <span style='color:#94a3b8;'>" + (m.notes || "") + "</span></div>";

        }).join("");

        box.innerHTML = "<div class='panel-section'><h3>📏 Мерительный комитет ВФПС · Контрольный обмер (Пр. 78 ППГ)</h3>" +

            "<div class='rrs-box' style='margin-bottom:8px;font-size:11px;'><b>Нормативы из Правил классов:</b> Оптимист (корпус ≥ 35 кг, одежда ≤ 8 кг, плавучесть 3 баллона) · Луч (≥ 60 кг, грот 7.06 м²) · Кадет (≥ 54 кг) · 420 (≥ 80 кг) · SB20 (≥ 635 кг).</div>" +

            "<div class='row-inline' style='margin-bottom:8px;flex-wrap:wrap;gap:6px;'>" +

            "<input id='ms-sail' class='dark-input' style='width:110px;' placeholder='Парус (RUS 101)'>" +

            "<select id='ms-cls' class='dark-input' style='width:115px;'><option>Оптимист</option><option>Луч</option><option>Кадет</option><option>420</option><option>ILCA 4</option><option>SB20</option></select>" +

            "<input id='ms-stmp' class='dark-input' style='width:120px;' placeholder='№ Штампа / Серт.'>" +

            "<input id='ms-wt' class='dark-input' style='width:105px;' type='number' step='0.1' placeholder='Одежда кг'>" +

            "<label class='mini-chk'><input type='checkbox' id='ms-h' checked>Корпус</label>" +

            "<label class='mini-chk'><input type='checkbox' id='ms-s' checked>Паруса</label>" +

            "<label class='mini-chk'><input type='checkbox' id='ms-f' checked>Спас.ср.</label>" +

            "<button class='btn btn-success btn-sm' id='ms-add-btn'>✔ Допущен (ОК)</button>" +

            "<button class='btn btn-danger btn-sm' id='ms-fail-btn'>⚠ Нарушение (в ПК Пр. 78)</button></div>" + mList + "</div>";

        const saveMeas = async function (st) {

            const sail = document.getElementById("ms-sail").value.trim().toUpperCase();

            if (!sail) return alert("Укажите номер паруса!");

            const bcls = document.getElementById("ms-cls").value;

            const wt = Number(document.getElementById("ms-wt").value || 0);

            const notes = (document.getElementById("ms-h").checked ? "" : "Корпус! ") + (document.getElementById("ms-s").checked ? "" : "Паруса! ") + (document.getElementById("ms-f").checked ? "" : "Плавучесть!");

            await apiJson("/api/regattas/" + activeRegattaId + "/measurements", { method: "POST", body: JSON.stringify({ sail_number: sail, boat_class: bcls, measurer_stamp: document.getElementById("ms-stmp").value, clothing_weight_kg: wt, status: st, notes: notes }) });

            if (st === "FAILED") {

                await apiJson("/api/regattas/" + activeRegattaId + "/protests", { method: "POST", body: JSON.stringify({ protestor_sail: "МЕРИТЕЛЬ", protestee_sail: sail, rule_cited: "Пр. 78 (Правила класса " + bcls + ")", decision: "На рассмотрении ПК: " + notes }) });

            }

            renderSpecialistJudgeTab(box, "measurer");

        };

        document.getElementById("ms-add-btn").onclick = function () { saveMeas("PASSED"); };

        document.getElementById("ms-fail-btn").onclick = function () { saveMeas("FAILED"); };

    } else if (roleKey === "organizer") {

        const nData = await apiJson("/api/v5/notices/" + activeRegattaId);

        const nList = (nData.notices || new Array()).map((n, idx) => "<div class='rrs-box' style='margin-bottom:8px;display:flex;justify-content:space-between;align-items:center;'><div><b>№" + (nData.notices.length - idx) + " · " + n.created_at + " · " + n.title + "</b><div style='margin-top:3px;color:#e2e8f0;'>" + n.body_text + "</div></div><button class='btn btn-secondary btn-xs' onclick='printOfficialNotice(" + idx + ")'>🖨 Печать / Бланк</button></div>").join("");

        window._lastNoticesList = nData.notices || new Array();

        box.innerHTML = "<div class='panel-section'><h3>🏗️ Организатор · Официальная доска объявлений и Бланки ВФПС</h3>" +

            "<div style='display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:8px;'>" +

            "<select id='nt-type' class='dark-input'><option value='Изменение Гоночной инструкции'>Изменение Гоночной инструкции (ГИ)</option><option value='Расписание гонок и стартов'>Расписание гонок и стартов</option><option value='Время подачи протестов'>Время подачи протестов (ПК)</option><option value='Сигнал на берегу (AP / N)'>Официальный сигнал на берегу</option></select>" +

            "<select id='nt-target' class='dark-input'><option value='Для всех участников и тренеров'>Кому: Всему флоту и тренерам</option><option value='Класс Оптимист'>Кому: Класс «Оптимист»</option><option value='Класс Луч'>Кому: Класс «Луч»</option><option value='Судейской коллегии'>Кому: Судейской коллегии</option></select></div>" +

            "<textarea id='nt-body' class='dark-input' rows='3' placeholder='Введите официальный текст объявления (например: Старт Гонки №2 переносится на 12:30. Вывешен флаг AP на берегу)...' style='margin-bottom:8px;'></textarea>" +

            "<div class='btn-row' style='margin-bottom:12px;'><button class='btn btn-secondary btn-sm' id='nt-prev-btn'>👁 Предпросмотр бланка</button><button class='btn btn-success btn-sm' id='nt-add-btn'>📢 Опубликовать на Доску и в Раздевалку</button></div>" +

            "<div id='nt-preview-box' class='hidden' style='background:#fff;color:#111;padding:14px;border-radius:6px;margin-bottom:12px;font-family:Times New Roman,serif;'></div>" +

            nList + "</div>";

        document.getElementById("nt-prev-btn").onclick = function () {

            const tp = document.getElementById("nt-type").value;

            const tg = document.getElementById("nt-target").value;

            const tx = document.getElementById("nt-body").value.trim() || "(Текст объявления не заполнен)";

            const pb = document.getElementById("nt-preview-box");

            pb.classList.remove("hidden");

            pb.innerHTML = "<div style='text-align:center;font-weight:bold;border-bottom:1px solid #000;padding-bottom:6px;'>ОФИЦИАЛЬНАЯ ДОСКА ОБЪЯВЛЕНИЙ РЕГАТЫ №" + activeRegattaId + "</div><div style='margin-top:8px;'><b>Документ:</b> " + tp + "<br><b>Адресат:</b> " + tg + "</div><p style='margin:10px 0;font-size:14px;'>" + tx + "</p><div style='font-size:12px;margin-top:12px;'>Председатель Гоночного комитета ___________________ / " + (v5AuthSession.user ? v5AuthSession.user.full_name : "Главный судья") + " /</div>";

        };

        document.getElementById("nt-add-btn").onclick = async function () {

            const tx = document.getElementById("nt-body").value.trim();

            if (!tx) return alert("Введите текст объявления перед публикацией!");

            const fullTitle = document.getElementById("nt-type").value + " (" + document.getElementById("nt-target").value + ")";

            await apiJson("/api/v5/notices/" + activeRegattaId, { method: "POST", body: JSON.stringify({ title: fullTitle, body_text: tx }) });

            renderSpecialistJudgeTab(box, "organizer");

        };

    } else {

        const hdrTxt = roleKey === "start_judge" ? "🚩 Пульт Стартового судна ГК" : "🏁 Пульт Финишного судна ГК";

        box.innerHTML = "<div class='panel-section'><h3>" + hdrTxt + "</h3><div class='btn-row' style='margin-bottom:10px;'><button class='btn btn-success btn-sm' onclick=\"sendRaceCmd('START_TIMER',{seconds:300})\">Старт 5 мин (Пр. 26)</button><button class='btn btn-primary btn-sm' onclick=\"sendRaceCmd('START_TIMER',{seconds:180})\">Старт 3 мин</button><button class='btn btn-danger btn-sm' onclick=\"sendRaceCmd('GENERAL_RECALL')\">Общий отзыв (1-й зам.)</button></div><div class='rrs-box'>Для ввода стартовых и финишных протоколов перейдите во вкладку «📋 Секретарь → 3. Гонки и 4 Протокола».</div></div>";

    }

}



async function renderSpecialistJudgeTab(box, roleKey) {

    if (roleKey === "protest") {

        const pData = await apiJson("/api/regattas/" + activeRegattaId + "/protests");

        const pList = (pData.protests || new Array()).map(p => "<div style='padding:5px;border-bottom:1px solid #1e293b;font-size:12px;'><b>" + p.protestor_sail + "</b> vs <b>" + p.protestee_sail + "</b> · " + p.rule_cited + " → <span style='color:#fde047;'>" + p.decision + "</span></div>").join("");

        box.innerHTML = "<div class='panel-section'><h3>⚖️ Протестовый комитет (ПК) · Регата #" + activeRegattaId + "</h3>" +

            "<div class='row-inline' style='margin-bottom:8px;flex-wrap:wrap;'>" +

            "<input id='pk-inc' class='dark-input' style='width:110px;' placeholder='Истец (RUS 101)'>" +

            "<input id='pk-resp' class='dark-input' style='width:110px;' placeholder='Ответчик'>" +

            "<select id='pk-rule' class='dark-input' style='width:170px;'><option>Пр. 10 (Встреч. галсы)</option><option>Пр. 11 (Один галс)</option><option>Пр. 13 (Оверштаг)</option><option>Пр. 14 (Контакт)</option><option>Пр. 18 (Зона 3 * LOA)</option><option>Пр. 31 (Касание знака)</option><option>Пр. 42 (Движение)</option></select>" +

            "<select id='pk-dec' class='dark-input' style='width:150px;'><option>Удовлетворён (DSQ)</option><option>Отклонён</option><option>Исправлен (RDG)</option></select>" +

            "<button class='btn btn-danger btn-sm' id='pk-save-btn'>+ Записать решение ПК</button></div>" +

            "<div class='rrs-box' style='margin-bottom:8px;font-size:11px;'><b>Справочник случаев ИСАФ:</b> Пр. 18 не действует на стартовых знаках. При контакте без ущерба яхта с правом дороги не наказывается (Пр. 43.1c).</div>" + pList + "</div>";

        document.getElementById("pk-save-btn").onclick = async function () {

            await apiJson("/api/regattas/" + activeRegattaId + "/protests", { method: "POST", body: JSON.stringify({ protestor_sail: document.getElementById("pk-inc").value, protestee_sail: document.getElementById("pk-resp").value, rule_cited: document.getElementById("pk-rule").value, decision: document.getElementById("pk-dec").value }) });

            renderSpecialistJudgeTab(box, "protest");

        };

    } else if (roleKey === "measurer") {

        const mData = await apiJson("/api/regattas/" + activeRegattaId + "/measurements");

        const mList = (mData.measurements || new Array()).map(m => "<div style='padding:5px;border-bottom:1px solid #1e293b;font-size:12px;'><b>" + m.sail_number + "</b> (" + m.boat_class + ") · Штамп: " + (m.measurer_stamp || "-") + " · Одежда: " + m.clothing_weight_kg + " кг · <span style='color:#4ade80;'>" + m.status + "</span></div>").join("");

        box.innerHTML = "<div class='panel-section'><h3>📏 Мерительный комитет ВФПС · Контрольный обмер</h3>" +

            "<div class='rrs-box' style='margin-bottom:8px;font-size:11px;'><b>Нормативы классов ВФПС:</b> Оптимист (мин. вес корпуса 35 кг, одежда до 8 кг) · Луч (60 кг, парус 7.06 м²) · 420 (80 кг, парус 10.2 м²) · SB20 (635 кг).</div>" +

            "<div class='row-inline' style='margin-bottom:8px;flex-wrap:wrap;'>" +

            "<input id='ms-sail' class='dark-input' style='width:110px;' placeholder='Парус'>" +

            "<select id='ms-cls' class='dark-input' style='width:120px;'><option>Оптимист</option><option>Луч</option><option>Кадет</option><option>420</option><option>SB20</option></select>" +

            "<input id='ms-stmp' class='dark-input' style='width:130px;' placeholder='№ Штампа / Серт.'>" +

            "<input id='ms-wt' class='dark-input' style='width:110px;' placeholder='Вес одежды кг'>" +

            "<button class='btn btn-success btn-sm' id='ms-add-btn'>+ Акт обмера (ОК)</button></div>" + mList + "</div>";

        document.getElementById("ms-add-btn").onclick = async function () {

            await apiJson("/api/regattas/" + activeRegattaId + "/measurements", { method: "POST", body: JSON.stringify({ sail_number: document.getElementById("ms-sail").value, boat_class: document.getElementById("ms-cls").value, measurer_stamp: document.getElementById("ms-stmp").value, clothing_weight_kg: Number(document.getElementById("ms-wt").value || 0), status: "PASSED" }) });

            renderSpecialistJudgeTab(box, "measurer");

        };

    } else if (roleKey === "organizer") {

        const nData = await apiJson("/api/v5/notices/" + activeRegattaId);

        const nList = (nData.notices || new Array()).map(n => "<div class='rrs-box' style='margin-bottom:6px;'><b>" + n.created_at + " · " + n.title + ":</b> " + n.body_text + "</div>").join("");

        box.innerHTML = "<div class='panel-section'><h3>🏗️ Организатор · Доска официальных объявлений</h3>" +

            "<div class='row-inline' style='margin-bottom:8px;'><input id='nt-title' class='dark-input' style='width:220px;' placeholder='Заголовок (Изменение ГИ №1)'><input id='nt-body' class='dark-input' placeholder='Текст объявления для участников'><button class='btn btn-primary btn-sm' id='nt-add-btn'>Опубликовать</button></div>" + nList + "</div>";

        document.getElementById("nt-add-btn").onclick = async function () {

            await apiJson("/api/v5/notices/" + activeRegattaId, { method: "POST", body: JSON.stringify({ title: document.getElementById("nt-title").value, body_text: document.getElementById("nt-body").value }) });

            renderSpecialistJudgeTab(box, "organizer");

        };

    } else {

        const hdrTxt = roleKey === "start_judge" ? "🚩 Пульт Стартового судна ГК" : "🏁 Пульт Финишного судна ГК";

        box.innerHTML = "<div class='panel-section'><h3>" + hdrTxt + "</h3><div class='btn-row' style='margin-bottom:10px;'><button class='btn btn-success btn-sm' onclick=\"sendRaceCmd('START_TIMER',{seconds:300})\">Старт 5 мин (Пр. 26)</button><button class='btn btn-primary btn-sm' onclick=\"sendRaceCmd('START_TIMER',{seconds:180})\">Старт 3 мин</button><button class='btn btn-danger btn-sm' onclick=\"sendRaceCmd('GENERAL_RECALL')\">Общий отзыв (1-й зам.)</button></div><div class='rrs-box'>Для ввода стартовых и финишных протоколов перейдите во вкладку «📋 Секретарь → 3. Гонки и 4 Протокола».</div></div>";

    }

}



let coachMiniMap = null, coachMiniLayer = null;



async function renderV5CoachZone() {

    const body = document.getElementById("v5-modal-body");

    if (!v5AuthSession.verified) {

        body.innerHTML = "<div class='panel-section' style='max-width:420px;margin:40px auto;text-align:center;'><h3>🎓 Вход в «Тренерскую» по PIN-коду</h3><p class='hint-lbl' style='margin:8px 0 14px;'>Введите персональный PIN тренера (по умолчанию 0002) или PIN тренера на регату</p><input id='v5-coach-pin-inp' class='dark-input' maxlength='4' placeholder='0000' style='font-size:28px;text-align:center;letter-spacing:10px;font-weight:900;'><div id='v5-coach-pin-err' style='color:#f87171;font-size:12px;margin-top:8px;'></div></div>";

        const inp = document.getElementById("v5-coach-pin-inp");

        inp.focus();

        inp.oninput = async function () {

            if (inp.value.trim().length === 4) {

                try {

                    const res = await apiJson("/api/v5/auth/verify_pin", { method: "POST", body: JSON.stringify({ pin: inp.value.trim() }) });

                    v5AuthSession = { verified: true, role: res.role, user: res.user, activeRegatta: res.active_regatta, calendar: res.calendar || new Array() };

                    openV5OfficeModal("coach");

                } catch (e) {

                    document.getElementById("v5-coach-pin-err").textContent = "Неверный PIN-код тренера";

                    inp.value = "";

                }

            }

        };

        return;

    }



    const stData = await apiJson("/api/v5/coach/students");

    const students = stData.students || new Array();

    const boats = Object.values((lastState && lastState.boats) || {});

    const trData = await apiJson("/api/tracks").catch(() => ({ tracks: new Array() }));

    const srcOpts = boats.map(b => "<option value='LIVE:" + b.client_id + "'>🟢 " + b.sail_number + " (" + b.boat_class + " · " + b.helm_name + ")</option>").join("") +

        (trData.tracks || new Array()).map(fn => "<option value='FILE:" + fn + "'>📁 Архив: " + fn + "</option>").join("");

    const stRows = students.map(s => "<tr><td><b>" + s.full_name + "</b></td><td>" + s.sail_number + "</td><td>" + s.boat_class + "</td><td>" + s.total_hours + " ч / " + s.total_km + " км</td><td><button class='btn btn-primary btn-xs' onclick='logCoachSess(" + s.id + ")'>+ Трен.</button></td></tr>").join("");



    body.innerHTML = "<div style='display:grid;grid-template-columns:1.35fr 1fr;gap:14px;'>" +

        "<div class='panel-section'><div class='section-header'><h3>📊 Дебрифинг и Аналитика (Sail Tactician Engine)</h3><button class='btn btn-danger btn-xs' onclick='v5AuthSession.verified=true;renderV5CoachZone()'>Выйти из PIN</button></div>" +

        "<div class='row-inline' style='margin-bottom:8px;'><select id='cz-src' class='dark-input'>" + srcOpts + "</select><button class='btn btn-success btn-sm' id='cz-run-btn'>Разобрать трек</button></div>" +

        "<div style='display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:8px;'>" +

        "<div><span class='hint-lbl'>Обрезка старт: <b id='cz-t0-l'>0%</b></span><input type='range' id='cz-t0' min='0' max='80' value='0' style='width:100%;'></div>" +

        "<div><span class='hint-lbl'>Обрезка финиш: <b id='cz-t1-l'>100%</b></span><input type='range' id='cz-t1' min='20' max='100' value='100' style='width:100%;'></div></div>" +

        "<div id='cz-minimap' style='height:250px;border-radius:8px;border:1px solid #334155;margin-bottom:8px;background:#0a2540;'></div>" +

        "<div id='cz-metrics-box'></div></div>" +

        "<div style='display:flex;flex-direction:column;gap:10px;'>" +

        "<div class='panel-section'><h3>👥 Воспитанники и Учёт наката</h3>" +

        "<div class='row-inline' style='margin-bottom:6px;flex-wrap:wrap;'><input id='ch-st-name' class='dark-input' style='width:150px;' placeholder='ФИО'><input id='ch-st-sail' class='dark-input' style='width:85px;' placeholder='Парус'><select id='ch-st-cls' class='dark-input' style='width:95px;'><option>Оптимист</option><option>Луч</option><option>Кадет</option><option>420</option></select><button class='btn btn-success btn-xs' id='ch-st-add'>+</button></div>" +

        "<table class='sr-table'><thead><tr><th>ФИО</th><th>Парус</th><th>Класс</th><th>Накат</th><th></th></tr></thead><tbody>" + stRows + "</tbody></table></div>" +

        "<details open class='panel-section'><summary style='cursor:pointer;font-weight:800;color:#38bdf8;font-size:12px;'>📚 БАЗА ЗНАНИЙ ТРЕНЕРА (Методики анализа)</summary>" +

        "<div class='rrs-box' style='font-size:11px;line-height:1.45;margin-top:6px;max-height:240px;overflow-y:auto;'>" +

        "<b>1. Старт (Line Bias & Burn):</b> Перекос линии 10° даёт выигрыш до 15 м на старте. Идеал: пересечение линии в 00:00 на скорости ≥ 90%.<br>" +

        "<b>2. Лавировка (VMG & Lift/Header):</b> VMG = SOG × cos(TWA). Поворот делается на <i>отходе</i> ветра (Header); на <i>заходе</i> (Lift) продолжаем галс.<br>" +

        "<b>3. Норма поворотов:</b> 2 базовых поворота + 1 на каждые 300 м лавировки. Лишний оверштаг стоит 1.5–3.5 * LOA.<br>" +

        "<b>4. Биомеханика поворота:</b> Потеря скорости в апексе ≤ 20%, разгон до 92% за 4–7 сек.<br>" +

        "<b>5. Асимметрия галсов:</b> Разница VMG между левым и правым галсом > 3.5% указывает на разную набивку вант или посадку.<br>" +

        "<b>6. Огибание знаков:</b> Траектория Wide-In, Tight-Out (широкий заход 1.5–2 * LOA, выход вплотную < 0.5 * LOA).</div></details></div></div>";



    setTimeout(function () {

        if (coachMiniMap) { try { coachMiniMap.remove(); } catch (_) {} }

        coachMiniMap = L.map("cz-minimap").setView([56.090, 60.730], 14);

        L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 18 }).addTo(coachMiniMap);

        coachMiniLayer = L.layerGroup().addTo(coachMiniMap);

        runEmbeddedCoachDebrief();

    }, 100);



    document.getElementById("cz-run-btn").onclick = runEmbeddedCoachDebrief;

    const t0 = document.getElementById("cz-t0"), t1 = document.getElementById("cz-t1");

    t0.oninput = function () { document.getElementById("cz-t0-l").textContent = t0.value + "%"; };

    t1.oninput = function () { document.getElementById("cz-t1-l").textContent = t1.value + "%"; };

    t0.onchange = runEmbeddedCoachDebrief;

    t1.onchange = runEmbeddedCoachDebrief;

    document.getElementById("ch-st-add").onclick = async function () {

        const fn = document.getElementById("ch-st-name").value.trim();

        if (!fn) return;

        await apiJson("/api/v5/coach/students", { method: "POST", body: JSON.stringify({ full_name: fn, sail_number: document.getElementById("ch-st-sail").value, boat_class: document.getElementById("ch-st-cls").value }) });

        renderV5CoachZone();

    };

}



async function runEmbeddedCoachDebrief() {

    const sel = document.getElementById("cz-src");

    const box = document.getElementById("cz-metrics-box");

    if (!sel || !sel.value || !box) return;

    const t0 = Number(document.getElementById("cz-t0").value || 0);

    const t1 = Number(document.getElementById("cz-t1").value || 100);

    const data = sel.value.startsWith("LIVE:")

        ? await apiJson("/api/analytics/live/" + encodeURIComponent(sel.value.slice(5)) + "?trim_start=" + t0 + "&trim_end=" + t1)

        : await apiJson("/api/analytics/track/" + encodeURIComponent(sel.value.slice(5)), { method: "POST", body: JSON.stringify({ trim_start: t0, trim_end: t1 }) });

    if (!data.ok) { box.innerHTML = "<span class='hint-lbl'>" + (data.error || "Нет данных") + "</span>"; return; }



    if (coachMiniMap && coachMiniLayer) {

        coachMiniLayer.clearLayers();

        const pts = data.points || new Array();

        const maxS = Math.max(2, data.summary.max_kts || 8);

        for (let i = 1; i < pts.length; i++) {

            const r = Math.min(1, (pts[i].sog || 0) / maxS);

            const col = r > 0.72 ? "#22c55e" : (r > 0.42 ? "#eab308" : "#ef4444");

            L.polyline(new Array(new Array(pts[i - 1].lat, pts[i - 1].lon), new Array(pts[i].lat, pts[i].lon)), { color: col, weight: 4 }).addTo(coachMiniLayer);

        }

        ((data.maneuvers && data.maneuvers.tacks) || new Array()).forEach((t, idx) => {

            const bg = t.good ? "#0284c7" : "#dc2626";

            const ic = L.divIcon({ className: "", html: "<div style='background:" + bg + ";color:#fff;border:1px solid #fff;border-radius:50%;width:16px;height:16px;font-size:9px;font-weight:900;display:flex;align-items:center;justify-content:center;'>T</div>", iconSize: new Array(16, 16) });

            L.marker(new Array(t.lat, t.lon), { icon: ic }).bindPopup("<b>Оверштаг #" + (idx + 1) + "</b><br>" + t.note).addTo(coachMiniLayer);

        });

        if (pts.length > 1) coachMiniMap.fitBounds(L.latLngBounds(pts.map(p => new Array(p.lat, p.lon))), { padding: new Array(20, 20) });

    }



    const s = data.summary, tc = data.tacks_compare;

    const cards = (data.coach_cards || new Array()).map(c => "<div class='rrs-box' style='margin-bottom:5px;border-left-color:#f59e0b;font-size:11px;'><b>" + c.title + "</b><br>" + c.detail + "</div>").join("");

    box.innerHTML = "<div class='boat-metrics' style='margin-bottom:6px;'><div><span>ДИСТ.</span>" + s.distance_m + " м</div><div><span>СР. КМ/Ч</span>" + (s.avg_kts * 1.852).toFixed(1) + "</div><div><span>ПОВОРОТЫ</span>" + s.tacks + " T / " + s.gybes + " G</div><div><span>ПОТЕРИ</span>-" + s.lost_loa + " LOA</div></div>" +"" + cards + "Лев. галс: " + tc.port_pct + "% (" + tc.port_vmg + " уз VMG) · Прав: " + tc.stbd_pct + "% (" + tc.stbd_vmg + " уз VMG)" + buildPolarSvg(data.polar) + "";

}



async function logCoachSess(sid) {

    await apiJson("/api/v5/coach/training", { method: "POST", body: JSON.stringify({ student_id: sid, duration_min: 90, distance_km: 8.5 }) });

    renderV5CoachZone();

}



async function renderV5LockerZone() {

    const body = document.getElementById("v5-modal-body");

    const nData = await apiJson("/api/v5/notices/" + activeRegattaId);

    const nHtml = (nData.notices || new Array()).map(n => "<div class='rrs-box' style='margin-bottom:6px;'><b>" + n.created_at + " · " + n.title + ":</b> " + n.body_text + "</div>").join("") || "<span class='hint-lbl'>Объявлений пока нет.</span>";

    body.innerHTML = "<div style='display:grid;grid-template-columns:1.3fr 1fr;gap:14px;'>" +

        "<div class='panel-section'><h3>🎽 Раздевалка · Личный кабинет спортсмена</h3>" +

        "<div class='row-inline' style='margin-bottom:10px;'><input id='lk-q' class='dark-input' placeholder='Введите номер паруса (RUS 101), ФИО или ID ВФПС'><button class='btn btn-primary btn-sm' id='lk-search-btn'>Найти</button></div>" +

        "<div id='lk-res-box'><span class='hint-lbl'>Введите данные для просмотра заявок, протоколов и результатов.</span></div></div>" +

        "<div style='display:flex;flex-direction:column;gap:10px;'>" +

        "<div class='panel-section'><h3>📢 Официальная доска объявлений регаты</h3>" + nHtml + "</div>" +

        "<div class='panel-section'><h3>⚖️ Подать протест / заявление на исправление (ППГ Пр. 61)</h3>" +

        "<div class='row-inline' style='margin-bottom:6px;flex-wrap:wrap;gap:6px;'>" +

        "<input id='lk-pr-my' class='dark-input' style='width:105px;' placeholder='Ваш парус'>" +

        "<input id='lk-pr-opp' class='dark-input' style='width:105px;' placeholder='Ответчик / ГК'>" +

        "<select id='lk-pr-rule' class='dark-input' style='width:140px;'><option>Пр. 10 (Галсы)</option><option>Пр. 11 (Связанные)</option><option>Пр. 18 (Зона знака)</option><option>Пр. 62 (RDG)</option></select></div>" +

        "<textarea id='lk-pr-desc' class='dark-input' rows='2' placeholder='Кратко опишите инцидент на воде...' style='margin-bottom:6px;'></textarea>" +

        "<button class='btn btn-danger btn-sm' id='lk-pr-send'>📨 Отправить в Протестовый комитет</button></div></div></div>";

    document.getElementById("lk-pr-send").onclick = async function () {

        const my = document.getElementById("lk-pr-my").value.trim().toUpperCase();

        if (!my) return alert("Укажите ваш номер паруса!");

        await apiJson("/api/regattas/" + activeRegattaId + "/protests", { method: "POST", body: JSON.stringify({ protestor_sail: my, protestee_sail: document.getElementById("lk-pr-opp").value.trim().toUpperCase(), rule_cited: document.getElementById("lk-pr-rule").value, incident_desc: document.getElementById("lk-pr-desc").value, decision: "Подан спортсменом (Ожидает слушания)" }) });

        alert("Протест от паруса " + my + " зарегистрирован в Протестовом комитете!");

        document.getElementById("lk-pr-desc").value = "";

    };

    document.getElementById("lk-search-btn").onclick = async function () {

        const q = document.getElementById("lk-q").value.trim();

        const res = await apiJson("/api/v5/locker/search?q=" + encodeURIComponent(q));

        const rows = res.results || new Array();

        document.getElementById("lk-res-box").innerHTML = rows.length

            ? "<table class='sr-table'><thead><tr><th>Регата</th><th>Класс</th><th>Парус</th><th>Рулевой</th><th>Город</th><th>Статус</th></tr></thead><tbody>" +

              rows.map(r => "<tr><td>" + (r.regatta_name || "-") + "</td><td>" + (r.class_name || "-") + "</td><td><b>" + r.sail_number + "</b></td><td>" + r.helm_name + "</td><td>" + (r.city || "-") + "</td><td>" + r.status + "</td></tr>").join("") + "</tbody></table>"

            : "<span class='hint-lbl'>Записи не найдены.</span>";

    };

}



async function renderV5OrgZone() {

    const body = document.getElementById("v5-modal-body");

    const auth = await apiJson("/api/v5/auth/verify_pin", { method: "POST", body: JSON.stringify({ pin: "0001" }) });

    const cal = auth.calendar || new Array();

    const rows = cal.map(c => "<tr><td>" + c.date_start + " — " + c.date_end + "</td><td><b>" + c.title + "</b></td><td>" + c.place + "</td><td>" + c.classes_info + "</td><td>" + c.rank_level + "</td><td>" + c.organizer + "</td></tr>").join("");

    body.innerHTML = "<div class='panel-section'><h3>🏢 Организаторская · Официальный календарь соревнований ВФПС</h3>" +

        "<table class='sr-table'><thead><tr><th>Сроки</th><th>Наименование соревнования</th><th>Место проведения</th><th>Классы яхт</th><th>Ранг</th><th>Проводящая организация</th></tr></thead><tbody>" + rows + "</tbody></table></div>";

}



setTimeout(function () {

    mountV5TopNav();

    initRulerByDoubleRightClick();

    setInterval(updateMiniEfirFeed, 1500);

}, 700);



function printOfficialNotice(idx) {

    const n = (window._lastNoticesList || new Array())[idx];

    if (!n) return;

    const w = window.open("", "_blank", "width=760,height=600");

    w.document.write("<html><head><meta charset='utf-8'><title>Бланк объявления</title></head><body style='font-family:Times New Roman,serif;padding:30px;'><h3 style='text-align:center;border-bottom:2px solid #000;padding-bottom:8px;'>ОФИЦИАЛЬНОЕ ОБЪЯВЛЕНИЕ ГОНОЧНОГО КОМИТЕТА</h3><p><b>Время публикации:</b> " + n.created_at + "</p><p><b>Тема:</b> " + n.title + "</p><div style='border:1px solid #333;padding:16px;margin:16px 0;font-size:16px;min-height:100px;'>" + n.body_text + "</div><p style='margin-top:30px;'>Председатель ГК ______________________ &nbsp;&nbsp;&nbsp;&nbsp; Главный секретарь ______________________</p><script>window.print();<\/script></body></html>");

    w.document.close();

}



function drawPkDiagram(rule) {

    const el = document.getElementById("pk-svg-box");

    if (!el) return;

    el.innerHTML = "<svg width='200' height='110' viewBox='0 0 200 110'><text x='100' y='12' fill='#38bdf8' font-size='9' text-anchor='middle'>↓ ВЕТЕР · " + rule + " (1→5)</text>" +

        "<polygon points='45,85 52,70 59,85' fill='#3b82f6' opacity='0.35'/><polygon points='70,68 77,53 84,68' fill='#3b82f6' opacity='0.65'/><polygon points='95,52 102,37 109,52' fill='#3b82f6' stroke='#fff'/>" +

        "<polygon points='155,85 148,70 141,85' fill='#facc15' opacity='0.35'/><polygon points='130,68 123,53 116,68' fill='#facc15' opacity='0.65'/><polygon points='108,52 101,37 94,52' fill='#facc15' stroke='#fff'/></svg>";

}



async function saveV5Alert(code, patch) {

    await apiJson("/api/v5/slesarka/alerts/" + encodeURIComponent(code), { method: "PATCH", body: JSON.stringify(patch) });

}

function evalSmartRegattaAlerts(rm) {

    const out = new Array(), boats = Object.values((lastState && lastState.boats) || {});

    const rc = (lastState && lastState.race) || {}, nowSec = Date.now() / 1000;

    let ocsCnt = 0;

    boats.forEach(b => {

        const t = b.telemetry || {}, heel = Math.abs(Number(t.heel || 0)), sog = Number(t.sog || 0), bat = Number(b.battery || 100);

        if (rm.CAPSIZE && rm.CAPSIZE.enabled && heel >= rm.CAPSIZE.threshold_val) out.push(rm.CAPSIZE.template_text.replace("{sail}", b.sail_number).replace("{cls}", b.boat_class));

        if (rm.NO_WAY && rm.NO_WAY.enabled && rc.race_status === "RACING" && sog < rm.NO_WAY.threshold_val) out.push(rm.NO_WAY.template_text.replace("{sail}", b.sail_number).replace("{val}", rm.NO_WAY.threshold_val));

        if (rm.SIGNAL_LOST && rm.SIGNAL_LOST.enabled && (nowSec - Number(b.last_seen || nowSec)) > rm.SIGNAL_LOST.threshold_val) out.push(rm.SIGNAL_LOST.template_text.replace("{sail}", b.sail_number).replace("{val}", rm.SIGNAL_LOST.threshold_val).replace("{bat}", bat));

        if (rm.BOUNDARY_BREACH && rm.BOUNDARY_BREACH.enabled && b.boundary_violation) out.push(rm.BOUNDARY_BREACH.template_text.replace("{sail}", b.sail_number));

        if (b.auto_ocs_flag) { ocsCnt++; if (rm.OCS_UNRESOLVED && rm.OCS_UNRESOLVED.enabled) out.push(rm.OCS_UNRESOLVED.template_text.replace("{sail}", b.sail_number)); }

    });

    if (rm.GENERAL_RECALL_HINT && rm.GENERAL_RECALL_HINT.enabled && boats.length > 0 && (ocsCnt / boats.length * 100) > rm.GENERAL_RECALL_HINT.threshold_val) {

        out.push(rm.GENERAL_RECALL_HINT.template_text.replace("{val}", rm.GENERAL_RECALL_HINT.threshold_val));

    }

    return out;

}



async function renderSlesarkaPaneExtra(pane) {

    if (activeSlesarkaTab === "alerts") {

        const alData = await apiJson("/api/v5/slesarka/alerts").catch(() => ({ rules: new Array() }));

        window._v5AlertRules = alData.rules || new Array();

        const rows = window._v5AlertRules.map(r => "<tr><td>" + r.category + "</td><td><b>" + r.title + "</b></td><td><input class='dark-input' style='width:65px;padding:2px 4px;' type='number' step='0.1' value='" + r.threshold_val + "' onchange=\"saveV5Alert('" + r.code + "',{threshold_val:Number(this.value)})\"> " + r.unit + "</td><td><input class='dark-input' style='padding:2px 6px;font-size:11px;' value='" + r.template_text.replace(/'/g, "&#39;") + "' onchange=\"saveV5Alert('" + r.code + "',{template_text:this.value})\"></td><td><input type='checkbox' " + (r.enabled ? "checked" : "") + " onchange=\"saveV5Alert('" + r.code + "',{enabled:this.checked})\"></td></tr>").join("");

        pane.innerHTML = "<div class='panel-section'><h3>🚨 Диспетчер 14 тревожных оповещений и правил ППГ</h3><table class='sr-table'><thead><tr><th>Категория</th><th>Правило</th><th>Порог</th><th>Текст плашки</th><th>Вкл</th></tr></thead><tbody>" + rows + "</tbody></table></div>";

    } else if (activeSlesarkaTab === "consts") {

        const stData = await apiJson("/api/v5/slesarka/settings");

        const sRows = (stData.settings || new Array()).map(s => "<tr><td><b>" + s.label + "</b><br><span class='hint-lbl'>" + s.key + "</span></td><td><input class='dark-input' style='width:140px;' value='" + s.val + "' onchange=\"apiJson('/api/v5/slesarka/settings/" + s.key + "',{method:'PATCH',body:JSON.stringify({val:this.value})})\"> " + s.unit + "</td></tr>").join("");

        pane.innerHTML = "<div class='panel-section'><h3>⚙️ Системные константы и Конфигурация ядра</h3><table class='sr-table'><thead><tr><th>Параметр</th><th>Значение</th></tr></thead><tbody>" + sRows + "</tbody></table></div>";

    } else {

        const bkData = await apiJson("/api/v5/slesarka/backups").catch(() => ({ backups: new Array() }));

        const stData = await apiJson("/api/v5/slesarka/settings").catch(() => ({ todos: new Array() }));

        const bkList = (bkData.backups || new Array()).map(b => "<div style='display:flex;justify-content:space-between;padding:4px 0;border-bottom:1px solid #1e293b;font-size:11px;'><span>" + b.name + " (" + b.size_kb + " КБ)</span><button class='btn btn-warning btn-xs' onclick=\"restoreV5Backup('" + b.name + "')\">⏪ Восстановить</button></div>").join("");

        const tdList = (stData.todos || new Array()).map(t => "<div style='padding:4px 0;border-bottom:1px solid #1e293b;font-size:11px;'>• <b>" + t.created_at + ":</b> " + t.text + "</div>").join("");

        pane.innerHTML = "<div class='panel-section' style='margin-bottom:10px;'><h3>🗄️ Инспектор БД SQLite (Двойной клик по ячейке — редактировать)</h3><div class='row-inline' style='margin-bottom:8px;'><select id='sl-db-tbl' class='dark-input' style='width:200px;'><option value='entries'>entries (Участники)</option><option value='regattas'>regattas (Регаты)</option><option value='races'>races (Гонки)</option><option value='race_protocols'>race_protocols (Протоколы)</option><option value='protest_forms'>protest_forms (Протесты ПК)</option><option value='measurements'>measurements (Обмер)</option><option value='access_pins'>access_pins (Паспорта)</option></select><button class='btn btn-primary btn-xs' onclick='inspectV5DbTable()'>Открыть таблицу</button></div><div id='sl-db-view' style='overflow-x:auto;max-height:200px;font-size:11px;'></div></div>" +

            "<div style='display:grid;grid-template-columns:1fr 1fr;gap:10px;'><div class='panel-section'><h3>💾 Резервные копии БД (backups/)</h3><button class='btn btn-success btn-xs' style='margin-bottom:6px;' onclick=\"apiJson('/api/v5/slesarka/backup',{method:'POST'}).then(()=>openV5SlesarkaModal('db'))\">+ Создать снимок БД сейчас</button>" + (bkList || "<span class='hint-lbl'>Снимков пока нет</span>") + "</div>" +

            "<div class='panel-section'><h3>📝 Бэклог («Ещё не сделано»)</h3><div class='row-inline' style='margin-bottom:6px;'><input id='sl-todo-inp' class='dark-input' placeholder='Записать идею / задачу...'><button class='btn btn-primary btn-xs' onclick='addV5Todo()'>+</button></div>" + tdList + "</div></div>";

        inspectV5DbTable();

    }

}

async function inspectV5DbTable() {

    const tblEl = document.getElementById("sl-db-tbl"), box = document.getElementById("sl-db-view");

    if (!tblEl || !box) return;

    const tbl = tblEl.value, res = await apiJson("/api/v5/slesarka/db/" + tbl);

    const rows = res.rows || new Array();

    if (!rows.length) { box.innerHTML = "<span class='hint-lbl'>Таблица пуста</span>"; return; }

    const cols = Object.keys(rows[0]).slice(0, 9);

    box.innerHTML = "<table class='sr-table'><thead><tr>" + cols.map(c => "<th>" + c + "</th>").join("") + "</tr></thead><tbody>" + rows.map(r => "<tr>" + cols.map(c => "<td ondblclick=\"editDbCellInline('" + tbl + "'," + (r.id || 0) + ",'" + c + "',this)\" title='Двойной клик для правки'>" + String(r[c] ?? "") + "</td>").join("") + "</tr>").join("") + "</tbody></table>";

}

async function editDbCellInline(tbl, rowId, col, td) {

    if (!rowId || col === "id") return;

    const nv = prompt("Редактирование " + tbl + "." + col + " (ID " + rowId + "):", td.textContent);

    if (nv === null) return;

    await apiJson("/api/v5/slesarka/db/" + tbl + "/" + rowId, { method: "PATCH", body: JSON.stringify({ col: col, val: nv }) });

    td.textContent = nv;

}

async function restoreV5Backup(name) {

    if (!confirm("Восстановить БД из снимка " + name + "?")) return;

    await apiJson("/api/v5/slesarka/backups/restore", { method: "POST", body: JSON.stringify({ name: name }) });

    alert("База данных восстановлена из " + name + "!");

}

async function addV5Todo() {

    const inp = document.getElementById("sl-todo-inp");

    if (!inp || !inp.value.trim()) return;

    await apiJson("/api/v5/slesarka/todo", { method: "POST", body: JSON.stringify({ text: inp.value.trim() }) });

    openV5SlesarkaModal("db");

}

function buildMiniEfirHtml() {

    return "<div class='slesarka-mini-efir' id='sl-miniefir-box'><div id='sl-miniefir-hdr' style='background:#1e293b;padding:5px 8px;font-size:11px;font-weight:700;display:flex;justify-content:space-between;cursor:move;'><span>📺 Слесарка-ЭФИР (тяните шапку)</span><div><button class='btn btn-secondary btn-xs' onclick='toggleMiniEfirShade()' title='Свернуть/Развернуть'>—</button></div></div><div id='sl-miniefir-body' style='padding:8px;font-size:11px;overflow-y:auto;flex:1;'></div></div>";

}

function toggleMiniEfirShade() {

    const box = document.getElementById("sl-miniefir-box"), bd = document.getElementById("sl-miniefir-body");

    if (!box) return;

    if (box.classList.contains("hidden")) { box.classList.remove("hidden"); return; }

    const shaded = bd && bd.style.display === "none";

    if (bd) bd.style.display = shaded ? "block" : "none";

    box.style.height = shaded ? "200px" : "30px";

}

function initDraggableMiniEfir() {

    const box = document.getElementById("sl-miniefir-box"), hdr = document.getElementById("sl-miniefir-hdr");

    if (!box || !hdr || hdr.dataset.bound) return;

    hdr.dataset.bound = "1";

    let drag = false, ox = 0, oy = 0;

    hdr.onmousedown = function (e) { drag = true; const r = box.getBoundingClientRect(); ox = e.clientX - r.left; oy = e.clientY - r.top; e.preventDefault(); };

    window.addEventListener("mousemove", function (e) { if (!drag) return; box.style.left = Math.max(0, e.clientX - ox) + "px"; box.style.top = Math.max(0, e.clientY - oy) + "px"; box.style.right = "auto"; box.style.bottom = "auto"; });

    window.addEventListener("mouseup", function () { drag = false; });

}

function showIncidentOnMainMap(sailA, sailB) {

    switchV5MainSection("efir");

    rulerLayer.clearLayers();

    const boats = Object.values((lastState && lastState.boats) || {});

    const bA = boats.find(b => (b.sail_number || "").toUpperCase() === sailA);

    const bB = boats.find(b => (b.sail_number || "").toUpperCase() === sailB);

    const drawSide = function (b, col, roleLbl) {

        if (!b || !b.telemetry || !b.telemetry.lat) return;

        const tr = (boatTrails[b.client_id] || new Array()).slice(-35);

        if (tr.length > 1) L.polyline(tr, { color: col, weight: 4.5, opacity: 0.9 }).addTo(rulerLayer);

        L.circleMarker([b.telemetry.lat, b.telemetry.lon], { radius: 16, color: col, weight: 3, fillOpacity: 0.25 }).bindTooltip(roleLbl + ": " + b.sail_number, { permanent: true }).addTo(rulerLayer);

    };

    drawSide(bA, "#3b82f6", "Истец");

    drawSide(bB, "#facc15", "Ответчик");

    let detail = sailA + " vs " + sailB;

    if (bA && bB && bA.telemetry && bB.telemetry) {

        const dM = haversineM(bA.telemetry.lat, bA.telemetry.lon, bB.telemetry.lat, bB.telemetry.lon);

        const loa = BOAT_LOA_MAP[bA.boat_class] || 2.31;

        L.circle([bB.telemetry.lat, bB.telemetry.lon], { radius: 3 * loa, color: "#ef4444", weight: 2, dashArray: "4,4", fillOpacity: 0.08 }).addTo(rulerLayer);

        detail += " · Дист: " + dM.toFixed(1) + " м (" + (dM / loa).toFixed(1) + " LOA)";

    }

    const target = bA || bB;

    if (target && target.telemetry && target.telemetry.lat) {

        map.setView([target.telemetry.lat, target.telemetry.lon], 18);

        pushBroadcastCard("ПК · РЕКОНСТРУКЦИЯ ТРЕКА", detail, "penalty");

    }

}

function printPkCaseForm(idx) {

    const p = (window._pkCases || new Array())[idx];

    if (!p) return;

    const w = window.open("", "_blank", "width=800,height=700");

    const doc = w.document;

    doc.body.style.cssText = "font-family:Times New Roman,serif;padding:28px;color:#000;";

    const addLine = function (tag, txt, css) {

        const el = doc.createElement(tag);

        el.textContent = txt;

        if (css) el.style.cssText = css;

        doc.body.appendChild(el);

    };

    addLine("h3", "БЛАНК ПРОТЕСТА / РАССМОТРЕНИЯ №" + p.id + " (ППГ 2025–2028)", "text-align:center;border-bottom:2px solid #000;padding-bottom:6px;");

    addLine("p", "Тип: " + (p.case_type || "Протест") + " | Гонка: " + p.race_name + " | Подан: " + (p.submitted_at || "-"));

    addLine("p", "Истец: " + p.protestor_sail + " | Ответчик: " + p.protestee_sail + " | Информирование: " + (p.hail_info || "-"));

    addLine("p", "Свидетели: " + (p.witnesses || "-") + " | Применённое правило: " + p.rule_cited);

    addLine("div", "Описание инцидента: " + (p.incident_desc || "-"), "border:1px solid #333;padding:10px;margin:10px 0;");

    addLine("div", "Установленные факты ПК: " + (p.facts_found || "-"), "border:1px solid #333;padding:10px;margin:10px 0;");

    addLine("p", "РЕШЕНИЕ ПРОТЕСТОВОГО КОМИТЕТА: " + p.decision, "font-weight:bold;font-size:15px;");

    addLine("p", "Председатель Протестового комитета ______________________ / " + (v5AuthSession.user ? v5AuthSession.user.full_name : "") + " /", "margin-top:30px;");

    w.print();

}

function printPkSummaryReport() {

    const list = window._pkCases || new Array();

    const w = window.open("", "_blank", "width=820,height=650");

    const doc = w.document;

    doc.body.style.cssText = "font-family:Times New Roman,serif;padding:28px;color:#000;";

    const h = doc.createElement("h3");

    h.textContent = "ОТЧЁТ ПРЕДСЕДАТЕЛЯ ПРОТЕСТОВОГО КОМИТЕТА ВФПС (Рассмотрено дел: " + list.length + ")";

    h.style.cssText = "text-align:center;border-bottom:2px solid #000;padding-bottom:6px;";

    doc.body.appendChild(h);

    list.forEach(p => {

        const row = doc.createElement("p");

        row.textContent = "Дело #" + p.id + " | " + p.race_name + " | " + p.protestor_sail + " vs " + p.protestee_sail + " | " + p.rule_cited + " -> " + p.decision;

        row.style.borderBottom = "1px solid #ccc";

        doc.body.appendChild(row);

    });

    const sign = doc.createElement("p");

    sign.textContent = "Председатель ПК ______________________";

    sign.style.marginTop = "30px";

    doc.body.appendChild(sign);

    w.print();

}



let hudDragEnabled = false;

function toggleHudDragMode() {

    hudDragEnabled = !hudDragEnabled;

    const btn = document.getElementById("sl-drag-hud-btn");

    if (btn) btn.textContent = hudDragEnabled ? "✔ Готово (Зафиксировать плашки)" : "✋ Включить перетаскивание плашек в Эфире";

    if (hudDragEnabled) switchV5MainSection("efir");

    applySavedHudPositions();

}

function toggleUiWidget(sel, show) {

    document.querySelectorAll(sel).forEach(el => { el.style.display = show ? "" : "none"; });

}

function resetHudPositions() {

    localStorage.removeItem("parus_hud_pos");

    location.reload();

}

function applySavedHudPositions() {

    const saved = JSON.parse(localStorage.getItem("parus_hud_pos") || "{}");

    [".sailgp-hud-top", "#cam-3d-badge", "#broadcast-cards"].forEach(sel => {

        const el = document.querySelector(sel);

        if (!el) return;

        if (saved[sel]) {

            el.style.left = saved[sel].left;

            el.style.top = saved[sel].top;

            el.style.right = "auto";

            el.style.bottom = "auto";

        }

        el.style.outline = hudDragEnabled ? "2px dashed #facc15" : "";

        el.style.cursor = hudDragEnabled ? "move" : "";

        if (!el.dataset.dragBound) {

            el.dataset.dragBound = "1";

            let dragging = false, ox = 0, oy = 0;

            el.addEventListener("mousedown", function (e) {

                if (!hudDragEnabled) return;

                dragging = true;

                const r = el.getBoundingClientRect();

                ox = e.clientX - r.left;

                oy = e.clientY - r.top;

                e.preventDefault();

            });

            window.addEventListener("mousemove", function (e) {

                if (!dragging) return;

                el.style.left = Math.max(0, e.clientX - ox) + "px";

                el.style.top = Math.max(0, e.clientY - oy) + "px";

                el.style.right = "auto";

                el.style.bottom = "auto";

            });

            window.addEventListener("mouseup", function () {

                if (!dragging) return;

                dragging = false;

                const cur = JSON.parse(localStorage.getItem("parus_hud_pos") || "{}");

                cur[sel] = { left: el.style.left, top: el.style.top };

                localStorage.setItem("parus_hud_pos", JSON.stringify(cur));

            });

        }

    });

}

setTimeout(applySavedHudPositions, 900);



const _alertCooldown = {};

async function runSmartJudgeWatchdog() {

    if (!lastState || !lastState.boats) return;

    if (!window._v5AlertRules || !window._v5AlertRules.length) {

        const res = await apiJson("/api/v5/slesarka/alerts").catch(() => ({ rules: new Array() }));

        window._v5AlertRules = res.rules || new Array();

    }

    const rm = {};

    (window._v5AlertRules || new Array()).forEach(r => { rm[r.code] = r; });

    const alerts = evalSmartRegattaAlerts(rm);

    const now = Date.now();

    alerts.forEach(msg => {

        if (!_alertCooldown[msg] || (now - _alertCooldown[msg]) > 35000) {

            _alertCooldown[msg] = now;

            pushBroadcastCard("🧠 СУДЕЙСКИЙ СОВЕТНИК", msg, "penalty");

        }

    });

    const stBox = document.getElementById("sl-sensors-table");

    if (stBox) {

        const boats = Object.values(lastState.boats || {});

        stBox.innerHTML = boats.length

            ? "<table class='sr-table'><thead><tr><th>Парус</th><th>Класс</th><th>Рулевой</th><th>Скор.</th><th>Курс</th><th>Крен</th><th>АКБ</th><th>Статус</th></tr></thead><tbody>" +

              boats.map(b => {

                  const t = b.telemetry || {};

                  return "<tr><td><b>" + b.sail_number + "</b></td><td>" + b.boat_class + "</td><td>" + (b.helm_name || "-") + "</td><td>" + ((t.sog || 0) * 1.852).toFixed(1) + " км/ч</td><td>" + Math.round(t.cog || 0) + "°</td><td>" + Math.round(t.heel || 0) + "°</td><td>" + (b.battery || 100) + "%</td><td>" + (b.auto_ocs_flag || "OK") + "</td></tr>";

              }).join("") + "</tbody></table>"

            : "<span class='hint-lbl'>Активных устройств на воде нет.</span>";

    }

}

setInterval(runSmartJudgeWatchdog, 3000);



(function(){ const s = document.createElement("script"); s.src = "/v5_su_panel.js?v=5"; document.body.appendChild(s); })();



(function(){ const s = document.createElement("script"); s.src = "/v5_measurer.js?v=5"; document.body.appendChild(s); })();



(function(){ const s = document.createElement("script"); s.src = "/v5_secretary_vfps.js?v=5"; document.body.appendChild(s); })();



(function(){ const s = document.createElement("script"); s.src = "/v5_broadcast_fx.js?v=5"; document.body.appendChild(s); })();



let topBarMounted = false;

let serverStartTime = Date.now();

function mountV5TopBarLive() {

  if (topBarMounted) return; topBarMounted = true;

  const tb = document.getElementById('v5-topbar'); if (!tb) return;

  document.querySelectorAll('#v5-nav-efir, #v5-nav-regatta, #v5-nav-office, #v5-nav-slesarka').forEach(function(b) {

    if (b && b.parentElement && b.parentElement.id !== 'v5-topbar') tb.insertBefore(b, tb.querySelector('#tb-regatta'));

  });

}

function updateTopBarFromState() {

  if (typeof lastState === 'undefined' || !lastState) return;

  const st = lastState.race || lastState;

  const regEl = document.getElementById('tb-regatta');

  const raceEl = document.getElementById('tb-race');

  const windEl = document.getElementById('tb-wind');

  const timerEl = document.getElementById('tb-timer');

  const flagEl = document.getElementById('tb-flag');

  const critEl = document.getElementById('tb-crit');

  const warnEl = document.getElementById('tb-warn-n');

  const userEl = document.getElementById('tb-user');

  if (regEl) regEl.textContent = (lastState.regatta && lastState.regatta.name) || 'Регата #1';

  if (raceEl) raceEl.textContent = 'Гонка ' + ((st && st.race_number) || 1) + '/' + (lastState.races_count || '?');

  if (windEl) windEl.textContent = Math.round(st.wind_dir_deg || 0) + '° ' + (st.wind_speed_kts || 0).toFixed(1) + ' уз';

  if (timerEl) {

    if (st.start_timestamp > 0 && st.race_status !== 'FINISHED') {

      const rem = Math.max(0, st.start_timestamp - Date.now() / 1000);

      const m = Math.floor(rem / 60); const s = Math.floor(rem % 60);

      timerEl.textContent = (m < 10 ? '0' : '') + m + ':' + (s < 10 ? '0' : '') + s;

      timerEl.style.color = rem < 30 ? '#ef4444' : '#fde047';

    } else { timerEl.textContent = '00:00'; timerEl.style.color = '#4ade80'; }

  }

  if (flagEl) {

    const f = (st.prep_flag || 'P').toUpperCase();

    const cols = {'P':'#22c55e','I':'#f59e0b','Z':'#ef4444','U':'#a855f7','BLACK':'#94a3b8'};

    flagEl.textContent = f; flagEl.style.color = cols[f] || '#22c55e'; flagEl.style.borderColor = cols[f] || '#22c55e';

  }

  if (critEl && warnEl) {

    let cc = 0, wc = 0;

    Object.values(lastState.boats || {}).forEach(function(b) {

      if (Math.abs(Number((b.telemetry && b.telemetry.heel) || 0)) >= 75) cc++;

      if (b.boundary_violation) wc++;

    });

    critEl.textContent = cc; warnEl.textContent = wc;

  }

  if (userEl && typeof v5AuthSession !== 'undefined') {

    userEl.textContent = (v5AuthSession.verified && v5AuthSession.user) ? ('👤 ' + v5AuthSession.user.pin_code + ' ' + v5AuthSession.user.full_name) : '👤 Войдите по PIN';

  }

  const fWs = document.getElementById('f-ws-n'); if (fWs) fWs.textContent = Object.keys(lastState.boats || {}).length;

  const fPts = document.getElementById('f-pts-n'); if (fPts) fPts.textContent = lastState.total_trail_points || 0;

}

function updateFooterUptime() {

  const el = document.getElementById('f-uptime'); if (!el) return;

  const sec = Math.floor((Date.now() - serverStartTime) / 1000);

  const h = Math.floor(sec / 3600); const m = Math.floor((sec % 3600) / 60); const s = sec % 60;

  el.textContent = (h < 10 ? '0' : '') + h + ':' + (m < 10 ? '0' : '') + m + ':' + (s < 10 ? '0' : '') + s;

}

setTimeout(function(){ mountV5TopBarLive(); setInterval(updateTopBarFromState, 1000); setInterval(updateFooterUptime, 1000); }, 800);

function openV5OfficeAsPanel(zone) {

  if (typeof activeOfficeZone !== 'undefined') activeOfficeZone = zone || activeOfficeZone;

  const sbEl = document.querySelector('.sidebar'); if (!sbEl) return;

  sbEl.style.width = '420px'; sbEl.style.minWidth = '420px';

  if (!document.getElementById('v5-office-panel-hdr')) {

    const p = document.createElement('div'); p.id = 'v5-office-panel';

    p.style.cssText = 'width:100%;height:100%;display:flex;flex-direction:column;overflow:hidden;';

    p.innerHTML = "<div id='v5-office-panel-hdr' style='padding:8px 12px;background:#111827;border-bottom:1px solid #1e293b;'></div><div id='v5-office-panel-tabs' style='padding:4px 8px;background:#090d16;border-bottom:1px solid #1e293b;'></div><div id='v5-office-panel-body' style='flex:1;overflow-y:auto;padding:8px;'></div>";

    sbEl.appendChild(p);

  }

  const cj = (typeof v5AuthSession !== 'undefined' && v5AuthSession.verified && v5AuthSession.user) ? (' · ' + v5AuthSession.user.full_name) : '';

  document.getElementById('v5-office-panel-hdr').innerHTML = '<b>🏛 ОФИС ' + cj + "</b> <button class='btn btn-danger btn-xs' style='float:right;' onclick='closeOfficePanel()'>✕</button>";

  const zs = new Array({id:'judge',label:'⚖ Судейка'},{id:'coach',label:'🎓 Тренерская'},{id:'locker',label:'🏁 Раздевалка'},{id:'org',label:'🏢 Организаторская'});

  const curZ = (typeof activeOfficeZone !== 'undefined') ? activeOfficeZone : 'judge';

  document.getElementById('v5-office-panel-tabs').innerHTML = zs.map(function(z){ return "<button class='otab-btn " + (curZ === z.id ? 'active' : '') + "' onclick='openV5OfficeAsPanel(\"" + z.id + "\")'>" + z.label + '</button>'; }).join('');

  const ob = document.getElementById('v5-office-panel-body');

  if (curZ === 'judge' && typeof renderV5JudgeZoneIn === 'function') renderV5JudgeZoneIn(ob);

  else if (curZ === 'coach' && typeof renderV5CoachZoneIn === 'function') renderV5CoachZoneIn(ob);

  else if (curZ === 'locker' && typeof renderV5LockerZoneIn === 'function') renderV5LockerZoneIn(ob);

  else if (typeof renderV5OrgZoneIn === 'function') renderV5OrgZoneIn(ob);

}

function closeOfficePanel() {

  const sbEl = document.querySelector('.sidebar'); if (sbEl) { sbEl.style.width = ''; sbEl.style.minWidth = ''; }

  const p = document.getElementById('v5-office-panel'); if (p) p.remove();

  if (typeof switchTab === 'function') switchTab('live');

}



let ribbonCollapsed = true;

function toggleRibbon() {

  ribbonCollapsed = !ribbonCollapsed;

  const rb = document.getElementById('v5-bottom-ribbon'); const btn = document.getElementById('rb-toggle');

  const mA = document.querySelector('.map-container') || document.getElementById('map');

  if (!rb || !btn) return;

  if (ribbonCollapsed) { rb.classList.add('collapsed'); btn.textContent = '▼ Развернуть'; if (mA) { mA.classList.remove('main-area-with-ribbon'); mA.classList.add('main-area-ribbon-collapsed'); } }

  else { rb.classList.remove('collapsed'); btn.textContent = '▲ Свернуть'; if (mA) { mA.classList.remove('main-area-ribbon-collapsed'); mA.classList.add('main-area-with-ribbon'); } }

}

function updateLeaderboardRibbon() {

  const body = document.getElementById('rb-body'); const title = document.getElementById('rb-title');

  if (!body || typeof lastState === 'undefined' || !lastState) return;

  const raw = Object.values(lastState.boats || {});

  const boats = (typeof rankFleet === 'function') ? rankFleet(raw) : raw;

  if (ribbonCollapsed) {

    const top3 = boats.slice(0, 3).map(function(b, i){ return '#' + (i + 1) + ' ' + b.sail_number + ' (' + ((b.telemetry && b.telemetry.sog) || 0).toFixed(1) + ' уз)'; }).join('  |  ');

    if (title) title.textContent = 'Лидерборд: ' + (top3 || 'нет яхт на воде'); return;

  }

  if (title) title.textContent = 'Лидерборд (' + boats.length + ' яхт)';

  if (!boats.length) { body.innerHTML = "<span style='color:#94a3b8;'>Нет яхт на воде</span>"; return; }

  body.innerHTML = boats.slice(0, 12).map(function(b, i) {

    const sog = ((b.telemetry && b.telemetry.sog) || 0).toFixed(1);

    const heel = ((b.telemetry && b.telemetry.heel) || 0);

    const hc = Math.abs(heel) >= 75 ? 'var(--color-capsize)' : (Math.abs(heel) >= 15 ? 'var(--color-alert-warn)' : 'var(--color-opt)');

    return "<div style='display:flex;gap:8px;padding:2px 0;border-bottom:1px solid #1e293b;'>" +

      "<span style='width:24px;font-weight:800;color:var(--color-gold);'>" + (i + 1) + '</span>' +

      "<span style='width:65px;font-weight:700;'>" + b.sail_number + '</span>' +

      "<span style='width:110px;'>" + (b.helm_name || '-') + '</span>' +

      "<span style='width:55px;color:#4ade80;'>" + sog + ' уз</span>' +

      "<span style='width:45px;color:" + hc + ";'>" + heel + '°</span></div>';

  }).join('');

}

const PPG_TIPS = {'OCS':'OCS: Фальстарт (Пр. 30.1). Штраф N+1.','ZFP':'ZFP: 20% штраф по Пр. 30.2 (округление до 0.1).','UFD':'UFD: Дисквалификация по Пр. 30.3 (N+1).','BFD':'BFD: Чёрный флаг Пр. 30.4 (N+1, не выбрасывается).','NSC':'NSC: Нарушение дистанции Пр. 28 (N+1).','DNF':'DNF: Не финишировал (N+1).','DSQ':'DSQ: Дисквалификация (N+1).','DNE':'DNE: Неисключаемая дисквалификация Пр. 2/69.','RDG':'RDG: Исправление результата Пр. 61.4 / А9.','DPI':'DPI: Штраф по усмотрению ПК.','SCP':'SCP: Штрафные очки Пр. 44.3.','TLE':'TLE: Превышение контрольного времени.'};

function bindTooltips() {

  document.querySelectorAll('[data-ppg]').forEach(function(el) {

    const code = el.getAttribute('data-ppg'); const tip = PPG_TIPS[code]; if (!tip) return;

    el.addEventListener('mouseenter', function(e) {

      let tt = document.getElementById('v5-tip-' + code);

      if (!tt) { tt = document.createElement('div'); tt.id = 'v5-tip-' + code; tt.className = 'v5-tooltip'; tt.innerHTML = "<div class='tt-title'>" + code + "</div><div class='tt-body'>" + tip + '</div>'; document.body.appendChild(tt); }

      tt.style.display = 'block'; tt.style.left = (e.pageX + 12) + 'px'; tt.style.top = (e.pageY - 10) + 'px';

    });

    el.addEventListener('mouseleave', function() { const tt = document.getElementById('v5-tip-' + code); if (tt) tt.style.display = 'none'; });

  });

}

function showFirstRunScreen() {

  if (localStorage.getItem('parus_firstrun_done') || document.getElementById('firstrun-overlay')) return;

  const fr = document.createElement('div'); fr.id = 'firstrun-overlay';

  fr.style.cssText = 'position:fixed;inset:0;background:rgba(9,13,22,0.96);z-index:5000;display:flex;align-items:center;justify-content:center;';

  fr.innerHTML = "<div style='background:#111827;border:2px solid #38bdf8;border-radius:16px;padding:28px 36px;max-width:500px;color:#e2e8f0;text-align:center;'><h2 style='margin:0 0 8px;font-size:22px;color:#fde047;'>🎯 PaRUS v5.0</h2><p style='margin:0 0 18px;font-size:13px;color:#94a3b8;'>Судейский терминал, телеметрия и документооборот ВФПС</p><div style='text-align:left;font-size:13px;line-height:1.9;'><div style='padding:10px;background:#090d16;border:1px solid #1e293b;border-radius:8px;margin-bottom:8px;cursor:pointer;' onclick='firstrunAction(\"judge\")'>👑 <b>Создать регату (Главный судья)</b><br><span style='color:#94a3b8;font-size:11px;'>Введите PIN 0001 для управления регатой</span></div><div style='padding:10px;background:#090d16;border:1px solid #1e293b;border-radius:8px;margin-bottom:8px;cursor:pointer;' onclick='firstrunAction(\"coach\")'>🎓 <b>Войти как тренер</b><br><span style='color:#94a3b8;font-size:11px;'>PIN 0002 для тренировки и дебрифинга</span></div><div style='padding:10px;background:#090d16;border:1px solid #1e293b;border-radius:8px;margin-bottom:8px;cursor:pointer;' onclick='firstrunAction(\"efir\")'>📡 <b>Открыть Эфир (без PIN)</b><br><span style='color:#94a3b8;font-size:11px;'>Карта, яхты, ветер в реальном времени</span></div></div><button style='margin-top:10px;padding:8px 20px;background:#1e293b;border:1px solid #475569;color:#cbd5e1;border-radius:6px;cursor:pointer;' onclick='closeFirstRun()'>Закрыть и перейти к карте</button></div>";

  document.body.appendChild(fr);

}

function firstrunAction(act) { closeFirstRun(); if (act === 'judge') { if (typeof switchV5MainSection === 'function') switchV5MainSection('office'); openV5OfficeAsPanel('judge'); } else if (act === 'coach') { if (typeof switchV5MainSection === 'function') switchV5MainSection('office'); openV5OfficeAsPanel('coach'); } else if (act === 'efir' && typeof switchV5MainSection === 'function') switchV5MainSection('efir'); }

function closeFirstRun() { localStorage.setItem('parus_firstrun_done', '1'); const fr = document.getElementById('firstrun-overlay'); if (fr) fr.remove(); }

setTimeout(function(){ const btn = document.getElementById('rb-toggle'); if (btn) btn.onclick = toggleRibbon; setInterval(updateLeaderboardRibbon, 2000); bindTooltips(); showFirstRunScreen(); }, 1000);



function showQuickSetupGuide() {

  alert('5 ШАГОВ ЗАПУСКА РЕГАТЫ:' + String.fromCharCode(10) + '1. ОФИС > Судейка > PIN 0001' + String.fromCharCode(10) + '2. Создать регату из ЕКП или вручную' + String.fromCharCode(10) + '3. Секретариат: добавить классы и флот' + String.fromCharCode(10) + '4. Секретариат: создать гонки' + String.fromCharCode(10) + '5. Нажать СТАРТ на вкладке Гонка');

}



function renderFullLeaderboardTable() {

  const body = document.getElementById('rb-body'); const title = document.getElementById('rb-title');

  if (!body || typeof lastState === 'undefined' || !lastState) return;

  const raw = Object.values(lastState.boats || {});

  const boats = (typeof rankFleet === 'function') ? rankFleet(raw) : raw;

  if (typeof ribbonCollapsed !== 'undefined' && ribbonCollapsed) {

    const s = boats.slice(0, 3).map(function(b, i){ return (i + 1) + '-е: ' + b.sail_number + ' (' + ((b.telemetry && b.telemetry.sog) || 0).toFixed(1) + ' уз)'; }).join('  |  ');

    if (title) title.textContent = 'Лидерборд: ' + (s || 'ожидание старта...'); return;

  }

  if (title) title.textContent = 'Лидерборд (' + boats.length + ' яхт на дистанции)';

  const hdr = "<table class='v5-lb-tbl'><thead><tr><th>Место</th><th>Парус</th><th>ФИО</th><th>Класс</th><th>Скорость</th><th>Крен</th><th>Δ</th></tr></thead><tbody>";

  const rows = boats.map(function(b, i) {

    const pc = i === 0 ? 'pos-1' : (i === 1 ? 'pos-2' : (i === 2 ? 'pos-3' : ''));

    const sog = ((b.telemetry && b.telemetry.sog) || 0).toFixed(1);

    const heel = (b.telemetry && b.telemetry.heel) || 0;

    const delta = i === 0 ? '+0.0' : ('+' + (i * 1.0).toFixed(1));

    return '<tr><td class="' + pc + '">' + (i + 1) + '</td><td><b>' + b.sail_number + '</b></td><td>' + (b.helm_name || '-') + '</td><td>' + (b.boat_class || 'Луч') + '</td><td>' + sog + ' уз</td><td>' + heel + '°</td><td>' + delta + '</td></tr>';

  }).join('');

  body.innerHTML = hdr + rows + '</tbody></table>';

}

setInterval(renderFullLeaderboardTable, 1500);



window.openSlesarkaGaugesBench = function() {

    const body = document.getElementById("v5-modal-body");

    if (!body) return;

    body.innerHTML = `<div class="panel-section"><h3>📟 Стенд 17 приборов (B&G H5000 / Expedition / ESP32 * UDP 10110)</h3>

        <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:10px;background:#0c0f14;padding:12px;border-radius:10px;margin-bottom:12px;">

            <div style="text-align:center;"><canvas id="sl-g1" width="180" height="180"></canvas><div style="font-size:11px;color:#94a3b8;">1. WindGauge</div></div>

            <div style="text-align:center;"><canvas id="sl-g2" width="180" height="180"></canvas><div style="font-size:11px;color:#94a3b8;">2. CompassGauge</div></div>

            <div style="text-align:center;"><canvas id="sl-g3" width="180" height="180"></canvas><div style="font-size:11px;color:#94a3b8;">3. SpeedGauge</div></div>

            <div style="text-align:center;"><canvas id="sl-g4" width="180" height="180"></canvas><div style="font-size:11px;color:#94a3b8;">4. HeelPitchGauge</div></div>

            <div style="text-align:center;"><canvas id="sl-g5" width="180" height="180"></canvas><div style="font-size:11px;color:#94a3b8;">5. RudderGauge</div></div>

            <div style="text-align:center;"><canvas id="sl-g6" width="180" height="180"></canvas><div style="font-size:11px;color:#94a3b8;">6. DepthGauge</div></div>

            <div style="text-align:center;"><canvas id="sl-g7" width="180" height="180"></canvas><div style="font-size:11px;color:#94a3b8;">7. CurrentGauge</div></div>

            <div style="text-align:center;"><canvas id="sl-g8" width="180" height="180"></canvas><div style="font-size:11px;color:#94a3b8;">8. LoadPolarGauge</div></div>

            <div style="text-align:center;"><canvas id="sl-g9" width="360" height="180"></canvas><div style="font-size:10px;color:#38bdf8;">9. START LINE RADAR (DTL / TTB)</div></div>

        </div>

        <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:8px;font-size:11.5px;">

            <label>AWA: <input id="sl-awa" type="range" min="-180" max="180" value="32" oninput="window.updSl8()"></label>

            <label>HDG: <input id="sl-hdg" type="range" min="0" max="359" value="45" oninput="window.updSl8()"></label>

            <label>BS/SOG: <input id="sl-sog" type="range" min="0" max="15" step="0.2" value="6.9" oninput="window.updSl8()"></label>

            <label>HEEL: <input id="sl-heel" type="range" min="-45" max="45" value="18" oninput="window.updSl8()"></label>

            <label>RUDDER: <input id="sl-rud" type="range" min="-40" max="40" step="0.5" value="4.5" oninput="window.updSl8()"></label>

            <label>DEPTH: <input id="sl-dep" type="range" min="1" max="30" step="0.5" value="12.4" oninput="window.updSl8()"></label>

            <label>CUR SET: <input id="sl-set" type="range" min="0" max="359" value="135" oninput="window.updSl8()"></label>

            <label>POLAR %: <input id="sl-pol" type="range" min="50" max="115" value="95" oninput="window.updSl8()"></label>

        </div></div>`;

    window.updSl8();

};

window.updSl8 = function() {

    const v = id => Number(document.getElementById(id)?.value || 0);

    if (window.renderAll8Gauges) window.renderAll8Gauges("sl", { awa: v("sl-awa"), twa: v("sl-awa")*1.25, aws: v("sl-sog")*2.1, tws: 11.2, hdg: v("sl-hdg"), cog: (v("sl-hdg")+4)%360, twd: 88, bs: v("sl-sog"), sog: v("sl-sog")*1.03, vmg: v("sl-sog")*0.74, heel: v("sl-heel"), pitch: -2.1, rudder: v("sl-rud"), depth: v("sl-dep"), cur_set: v("sl-set"), cur_drift: 0.65, load_kg: v("sl-pol")*1.8, polar_pct: v("sl-pol") });

};

