#pragma once
//
// Oki-Doki companion — serial protocol
// Line-delimited JSON, UTF-8, LF-terminated, 115200 baud.
//
// Mac → ESP32:
//   {"mood":"happy"}                                     // mood only
//   {"mood":"angry","intensity":0.7}                     // with dynamics
//   {"mood":"loving","say":"welcome back"}               // say is optional text
//                                                         //   (for debugging /
//                                                         //    maybe display on OLED)
//
//   // Low-level overrides:
//   {"eye":"sleepy","blink":true}
//   {"flippers":"wave"}                                  // wave|paddle|stretch|rest
//   {"flipper_left":120,"flipper_right":60}              // raw angles 0..180
//
// Moods (required by firmware):
//   neutral happy loving excited surprised curious sleepy sad angry shy thinking dancing
//
// ESP32 → Mac:
//   {"ok":true}                                          // ack per command
//   {"boot":true,"ver":"0.1.0"}                          // at boot
//
// Safety clamps (firmware-enforced, invisible to caller):
//   • servo angles soft-limited to [35°, 145°] even when raw overrides given
//   • minimum step time per 60° ≥ 120 ms (protect SG90 gears)
//   • 300 ms cool-down after any intensity ≥ 0.8 animation
