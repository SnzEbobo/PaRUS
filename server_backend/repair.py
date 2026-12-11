with open("style.css", "r", encoding="utf-8") as f:
    css = f.read()

fix_css = """
.workspace { display: flex !important; height: calc(100vh - 52px) !important; width: 100vw !important; overflow: hidden !important; }
.sidebar { width: 340px !important; min-width: 340px !important; background: #0b1120 !important; border-right: 1px solid #1e293b !important; overflow-y: auto !important; z-index: 900 !important; display: block !important; }
.map-container { flex: 1 !important; position: relative !important; height: 100% !important; overflow: hidden !important; }
#map { width: 100% !important; height: 100% !important; background: #0a2540 !important; }
.sailgp-hud-top { position: absolute !important; top: 14px !important; left: 14px !important; z-index: 950 !important; background: rgba(11, 18, 32, 0.92) !important; border: 1px solid #1e293b !important; border-radius: 8px !important; padding: 8px 12px !important; min-width: 230px !important; backdrop-filter: blur(6px); }
.modal-backdrop { position: fixed !important; inset: 0 !important; background: rgba(2, 6, 23, 0.82) !important; z-index: 2000 !important; display: flex; align-items: center; justify-content: center; }
.modal-backdrop.hidden { display: none !important; }
.office-box { width: 92vw !important; max-width: 1180px !important; height: 86vh !important; background: #0f172a !important; border: 1px solid #334155 !important; border-radius: 12px !important; display: flex !important; flex-direction: column !important; overflow: hidden !important; }
.office-content { flex: 1 !important; overflow-y: auto !important; padding: 16px !important; }
"""

if "/* LAYOUT_LOCK_V3 */" not in css:
    css += "\n/* LAYOUT_LOCK_V3 */\n" + fix_css
    with open("style.css", "w", encoding="utf-8") as f:
        f.write(css)

print("STYLE_CSS_PANEL_RESTORED")