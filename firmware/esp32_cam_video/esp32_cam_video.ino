/*
 * AI-Thinker ESP32-CAM / OV2640: JPEG snapshots and Wi-Fi MJPEG video.
 * The ESP32-CAM-MB shield supplies USB programming/power, not USB webcam video.
 * Flight control and ML are handled separately from this firmware.
 *
 * Camera pin mapping and HTTP streaming pattern follow Espressif's documented
 * CameraWebServer example. See README.md for provenance and setup.
 */
#include <Arduino.h>
#include <WiFi.h>
#include <esp_camera.h>
#include <esp_http_server.h>
#include <esp_timer.h>

#if __has_include("config.h")
#include "config.h"
#else
#include "config.example.h"
#endif

#if !CONFIG_IDF_TARGET_ESP32
#error "Select AI Thinker ESP32-CAM (original ESP32), not ESP32-S3."
#endif

static_assert(CAMERA_TARGET_FPS >= 1 && CAMERA_TARGET_FPS <= 30,
              "CAMERA_TARGET_FPS must be between 1 and 30.");
static_assert(CAMERA_JPEG_QUALITY >= 0 && CAMERA_JPEG_QUALITY <= 63,
              "CAMERA_JPEG_QUALITY must be between 0 and 63.");

static httpd_handle_t cameraServer = nullptr;
static httpd_handle_t streamServer = nullptr;
static bool cameraReady = false;
static bool hasPsram = false;
static uint32_t reconnectAt = 0;
static IPAddress previousIp;
static const char *BOUNDARY = "swarmframe";

static const char INDEX_HTML[] PROGMEM = R"HTML(
<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Swarm · ESP32-CAM</title>
<style>body{font:16px system-ui;background:#142019;color:#dfebd6;margin:0;padding:30px;max-width:920px}h1{font-weight:500}p{color:#aabca0;line-height:1.7}button,a{display:inline-block;padding:11px 16px;border:1px solid #6e8958;border-radius:5px;background:#253c24;color:#dfebd6;text-decoration:none;margin:4px 5px 15px 0;cursor:pointer}img{display:none;width:100%;max-width:800px;border:1px solid #49643b}code{color:#c8e49f}small{color:#9aac8f}</style>
<h1>Swarm / ESP32-CAM</h1><p>Camera-only video capture. No flight commands or ML.</p>
<button id="start">Start preview</button><button id="stop">Stop preview</button>
<a href="/capture" target="_blank" rel="noreferrer">Take still image</a>
<img id="video" alt="ESP32-CAM MJPEG video"><p id="state">Preview stopped.</p>
<p>Stream URL: <code id="url"></code></p>
<small>Use one stream viewer or laptop recorder at a time. Stop this preview before recording. Video has no audio.</small>
<script>
const stream='http://'+location.hostname+':81/stream', image=document.querySelector('#video');
document.querySelector('#url').textContent=stream;
document.querySelector('#start').onclick=()=>{image.style.display='block';image.src=stream;document.querySelector('#state').textContent='Preview requested. If no picture appears, check the camera and Wi-Fi.';};
document.querySelector('#stop').onclick=()=>{image.removeAttribute('src');image.style.display='none';document.querySelector('#state').textContent='Preview stopped.';};
image.onerror=()=>{document.querySelector('#state').textContent='Stream disconnected. Check Wi-Fi, then start the preview again.';};
</script></html>
)HTML";

static esp_err_t indexHandler(httpd_req_t *request) {
  httpd_resp_set_type(request, "text/html; charset=utf-8");
  return httpd_resp_send(request, INDEX_HTML, HTTPD_RESP_USE_STRLEN);
}

