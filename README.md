# Sumo; Car; & Line Follower Robot Platform - Released 12-09-2026 

A Multi-Personality, MicroPython-based robotics architecture built on the **BEAPER Nano ESP32** chassis. Featuring integrated optical Morse code decoding, web dashboard control (Galaxy Tab A8 & responsive mobile UI), real-time sensor fusion (Sonar, ToF, MPU6050 IMU), and automated boot selection.

---

## 🚀 Field-Validated Milestones & Features

* **LCD Menu Display Selection**  Multi-Mode Personality Switch Selection (Morse Code Option); and basic System Status Reporting.
* **Autonomous 'BOT' ('SW2') Mode:** (`AutonomousSumoBot.py`) Autonomous sumo attack routines; with Morse Code Startup Option, engine fully verified.
  * **Front Sonar:** for attack mode; **Rear ToF:** for challenger detection and 180 Degree spin to attack feature.
  * **Behavior:** Autonomous ring search, aggressive attack routines, and edge detection state machine using floor sensors.
* **Manual Vehicle 'CAR' ('SW3') Mode** ('ManualVehicle.py') with WiFi Dashboard Hybrid Manual Joystick Control, engine fully verified.
  * **FWD / REV:** Smooth, continuous flow with an extended stroke deadband (`40px`) and server-side lockout safety to prevent auto-repeat lurching against obstacles.
  * **LEFT / RIGHT:** Amiga-style 4-way snap with a `45px` activation threshold and strict recenter latching to eliminate accidental steering flicks and over-spinning.
  * **Compass & Attitude Integration:** Z-gyro integration scaled (`GYRO_Z_SCALE = 1.024`) with interactive tare ("SET NORTH") button and real-time pitch/roll horizon telemetry.
  * **Robust Collision Avoidance:**
  * **Front Sonar:** Active safety stop between `1-8cm` with dropout protection (`999`) that resets server state to `'STOP'` upon contact.
  * **Rear ToF:** Calibrated `tof_min_mm = 12` threshold tracking smoothly down to point-blank range for reliable reverse collision avoidance.
* **Autonomous Line Follower 'LFR' ('SW4') Mode:** ('LineFollowerVehicle.py') Floor Sensor Tracks a 3/4" Black Line on any White surface, engine fully verified.
* **Safety Systems:** Non-blocking battery protection (warning beeps at `<= 6.4V`, hard motor cutoff at `<= 6.2V`) and a magnetic emergency stop (`SW5`) across all modes.
* **System Reset ('SW1'); and Power On ('SW6') **
---

## 📁 Categorized Repository Structure (Flat Directory Storage)

```text   git-system-v2/
├── bsp/
│   └── bsp_beapernano.py          # Raw pin definitions (D0-D13, switches, LEDs, ADC mappings)
│
├── drivers/
│   ├── mpu6050.py                 # Low-level I2C register driver for 6-axis IMU
│   └── vl53l4cd.py                # Low-level I2C register driver for Time-of-Flight sensor
│   
│
├── ui/                            # Display rendering and HUD graphics
│   ├── lcd_driver.py              # Low-level ST7789 framebuffer driver (formerly LCD_RHughes.py)
│   ├── lcd_config.py              # ST7789 panel setup & SPI pin mapping (formerly LCDconfig_ST7789.py)
│   └── graphCreator.py            # HUD widgets, battery bar graphs, and radar primitives
│
├── hal/
│   ├── vehicle_base.py            # Abstract Base Class (Defines the standard robot interface contract)
│   └── system_hal_beaper.py       # Concrete Beaper chassis implementation (inherits VehicleBase)
│
├── modes/                         # Application behaviors (Chassis-agnostic)
│   ├── ManualVehicle.py           # Web server, tactical radar, compass, and line-following mode; requires custom Light Sensor Jumper
│   ├── AutonomousSumoBot.py       # Sumo ring search, attack, and edge detection state machine; requires custom Light Sensor Jumper
│   ├── LineFollowerVehicle.py     # Autonomous personality, requiring Standard Robot Jumpers; No Morse Code Selection Features
│   └── DebugLogger.py             # Non-blocking telemetry and state change logger
│
├── main.py                        # System entry point: Boot selector, battery check, and Morse dispatch
└── README.md                      # Platform documentation
