import socket, threading

ESP32_LIVE_NMEA = {"awa": 32.0, "aws": 14.5, "bs": 6.8, "heel": 12.0, "pitch": -1.5, "rudder": 3.0, "depth": 12.4, "load_kg": 165.0, "active": False}

def _parse_nmea_line(line: str):
    parts = line.strip().split("*")[0].split(",")
    if len(parts) < 3: return
    tag = parts[0]
    try:
        if tag.endswith("MWV") and len(parts) >= 5:
            ESP32_LIVE_NMEA["awa"] = float(parts[1])
            ESP32_LIVE_NMEA["aws"] = float(parts[3])
            ESP32_LIVE_NMEA["active"] = True
        elif tag.endswith("VHW") and len(parts) >= 6:
            ESP32_LIVE_NMEA["bs"] = float(parts[5])
        elif tag.endswith("RSA") and len(parts) >= 2:
            ESP32_LIVE_NMEA["rudder"] = float(parts[1])
        elif tag.endswith("DBT") and len(parts) >= 4:
            ESP32_LIVE_NMEA["depth"] = float(parts[3])
        elif tag.endswith("XDR"):
            for i in range(1, len(parts) - 3, 4):
                val, name = float(parts[i+1]), parts[i+3].upper()
                if "ROLL" in name: ESP32_LIVE_NMEA["heel"] = val
                elif "PITCH" in name: ESP32_LIVE_NMEA["pitch"] = val
                elif "FORESTAY" in name: ESP32_LIVE_NMEA["load_kg"] = val
    except Exception:
        pass

def start_esp32_udp_listener(port=10110):
    def _loop():
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("0.0.0.0", port))
            while True:
                data, _ = sock.recvfrom(2048)
                for ln in data.decode("utf-8", errors="ignore").splitlines():
                    _parse_nmea_line(ln)
        except Exception:
            pass
    threading.Thread(target=_loop, daemon=True).start()
