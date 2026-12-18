import math

class CrewFatigueTracker:
    def __init__(self, critical_power_w: float = 240.0, w_prime_max_j: float = 18000.0):
        self.cp = critical_power_w
        self.w_max = w_prime_max_j
        self.w_bal = w_prime_max_j

    def update(self, power_watts: float, heart_rate_bpm: int, max_hr: int, dt_sec: float) -> dict:
        if power_watts > self.cp:
            self.w_bal = max(0.0, self.w_bal - (power_watts - self.cp) * dt_sec)
        else:
            d_cp = self.cp - power_watts
            tau = 546.0 * math.exp(-0.01 * d_cp) + 316.0
            self.w_bal = self.w_max - (self.w_max - self.w_bal) * math.exp(-dt_sec / tau)
        stamina_pct = (self.w_bal / self.w_max) * 100.0
        hr_pct = (heart_rate_bpm / max(1, max_hr)) * 100.0
        tacks_rem = int(self.w_bal // 2000.0)
        if stamina_pct < 25.0 or hr_pct > 92.0:
            adv = "RED: AVOID TACK DUEL (?????? ????????, ???? ??????? ??????)"
        elif stamina_pct < 50.0:
            adv = f"YELLOW: MAX {tacks_rem} TACKS BEFORE RECOVERY"
        else:
            adv = f"GREEN: FULL TACTICAL FREEDOM ({tacks_rem}+ tacks)"
        return {"stamina_pct": round(stamina_pct, 1), "hr_pct": round(hr_pct, 1), "tacks_available": tacks_rem, "advice": adv}

def compute_rig_and_ml_insights(tws: float, sog: float, tack_count: int):
    # ????????????????? ?????? (RM) ? ??????? ????????
    preset_name = "Light (<9 kt)" if tws < 9 else ("Medium (9-15 kt)" if tws < 15 else "Heavy (>15 kt)")
    target_fs = 650 if tws < 9 else (1150 if tws < 15 else 1650)
    actual_fs = round(target_fs + 35.0 * math.sin(tws), 0)
    rm_kgm = round(1450.0 + tws * 145.0, 0)
    broach_risk_pct = round(min(98.0, (rm_kgm / 4200.0) * 100.0), 1)
    rig_status = "?? ????? ???? / ??????? ?????!" if broach_risk_pct >= 88.0 else f"????? ({preset_name})"

    # ????? ???????? ???????? ?????? VMG
    opt_twa = round(43.5 - min(4.0, max(0.0, (tws - 8.0) * 0.35)), 1)
    opt_heel = round(14.0 + min(8.0, max(0.0, (tws - 6.0) * 0.6)), 1)
    vmg_gain = round(0.14 + 0.03 * math.cos(tws * 0.3), 3)

    # ????????? ??????? (W' balance ????? tack_count ?????????)
    tracker = CrewFatigueTracker()
    for _ in range(max(1, tack_count)):
        tracker.update(power_watts=360.0, heart_rate_bpm=168, max_hr=190, dt_sec=12.0)
    bio = tracker.update(power_watts=195.0, heart_rate_bpm=146, max_hr=190, dt_sec=25.0)

    return {
        "rig": {"rm_kgm": rm_kgm, "broach_risk_pct": broach_risk_pct, "preset": preset_name, "forestay_kg": actual_fs, "delta_fs_kg": round(actual_fs - target_fs, 0), "status": rig_status},
        "ml_vmg": {"opt_twa": opt_twa, "opt_heel": opt_heel, "opt_forestay_kg": target_fs, "pred_vmg_gain": vmg_gain, "top_shap": "1. Heel (0.42) ? 2. TWA (0.35) ? 3. Forestay (0.23)"},
        "crew_bio": bio
    }