static esp_err_t statusHandler(httpd_req_t *request) {
  sensor_t *sensor = esp_camera_sensor_get();
  char body[256];
  snprintf(body, sizeof(body),
           "{\"camera_ready\":%s,\"psram\":%s,\"frame_size_enum\":%d,"
           "\"target_fps\":%d,\"rssi_dbm\":%d,\"uptime_ms\":%lu}",
           cameraReady ? "true" : "false", hasPsram ? "true" : "false",
           sensor ? static_cast<int>(sensor->status.framesize) : -1,
           CAMERA_TARGET_FPS, WiFi.RSSI(), static_cast<unsigned long>(millis()));
  httpd_resp_set_type(request, "application/json");
  httpd_resp_set_hdr(request, "Cache-Control", "no-store");
  return httpd_resp_send(request, body, HTTPD_RESP_USE_STRLEN);
}

static esp_err_t captureHandler(httpd_req_t *request) {
  camera_fb_t *frame = esp_camera_fb_get();
  if (!frame) return httpd_resp_send_err(request, HTTPD_500_INTERNAL_SERVER_ERROR,
                                       "Camera capture failed.");
  httpd_resp_set_type(request, "image/jpeg");
  httpd_resp_set_hdr(request, "Content-Disposition", "inline; filename=capture.jpg");
  httpd_resp_set_hdr(request, "Cache-Control", "no-store");
  const esp_err_t result = httpd_resp_send(request,
      reinterpret_cast<const char *>(frame->buf), frame->len);
  esp_camera_fb_return(frame);
  return result;
}

static esp_err_t streamHandler(httpd_req_t *request) {
  httpd_resp_set_type(request, "multipart/x-mixed-replace; boundary=swarmframe");
  httpd_resp_set_hdr(request, "Cache-Control", "no-store");
  uint32_t sequence = 0;
  while (WiFi.status() == WL_CONNECTED) {
    const int64_t started = esp_timer_get_time();
    camera_fb_t *frame = esp_camera_fb_get();
    if (!frame) return ESP_FAIL;
    // This is camera uptime when the frame becomes available, not UTC/exposure time.
    const int64_t readyAt = esp_timer_get_time();
    char header[224];
    const int length = snprintf(header, sizeof(header),
        "\r\n--%s\r\nContent-Type: image/jpeg\r\nContent-Length: %u\r\n"
        "X-Frame-Index: %lu\r\nX-Frame-Ready-Uptime-Us: %lld\r\n\r\n",
        BOUNDARY, static_cast<unsigned int>(frame->len),
        static_cast<unsigned long>(sequence++), static_cast<long long>(readyAt));
    esp_err_t result = httpd_resp_send_chunk(request, header, length);
    if (result == ESP_OK) result = httpd_resp_send_chunk(request,
        reinterpret_cast<const char *>(frame->buf), frame->len);
    esp_camera_fb_return(frame);
    if (result != ESP_OK) return result;
    const int64_t remaining = 1000000LL / CAMERA_TARGET_FPS -
                              (esp_timer_get_time() - started);
    if (remaining > 0) delay(static_cast<uint32_t>((remaining + 999) / 1000));
    else delay(1);
  }
  return ESP_FAIL;
}

static bool registerGet(httpd_handle_t server, const char *uri,
                        esp_err_t (*handler)(httpd_req_t *)) {
  httpd_uri_t route = {};
  route.uri = uri;
  route.method = HTTP_GET;
  route.handler = handler;
  return httpd_register_uri_handler(server, &route) == ESP_OK;
}

static bool startServers() {
  httpd_config_t config = HTTPD_DEFAULT_CONFIG();
  config.server_port = 80;
  config.max_uri_handlers = 4;
  config.lru_purge_enable = true;
  config.send_wait_timeout = 5;
  if (httpd_start(&cameraServer, &config) != ESP_OK) return false;
  if (!registerGet(cameraServer, "/", indexHandler) ||
      !registerGet(cameraServer, "/status", statusHandler) ||
      !registerGet(cameraServer, "/capture", captureHandler)) return false;
  config.server_port = 81;
  config.ctrl_port += 1;
  config.stack_size = 8192;
  if (httpd_start(&streamServer, &config) != ESP_OK) return false;
  return registerGet(streamServer, "/stream", streamHandler);
}

