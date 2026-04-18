# Firmware — Oki-Doki companion

ESP32 + SSD1306 128×64 I²C OLED + 2× SG90 arm servos.

## Wiring

| Part          | ESP32 pin |
|---------------|-----------|
| OLED SDA      | GPIO 21   |
| OLED SCL      | GPIO 22   |
| OLED VCC      | 3V3 (or 5V — module-dependent) |
| OLED GND      | GND       |
| Flipper L sig | GPIO 25   |
| Flipper R sig | GPIO 26   |
| Flipper V+    | 5V        |
| Flipper GND   | GND       |

All grounds must be common. If the OLED flickers when the flippers move, add a
470 µF electrolytic across the servo 5 V rail.

## Build & flash

```bash
pio run -t upload
pio device monitor -b 115200
```

## Protocol (frozen)

Line-delimited JSON, 115200 baud. See `include/protocol.h`.

```
{"mood":"happy"}
{"mood":"angry","intensity":0.7}
{"mood":"loving"}
{"blink":true}
{"flipper_left":120,"flipper_right":60}
```

Moods: `neutral happy loving excited surprised curious sleepy sad angry shy thinking dancing`.

## Safety

- Servo angles soft-limited to [35°, 145°]
- Intensity ≥ 0.8 triggers a 300 ms cool-down between animations
- Ambient blink every ~4 s keeps the companion looking alive when idle

## Test without the Mac

```bash
echo '{"mood":"happy"}'  > /dev/tty.usbserial-XXXX
echo '{"mood":"angry","intensity":0.7}' > /dev/tty.usbserial-XXXX
```
