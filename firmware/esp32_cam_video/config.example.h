#pragma once

// Copy this file to config.h, then enter your 2.4 GHz Wi-Fi credentials.
// config.h is ignored by Git. Do not commit Wi-Fi passwords.
#define CAMERA_WIFI_SSID "YOUR_WIFI_SSID"
#define CAMERA_WIFI_PASSWORD "YOUR_WIFI_PASSWORD"

// VGA is the starting point with PSRAM. QVGA is used if PSRAM is unavailable.
#define CAMERA_FRAME_SIZE FRAMESIZE_VGA
#define CAMERA_JPEG_QUALITY 12  // 0..63; lower numbers mean higher quality.
#define CAMERA_TARGET_FPS 8   // Upper limit, not a guaranteed measured frame rate.
#define CAMERA_VFLIP 0
#define CAMERA_HMIRROR 0