static void printAddress() {
  previousIp = WiFi.localIP();
  Serial.printf("\nCamera page: http://%s/\n", previousIp.toString().c_str());
  Serial.printf("Video stream: http://%s:81/stream\n", previousIp.toString().c_str());
  Serial.println("Stop the browser preview before starting the laptop recorder.");
}

void setup() {
  Serial.begin(115200);
  delay(500);
  pinMode(4, OUTPUT);  // AI-Thinker flash LED: off; no motor/flight GPIO is used.
  digitalWrite(4, LOW);
  if (strcmp(CAMERA_WIFI_SSID, "YOUR_WIFI_SSID") == 0 || strlen(CAMERA_WIFI_SSID) == 0) {
    Serial.println("Copy config.example.h to config.h and set your Wi-Fi credentials.");
    return;
  }

  hasPsram = psramFound();
  camera_config_t config = {};
  config.ledc_channel = LEDC_CHANNEL_0;
  config.ledc_timer = LEDC_TIMER_0;
  // AI-Thinker ESP32-CAM mapping from Espressif's CameraWebServer example.
  config.pin_d0 = 5;  config.pin_d1 = 18; config.pin_d2 = 19; config.pin_d3 = 21;
  config.pin_d4 = 36; config.pin_d5 = 39; config.pin_d6 = 34; config.pin_d7 = 35;
  config.pin_xclk = 0;
  config.pin_pclk = 22;
  config.pin_vsync = 25;
  config.pin_href = 23;
  config.pin_sccb_sda = 26;
  config.pin_sccb_scl = 27;
  config.pin_pwdn = 32;
  config.pin_reset = -1;
  config.xclk_freq_hz = 20000000;
  config.pixel_format = PIXFORMAT_JPEG;
  config.frame_size = hasPsram ? CAMERA_FRAME_SIZE : FRAMESIZE_QVGA;
  config.jpeg_quality = CAMERA_JPEG_QUALITY;
  config.fb_count = hasPsram ? 2 : 1;
  config.fb_location = hasPsram ? CAMERA_FB_IN_PSRAM : CAMERA_FB_IN_DRAM;
  config.grab_mode = hasPsram ? CAMERA_GRAB_LATEST : CAMERA_GRAB_WHEN_EMPTY;
  const esp_err_t result = esp_camera_init(&config);
  if (result != ESP_OK) {
    Serial.printf("Camera initialisation failed: 0x%x. Check the ribbon cable, board selection and power.\n", result);
    return;
  }
  sensor_t *sensor = esp_camera_sensor_get();
  sensor->set_vflip(sensor, CAMERA_VFLIP);
  sensor->set_hmirror(sensor, CAMERA_HMIRROR);
  Serial.printf("PSRAM: %s. Target FPS: %d (upper limit).\n", hasPsram ? "available" : "unavailable; QVGA fallback", CAMERA_TARGET_FPS);
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.setSleep(false);
  WiFi.begin(CAMERA_WIFI_SSID, CAMERA_WIFI_PASSWORD);
  Serial.println("Connecting to 2.4 GHz Wi-Fi; check credentials if this takes a long time.");
  while (WiFi.status() != WL_CONNECTED) delay(500);
  cameraReady = startServers();
  if (!cameraReady) Serial.println("HTTP server startup failed. Reset the board and check Serial output.");
  else printAddress();
}

void loop() {
  if (cameraReady && WiFi.status() != WL_CONNECTED &&
      static_cast<uint32_t>(millis() - reconnectAt) >= 10000) {
    reconnectAt = millis();
    Serial.println("Wi-Fi disconnected; reconnecting.");
    WiFi.reconnect();
  }
  if (cameraReady && WiFi.status() == WL_CONNECTED && WiFi.localIP() != previousIp) printAddress();
  delay(1000);
}
