# Firmware (ESP32)

Drives the creature's eyes (round 240×240 GC9A01 TFT) and two arm servos.
Receives JSON commands over USB-serial at 115200 baud.

## Wiring (default pins — override in `platformio.ini`)

| Part         | ESP32 pin |
|--------------|-----------|
| TFT MOSI     | 23        |
| TFT SCLK     | 18        |
| TFT CS       | 5         |
| TFT DC       | 2         |
| TFT RST      | 4         |
| Servo (left) | 25        |
| Servo (right)| 26        |

Display + servos share 5 V from the ESP32's USB power rail — for production,
power servos from their own 5 V supply with a common ground.

## Build & upload

```bash
pio run -t upload
pio device monitor -b 115200
```

## Protocol

Each line is one JSON object. See `include/protocol.h`.

```
{"eye":"happy","wave":true}
{"eye":"sleepy"}
{"blink":true}
```

Send a test line from the host:

```bash
echo '{"eye":"happy","wave":true}' > /dev/tty.usbserial-XXXX
```

## Next steps

- [ ] Replace the primitive eye shapes with sprite animations (`tft.pushImage`)
- [ ] Add capacitive touch on the pet's head → emit `{"event":"tap"}` back to host
- [ ] Support two panels (stereo eyes) via separate CS pins
- [ ] Battery-backed RTC so the pet can sleep when the Mac sleeps
