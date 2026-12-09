#include <WiFi.h>
#include <WiFiUdp.h>
#include <ArduinoJson.h>

const char* ssid = "PaRUS_Boat";       // Точка доступа на смартфоне
const char* password = "parus_password";
const char* udpAddress = "192.168.43.1"; // Стандартный IP шлюза Android Hotspot
const int udpPort = 8888;

WiFiUDP udp;

// Пины датчиков (пример)
const int RUDDER_PIN = 34; // Потенциометр на руле
const int WIND_PIN = 35;   // Магнитный энкодер флюгера

void setup() {
  Serial.begin(115200);
  WiFi.begin(ssid, password);
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println("\nConnected to Smartphone Hotspot");
}

void loop() {
  // Чтение и калибровка датчиков (перевод в радианы для стандарта Signal K)
  int rawRudder = analogRead(RUDDER_PIN);
  float rudderAngleRad = map(rawRudder, 0, 4095, -45, 45) * PI / 180.0;

  int rawWind = analogRead(WIND_PIN);
  float windAngleRad = map(rawWind, 0, 4095, 0, 360) * PI / 180.0;

  // Формирование пакета в формате Signal K Delta
  StaticJsonDocument<512> doc;
  doc["context"] = "vessels.self";
  JsonArray updates = doc.createNestedArray("updates");
  JsonObject update = updates.createNestedObject();
  
  JsonArray values = update.createNestedArray("values");
  
  JsonObject rudderVal = values.createNestedObject();
  rudderVal["path"] = "steering.rudderAngle";
  rudderVal["value"] = rudderAngleRad;

  JsonObject windVal = values.createNestedObject();
  windVal["path"] = "environment.wind.angleApparent";
  windVal["value"] = windAngleRad;

  char jsonBuffer[512];
  serializeJson(doc, jsonBuffer);

  // Отправка по UDP на смартфон
  udp.beginPacket(udpAddress, udpPort);
  udp.print(jsonBuffer);
  udp.endPacket();

  delay(100); // 10 Гц
}
