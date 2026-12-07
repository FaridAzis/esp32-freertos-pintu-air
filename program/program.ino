#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <ESP32Servo.h>
#include <esp_system.h>

#define MERAH 25
#define KUNING 26
#define HIJAU 27
#define POTENSIO 34
#define PIN_SERVO 32

const char* ssid = "NAMA_WIFI";
const char* password = "PASSWORD_WIFI";
const char* url = "http://IP_LAPTOP:8080/api/data";

Servo servo;
QueueHandle_t Q1, Q2;
const char* const namaStatus[] = {"NORMAL", "WASPADA", "BAHAYA"};
const char* const warnaLED[] = {"HIJAU", "KUNING", "MERAH"};
struct Data {
  uint32_t nomor;
  int adc;
  int status;
  int sudut;
};
// Ditulis hanya di setup, kemudian dibaca Task Komunikasi Nirkabel.
char sesi[17];

// Task 1: membaca ADC dan mengirim nilai terbaru melalui Q1.
void taskSensor(void *parameter) {
  while (true) {
    int adc = analogRead(POTENSIO);
    xQueueOverwrite(Q1, &adc);
    vTaskDelay(pdMS_TO_TICKS(200));
  }
}

// Task 2: satu-satunya task yang mengendalikan LED dan servo.
void taskAnalisisAktuator(void *parameter) {
  Data data{};
  while (true) {
    if (xQueueReceive(Q1, &data.adc, portMAX_DELAY) != pdPASS) continue;
    if (data.adc < 1400) {
      data.status = 0;
      data.sudut = 0;
    } else if (data.adc < 2800) {
      data.status = 1;
      data.sudut = 45;
    } else {
      data.status = 2;
      data.sudut = 90;
    }
    digitalWrite(HIJAU, data.status == 0);
    digitalWrite(KUNING, data.status == 1);
    digitalWrite(MERAH, data.status == 2);
    servo.write(data.sudut);
    // Semua sampel dikendalikan dahulu, baru paket monitoring dipublikasikan.
    ++data.nomor;
    xQueueOverwrite(Q2, &data);
  }
}

// Penerima 1: pemantauan lokal melalui USB, tidak membutuhkan Wi-Fi.
void taskPemantauanLokal(void *parameter) {
  Data data;
  while (true) {
    if (xQueueReceive(Q2, &data, portMAX_DELAY) != pdPASS) continue;
    Serial.printf("[USB] Paket #%lu | ADC %d | %s | LED %s | Servo %d\n",
                  (unsigned long)data.nomor, data.adc, namaStatus[data.status],
                  warnaLED[data.status], data.sudut);
    // Beri kesempatan komunikasi mengambil sampel berikutnya.
    vTaskDelay(pdMS_TO_TICKS(600));
  }
}

// Penerima 2: pemantauan melalui Wi-Fi dan HTTP.
void taskKomunikasiNirkabel(void *parameter) {
  Data data;
  bool terhubung = false;
  while (true) {
    if (WiFi.status() != WL_CONNECTED) {
      if (terhubung) Serial.println("Wi-Fi terputus");
      terhubung = false;
      vTaskDelay(pdMS_TO_TICKS(250));
      continue; // Tidak mengambil paket saat offline: Serial tetap dapat mengambilnya.
    }
    if (!terhubung) {
      Serial.print("Wi-Fi terhubung | IP ESP32: ");
      Serial.println(WiFi.localIP());
      terhubung = true;
    }
    if (xQueueReceive(Q2, &data, pdMS_TO_TICKS(500)) != pdPASS) continue;
    // Data adalah salinan lokal. Task Pemantauan Lokal tidak dapat mengambil pesan yang sama.
    unsigned isiQ1 = uxQueueMessagesWaiting(Q1);
    unsigned isiQ2 = uxQueueMessagesWaiting(Q2);
    Serial.printf("[Wi-Fi] Ambil #%lu | buffer %u/1\n",
                  (unsigned long)data.nomor, isiQ2);
    String json = "{\"sesi\":\"" + String(sesi) + "\"";
    json += ",\"nomor\":" + String(data.nomor);
    json += ",\"adc\":" + String(data.adc);
    json += ",\"status\":\"" + String(namaStatus[data.status]) + "\"";
    json += ",\"target_servo\":" + String(data.sudut);
    json += ",\"led_terakhir\":\"" + String(warnaLED[data.status]) + "\"";
    json += ",\"queue\":[" + String(isiQ1) + "," + String(isiQ2) + "]}";

    // HTTP berjalan di task terpisah, tidak menahan pengendalian LED dan servo.
    HTTPClient http;
    if (http.begin(url)) {
      http.setConnectTimeout(1000);
      http.setTimeout(1000);
      http.addHeader("Content-Type", "application/json");
      int hasil = http.POST(json);
      Serial.printf("[Wi-Fi] #%lu | HTTP %d\n",
                    (unsigned long)data.nomor, hasil);
      http.end();
    } else {
      Serial.println("[Wi-Fi] URL server gagal dibuka");
    }
    vTaskDelay(pdMS_TO_TICKS(1000));
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(MERAH, OUTPUT);
  pinMode(KUNING, OUTPUT);
  pinMode(HIJAU, OUTPUT);
  pinMode(POTENSIO, INPUT);
  analogReadResolution(12);
  servo.attach(PIN_SERVO);
  Q1 = xQueueCreate(1, sizeof(int));
  Q2 = xQueueCreate(1, sizeof(Data));
  if (!Q1 || !Q2) {
    Serial.println("Gagal membuat Queue");
    return;
  }
  Serial.println("Menyiapkan Wi-Fi...");
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(ssid, password);
  snprintf(sesi, sizeof(sesi), "%08lx%08lx", (unsigned long)esp_random(),
           (unsigned long)esp_random());
  // Sensor dan aktuator diprioritaskan; dua penerima Q2 berprioritas sama.
  if (xTaskCreate(taskAnalisisAktuator, "AnalisisAktuator", 4096, NULL, 2, NULL) != pdPASS) {
    Serial.println("Gagal membuat Task Analisis dan Aktuator");
    return;
  }
  if (xTaskCreate(taskPemantauanLokal, "PemantauanLokal", 3072, NULL, 1, NULL) != pdPASS)
    Serial.println("Gagal membuat Task Pemantauan Lokal");
  if (xTaskCreate(taskKomunikasiNirkabel, "KomunikasiWiFi", 8192, NULL, 1, NULL) != pdPASS)
    Serial.println("Gagal membuat Task Komunikasi Nirkabel");
  if (xTaskCreate(taskSensor, "Sensor", 2048, NULL, 2, NULL) != pdPASS)
    Serial.println("Gagal membuat Task Sensor");
}

void loop() {
  delay(1000);
}
