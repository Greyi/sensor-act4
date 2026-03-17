#include <WiFi.h>
#include <WebServer.h>
#include <ArduinoJson.h>
#include <WebSocketsServer.h> // Librería de Markus Sattler
#include "DHT.h"

// ============================================
// 1. CONFIGURACIÓN DE RED Y SEGURIDAD
// ============================================
const char* ap_ssid = "ESP32_Sensor";
const char* ap_password = "123456789";
const char* api_token = "admin125"; 

IPAddress local_ip(192, 168, 10, 1);
IPAddress gateway(192, 168, 10, 1);
IPAddress subnet(255, 255, 255, 0);

#define DHTPIN 5 
#define DHTTYPE DHT11 
DHT dht(DHTPIN, DHTTYPE, 15); 

WebServer server(80);
WebSocketsServer webSocket = WebSocketsServer(81);

unsigned long lastSendTime = 0;
const int interval = 5000;

// ============================================
// 2. LÓGICA WEBSOCKET
// ============================================
void onWebSocketEvent(uint8_t num, WStype_t type, uint8_t * payload, size_t length) {
  switch(type) {
    case WStype_CONNECTED: {
      String url = (char*)payload;
      if (url.indexOf("token=" + String(api_token)) == -1) {
        Serial.printf("[%u] No autorizado. Desconectando...\n", num);
        webSocket.disconnect(num);
      } else {
        Serial.printf("[%u] Cliente conectado con éxito\n", num);
      }
      break;
    }
    case WStype_DISCONNECTED:
      Serial.printf("[%u] Cliente desconectado\n", num);
      break;
      
    case WStype_TEXT:
      Serial.printf("[%u] Mensaje: %s\n", num, payload);
      break;
  }
}

// ============================================
// 3. FUNCIONES DE APOYO Y AUTENTICACIÓN HTTP
// ============================================
bool isAuthorized() {
  String authHeader = server.header("Authorization");
  String expectedToken = "Bearer " + String(api_token);
  return (authHeader == expectedToken);
}

// ============================================
// 4. ENDPOINTS ORIGINALES (REST)
// ============================================
void handleProperties() {
  if (!isAuthorized()) {
    server.send(401, "application/json", "{\"error\":\"No autorizado\"}");
    return;
  }
  float t = dht.readTemperature();
  if (isnan(t) || t < -10 || t > 60) {
    Serial.println("Lectura de temperatura inválida ignorada");
    return;
  }

  float h = dht.readHumidity();
  if (isnan(h) || h < 0 || t > 100) {
    Serial.println("Lectura de humedad inválida ignorada");
    return;
  }
  
  StaticJsonDocument<256> doc;
  if (!isnan(t) && !isnan(h)) {
    doc["temperature"] = t;
    doc["unit_t"] = "C";
    doc["humidity"] = h;
    doc["unit_h"] = "%";
    doc["timestamp_ms"] = millis();
  } else {
    doc["error"] = "Error lectura sensor";
  }
  String response;
  serializeJson(doc, response);
  server.send(200, "application/json", response);
}

void handleMetadata() {
  if (!isAuthorized()) {
    server.send(401, "application/json", "{\"error\":\"No autorizado\"}");
    return;
  }
  StaticJsonDocument<256> doc;
  doc["id"] = "sensor_aula_1";
  doc["location"] = "Laboratorio IoT";
  doc["type"] = "temperature-humidity-sensor";
  doc["mac"] = WiFi.softAPmacAddress();
  String response;
  serializeJson(doc, response);
  server.send(200, "application/json", response);
}

void handleThingDescription() {
  String td = "{\"id\":\"sensor_aula_1\",\"properties\":{\"temperature\":{\"type\":\"number\"},\"humidity\":{\"type\":\"number\"}},\"base\":\"ws://192.168.10.1:81\"}";
  server.send(200, "application/json", td);
}

// ============================================
// 5. SETUP Y LOOP
// ============================================
void setup() {
  Serial.begin(115200);
  dht.begin();
  
  WiFi.softAPConfig(local_ip, gateway, subnet);
  WiFi.softAP(ap_ssid, ap_password);
  
  const char * headerkeys[] = {"Authorization"} ;
  server.collectHeaders(headerkeys, 1);

  // Endpoints HTTP
  server.on("/properties", HTTP_GET, handleProperties);
  server.on("/metadata", HTTP_GET, handleMetadata);
  server.on("/thing-description", HTTP_GET, handleThingDescription);
  server.begin();

  // Servidor WebSocket
  webSocket.begin();
  webSocket.onEvent(onWebSocketEvent);

  Serial.println(">>> Sistema WoT Completo (HTTP + WS) Iniciado");
}

void loop() {
  server.handleClient();
  webSocket.loop();

  if (millis() - lastSendTime >= interval) {
    lastSendTime = millis();
    
    float t = dht.readTemperature();
    float h = dht.readHumidity();
    
    if (isnan(t) || t < -10 || t > 60 || isnan(h)) {
      Serial.println("Dato inválido detectado en el Edge. Ignorando envío.");
      return; 
    }

    StaticJsonDocument<256> doc;

    doc["device"] = "sensor_aula_1";
    doc["temperature"] = t;
    doc["humidity"] = h;
    doc["timestamp_ms"] = lastSendTime;

    String jsonString;
    serializeJson(doc, jsonString);
    webSocket.broadcastTXT(jsonString);
  }
}