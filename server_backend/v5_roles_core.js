(function() {
    const _origOffice = window.openV5OfficeModal;
    window.openV5OfficeModal = function(zone) {
        if (_origOffice) _origOffice(zone);
        if (zone === "coach") {
            setTimeout(() => {
                const tabs = document.getElementById("v5-modal-tabs");
                const body = document.getElementById("v5-modal-body");
                if (!tabs || !body || document.getElementById("ctab-pro-v5")) return;
                const btn = document.createElement("button");
                btn.id = "ctab-pro-v5";
                btn.className = "btn btn-primary btn-sm";
                btn.innerHTML = "?? ???-????????? H5000 & ?????";
                btn.onclick = () => {
                    if (typeof window.renderProAnalyticsInCoach === "function") {
                        window.renderProAnalyticsInCoach(body);
                    }
                };
                tabs.appendChild(btn);
            }, 60);
        }
    };
})();
