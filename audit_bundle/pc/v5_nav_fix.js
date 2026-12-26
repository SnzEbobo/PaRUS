function mountFourRoleButtonsInTopBar() {
    const tb = document.getElementById("v5-topbar");
    if (!tb) return;
    const oldOffBtn = document.getElementById("v5-nav-office");
    if (oldOffBtn) oldOffBtn.style.display = "none";
    const oldDrawer = document.getElementById("v5-office-panel");
    if (oldDrawer) oldDrawer.style.display = "none";
    if (document.getElementById("v5-top-role-bar")) return;
    const grp = document.createElement("div");
    grp.id = "v5-top-role-bar";
    grp.style.cssText = "display:inline-flex;align-items:center;gap:4px;margin:0 6px;";
    const roles = new Array(
        { id: "judge", label: "⚖️ Судейка", col: "#1d4ed8" },
        { id: "coach", label: "🎓 Тренерская", col: "#047857" },
        { id: "locker", label: "🎽 Раздевалка", col: "#b45309" },
        { id: "org", label: "🏢 Организаторская", col: "#4338ca" }
    );
    roles.forEach(r => {
        const btn = document.createElement("button");
        btn.id = "v5-role-btn-" + r.id;
        btn.className = "btn btn-sm";
        btn.style.cssText = "background:" + r.col + ";color:#fff;font-weight:700;padding:4px 9px;border-radius:6px;";
        btn.textContent = r.label;
        btn.onclick = function () { openCleanRoleWorkspace(r.id); };
        grp.appendChild(btn);
    });
    const slBtn = document.getElementById("v5-nav-slesarka");
    if (slBtn && slBtn.parentElement === tb) tb.insertBefore(grp, slBtn);
    else tb.appendChild(grp);
}

function openCleanRoleWorkspace(zoneId) {
    let ov = document.getElementById("v5-modal-overlay");
    if (!ov && typeof ensureV5Modal === "function") {
        ensureV5Modal();
        ov = document.getElementById("v5-modal-overlay");
    }
    if (!ov) {
        ov = document.createElement("div");
        ov.id = "v5-modal-overlay";
        ov.style.cssText = "position:fixed;inset:0;background:rgba(5,9,18,0.88);z-index:2500;display:flex;align-items:center;justify-content:center;padding:18px;";
        ov.innerHTML = "<div style='background:#0b1120;border:1px solid #334155;border-radius:12px;width:96%;max-width:1360px;max-height:92vh;display:flex;flex-direction:column;overflow:hidden;box-shadow:0 20px 50px #000;'>" +
            "<div style='display:flex;align-items:center;justify-content:space-between;padding:10px 16px;background:#0f172a;border-bottom:1px solid #1e293b;'>" +
            "<div id='v5-modal-tabs' class='row-inline' style='gap:6px;'></div>" +
            "<button class='btn btn-danger btn-sm' onclick=\"document.getElementById('v5-modal-overlay').style.display='none'\">✕ Закрыть (в Эфир)</button></div>" +
            "<div id='v5-modal-body' style='padding:14px;overflow-y:auto;flex:1;'></div></div>";
        document.body.appendChild(ov);
    }
    ov.style.display = "flex";
    ov.style.zIndex = "2500";
    if (typeof openV5OfficeModal === "function") {
        openV5OfficeModal(zoneId);
    } else {
        activeOfficeZone = zoneId;
        if (zoneId === "judge") renderV5JudgeZone();
        else if (zoneId === "coach") renderV5CoachZone();
        else if (zoneId === "locker") renderV5LockerZone();
        else renderV5OrgZone();
    }
}

setTimeout(function () {
    mountFourRoleButtonsInTopBar();
    setInterval(mountFourRoleButtonsInTopBar, 1500);
}, 600);
