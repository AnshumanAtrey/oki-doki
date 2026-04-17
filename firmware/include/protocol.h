#pragma once
//
// Command protocol — one JSON object per line, UTF-8, 115200 baud.
//
// Incoming (Mac -> ESP32):
//   {"eye":"happy"|"sad"|"sleepy"|"neutral"|"curious"|"surprised",
//    "wave":true|false,
//    "blink":true|false}
//
// Outgoing (ESP32 -> Mac), ack and telemetry:
//   {"ok":true,"state":"idle","uptime_ms":12345}
//   {"event":"tap"}          -- for future capacitive touch on the pet's head
//
