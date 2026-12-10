#include <WiFi.h>
#include <WiFiUdp.h>
#include <ArduinoJson.h>
#include <math.h>

const char* ssid = "PaRUS_Boat";
const char* password = "parus_password";
const char* udpAddress = "192.168.43.1"; // Шлюз точки доступа Android Hotspot
const int udpPort = 8888;

WiFiUDP udp;

// Пины бортовых датчиков ESP32-S
const int RUDDER_PIN = 34;     // Потенциометр / датчик Холла на баллере руля
const int WIND_DIR_PIN = 35;   // Магнитный энкодер флюгера (AWA)
const int WIND_SPD_PIN = 32;   // Импульсный анемометр (AWS)
const int SHEET_PIN = 33;      // Тензодатчик натяжения шкотов / штага
const int ENGINE_RPM_PIN = 25; // Датчик оборотов двигателя (для крейсерских яхт)

// Коэффициенты экспоненциального фильтра нижних частот (подавление вибрации и волны)
float filteredRudderRad = 0.0f;
float filteredWindDeg = 0.0f;
float filteredSheetKg = 0.0f;
const float ALPHA = 0.22f;

volatile unsigned long windPulses = 0;
volatile unsigned long rpmPulses = 0;
unsigned long lastCalcMs = 0;
float windSpeedMs = 0.0f;
float engineHz = 0.0f;

void IRAM_ATTR onWindPulse() {
  windPulses++;
}

void IRAM_ATTR onRpmPulse() {
  rpmPulses++;
}

void setup() {
  Serial.begin(115200);
  analogReadResolution(12);

  pinMode(WIND_SPD_PIN, INPUT_PULLUP);
  pinMode(ENGINE_RPM_PIN, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(WIND_SPD_PIN), onWindPulse, FALLING);
  attachInterrupt(digitalPinToInterrupt(ENGINE_RPM_PIN), onRpmPulse, FALLING);

  WiFi.mode(WIFI_STA);
  WiFi.begin(ssid, password);
  while (WiFi.status() != WL_CONNECTED) {
    delay(400);
    Serial.print(".");
  }
  Serial.println("\nPaRUS ESP32-S connected to Hotspot");
  lastCalcMs = millis();
}

void loop() {
  unsigned long now = millis();

  // 1. Чтение и фильтрация угла перекладки руля (-45° .. +45° -> радианы)
  int rawRudder = analogRead(RUDDER_PIN);
  float rudderDeg = ((float)rawRudder / 4095.0f) * 90.0f - 45.0f;
  float rudderRad = rudderDeg * PI / 180.0f;
  filteredRudderRad = filteredRudderRad * (1.0f - ALPHA) + rudderRad * ALPHA;

  // 2. Чтение и фильтрация вымпельного ветра (0° .. 360° -> радианы)
  int rawWind = analogRead(WIND_DIR_PIN);
  float windDeg = ((float)rawWind / 4095.0f) * 360.0f;
  filteredWindDeg = filteredWindDeg * (1.0f - ALPHA) + windDeg * ALPHA;
  float windRad = filteredWindDeg * PI / 180.0f;

  // 3. Чтение и фильтрация нагрузки на шкотах / штаге (0 .. 250 кг)
  int rawSheet = analogRead(SHEET_PIN);
  float sheetKg = ((float)rawSheet / 4095.0f) * 250.0f;
  filteredSheetKg = filteredSheetKg * (1.0f - ALPHA) + sheetKg * ALPHA;

  // 4. Подсчет импульсов анемометра и тахометра двигателя (раз в 500 мс)
  if (now - lastCalcMs >= 500) {
    noInterrupts();
    unsigned long wp = windPulses;
    unsigned long rp = rpmPulses;
    windPulses = 0;
    rpmPulses = 0;
    interrupts();

    float dtSec = (now - lastCalcMs) / 1000.0f;
    windSpeedMs = (wp / dtSec) * 0.75f; // Калибровочный коэффициент крыльчатки (м/с)
    engineHz = rp / dtSec;              // Обороты в секунду (Signal K propulsion.main.revolutions)
    lastCalcMs = now;
  }

  // 5. Формирование стандартного пакета Signal K Delta JSON
  StaticJsonDocument<768> doc;
  doc["context"] = "vessels.self";
  JsonArray updates = doc.createNestedArray("updates");
  JsonObject update = updates.createNestedObject();
  JsonArray values = update.createNestedArray("values");

  JsonObject vRudder = values.createNestedObject();
  vRudder["path"] = "steering.rudderAngle";
  vRudder["value"] = roundf(filteredRudderRad * 1000.0f) / 1000.0f;

  JsonObject vWindAngle = values.createNestedObject();
  vWindAngle["path"] = "environment.wind.angleApparent";
  vWindAngle["value"] = roundf(windRad * 1000.0f) / 1000.0f;

  JsonObject vWindSpeed = values.createNestedObject();
  vWindSpeed["path"] = "environment.wind.speedApparent";
  vWindSpeed["value"] = roundf(windSpeedMs * 100.0f) / 100.0f;

  JsonObject vSheet = values.createNestedObject();
  vSheet["path"] = "rigging.sheetLoad";
  vSheet["value"] = roundf(filteredSheetKg * 10.0f) / 10.0f;

  JsonObject vEngine = values.createNestedObject();
  vEngine["path"] = "propulsion.main.revolutions";
  vEngine["value"] = roundf(engineHz * 10.0f) / 10.0f;

  char jsonBuffer[768];
  size_t len = serializeJson(doc, jsonBuffer);

  udp.beginPacket(udpAddress, udpPort);
  udp.write((const uint8_t*)jsonBuffer, len);
  udp.endPacket();

  // 6. Резервная строка NMEA 0183 ($IIRSA — угол руля)
  char nmeaBuf[64];
  snprintf(nmeaBuf, sizeof(nmeaBuf), "$IIRSA,%.1f,A,,V*00\r\n", rudderDeg);
  udp.beginPacket(udpAddress, udpPort);
  udp.write((const uint8_t*)nmeaBuf, strlen(nmeaBuf));
  udp.endPacket();

  delay(100); // Частота телеметрии 10 Гц
}
