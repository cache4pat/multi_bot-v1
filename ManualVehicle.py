"""
================================================================================
BEAPER Floor Pet - Unified Tab A8 Dashboard (Dual Radar; Compass Widget; Battery Monitor, 4 Axis Display)
MODULE: ManualVehicle.py
Author: Custom vehicle generation by cache4pat
        Digital Assistant Support: GEMINI
Legacy Ancestry: from Sept 28, 2026 'mode_petv7_0928.py'
Updated October 19, 2026 with System_HAL changed to system_hal_beaper

Features: 
  - Integrated 360° Round Compass Widget (HTML5 Canvas)
  - Pitch, Yaw, Roll Augmenting Compass Position Display
  - Interactive "SET NORTH" Tare Button for Zeroing Gyro Yaw
  - Brightened Radar & Ring Colors
  - wifi, Web UI / Physical SW5 Emergency Spin 180 Sync
  - Multi Display wifi Dashboard
  -      Developed for Galaxy A8 Tablet; with auto support for Smartphone Display
  
================================================================================
"""

import network
import socket
import time
import math
import LCDconfig_ST7789 as lcd_config
from system_hal_beaper import BeaperHardware

# --- Initialize Hardware ---
robot = BeaperHardware()
lcd = lcd_config.config()

# Track Heading globally via MPU6050 Z-gyro integration
current_heading_deg = 0.0
heading_offset_deg = 0.0
last_heading_calc_time = time.ticks_ms()

def update_heading_and_attitude():
    """
    Reads IMU accelerometer and integrates Z-gyro rate to compute pitch, roll,
    and continuous relative heading (0 to 359 degrees) with offset tare support.
    """
    global current_heading_deg, last_heading_calc_time, heading_offset_deg
    
    mpu = getattr(robot, 'imu', None)
    if not mpu:
        return 0.0, 0.0, (current_heading_deg - heading_offset_deg) % 360.0

    now = time.ticks_ms()
    dt = time.ticks_diff(now, last_heading_calc_time) / 1000.0
    last_heading_calc_time = now

    pitch, roll = 0.0, 0.0

    # Calculate Pitch & Roll
    if hasattr(mpu, 'get_accel_data'):
        try:
            accel = mpu.get_accel_data()
            ax, ay, az = accel['x'], accel['y'], accel['z']
            if not (ax == 0 and ay == 0 and az == 0):
                pitch = math.atan2(ay, math.sqrt(ax * ax + az * az)) * (180.0 / math.pi)
                roll = math.atan2(-ax, az) * (180.0 / math.pi)
        except Exception:
            pass

    # Integrate Z-Gyro Yaw for Compass Heading : East - West Fix
    # Use Scale factor correction calculated from 10-rotation field test (~85 deg drift)
    GYRO_Z_SCALE = 1.024 

    try:
        gz = robot.get_gyro_z_deg_sec() * GYRO_Z_SCALE
        current_heading_deg = (current_heading_deg - (gz * dt)) % 360.0
    except Exception:
        pass

    # Apply Tare Offset
    display_heading = (current_heading_deg - heading_offset_deg) % 360.0
    return round(pitch, 1), round(roll, 1), round(display_heading, 1)

def execute_180_spin(robot_inst):
    """
    Executes a gyro-integrated 180-degree pivot using sumo turn mechanics.
    """
    global current_heading_deg
    robot_inst.motors_stop()
    robot_inst.clear_tof_queue()
    
    spin_heading = 0.0
    last_gyro_time = time.ticks_ms()
    robot_inst.spin_right()
    
    while abs(spin_heading) < 180.0:
        now = time.ticks_ms()
        dt = time.ticks_diff(now, last_gyro_time) / 1000.0
        last_gyro_time = now
        
        gz = robot_inst.get_gyro_z_deg_sec()
        spin_heading += (gz * dt)
        current_heading_deg = (current_heading_deg + (gz * dt)) % 360.0
        time.sleep_ms(5)
        
    robot_inst.motors_stop()
    time.sleep_ms(80)

# Bright Green Grid Color for onboard LCD
GRID_COLOR = const(0x07E0) 

current_telemetry = {
    "sonar": 99.0, 
    "tof": 999, 
    "v_bat": 7.8, 
    "pitch": 0.0, 
    "roll": 0.0,
    "heading": 0.0
}

# --- Setup Wi-Fi AP ---
ap = network.WLAN(network.AP_IF)
ap.active(True)
ap.ifconfig(('192.168.4.9', '255.255.255.0', '192.168.4.9', '8.8.8.8'))
ap.config(essid="BEAPER-PET", password="password123")

while not ap.active():
    time.sleep_ms(100)

server = socket.socket()
server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
server.bind(('0.0.0.0', 80))
server.listen(2)
server.setblocking(False)

# --- LCD Radar Engine ---
CENTER_X = 120
CENTER_Y = 132
RADAR_RADIUS = 102

LOG_SONAR_MAX = math.log(1.0 + 50.0)
LOG_TOF_MAX   = math.log(1.0 + 300.0)

def draw_circle(lcd_obj, x0, y0, radius, color):
    x, y, err = radius, 0, 0
    while x >= y:
        lcd_obj.pixel(x0 + x, y0 + y, color)
        lcd_obj.pixel(x0 + y, y0 + x, color)
        lcd_obj.pixel(x0 - y, y0 + x, color)
        lcd_obj.pixel(x0 - x, y0 + y, color)
        lcd_obj.pixel(x0 - x, y0 - y, color)
        lcd_obj.pixel(x0 - y, y0 - x, color)
        lcd_obj.pixel(x0 + y, y0 - x, color)
        lcd_obj.pixel(x0 + x, y0 - y, color)
        if err <= 0:
            y += 1; err += 2 * y + 1
        if err > 0:
            x -= 1; err -= 2 * x + 1

def draw_radar_hud(sonar_cm, tof_mm, status_str="LINK ACTIVE"):
    lcd.fill(lcd.BLACK)
    lcd.text16("PET Live Link", 56, 6, lcd.CYAN)
    
    log_rings = [10, 30, 70, 150, 300]
    for r_mm in log_rings:
        r_pixel = int((math.log(1.0 + r_mm) / LOG_TOF_MAX) * RADAR_RADIUS)
        draw_circle(lcd, CENTER_X, CENTER_Y, r_pixel, GRID_COLOR)
        
    lcd.line(CENTER_X - RADAR_RADIUS, CENTER_Y, CENTER_X + RADAR_RADIUS, CENTER_Y, GRID_COLOR)
    lcd.line(CENTER_X, CENTER_Y - RADAR_RADIUS, CENTER_X, CENTER_Y + RADAR_RADIUS, GRID_COLOR)
    lcd.rect(CENTER_X - 4, CENTER_Y - 4, 8, 8, lcd.WHITE)
    
    if 2.0 <= sonar_cm <= 50.0:
        scaled_sonar = int((math.log(1.0 + sonar_cm) / LOG_SONAR_MAX) * RADAR_RADIUS)
        blip_y = CENTER_Y - scaled_sonar
        lcd.fill_rect(CENTER_X - 4, blip_y - 4, 8, 8, lcd.GREEN)
        lcd.text16(f"{int(sonar_cm)}cm", CENTER_X + 10, blip_y - 5, lcd.GREEN)

    if 10 <= tof_mm <= 300:
        scaled_tof = int((math.log(1.0 + tof_mm) / LOG_TOF_MAX) * RADAR_RADIUS)
        blip_y = CENTER_Y + scaled_tof
        lcd.fill_rect(CENTER_X - 4, blip_y - 4, 8, 8, lcd.RED)
        lcd.text16(f"{int(tof_mm)}mm", CENTER_X + 10, blip_y - 5, lcd.RED)

    if "BLOCK" in status_str:
        lcd.fill_rect(10, 26, 220, 22, lcd.RED)
        lcd.text16(status_str, 20, 29, lcd.WHITE)
        
    lcd.update()

# --- Tab A8 Dashboard HTML Payload ---
HTML_PAGE = """<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <title>BEAPER Tab A8 Mission Control</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { background: #0d1117; color: #58a6ff; font-family: -apple-system, sans-serif; height: 100vh; overflow: hidden; touch-action: none; padding: 10px; }
        .dashboard { display: grid; grid-template-columns: 280px 1fr 300px; gap: 12px; height: calc(100vh - 20px); }
        .panel { background: #161b22; border: 1px solid #30363d; border-radius: 12px; padding: 12px; display: flex; flex-direction: column; align-items: center; justify-content: space-between; }
        h3 { color: #8b949e; font-size: 13px; letter-spacing: 1px; margin-bottom: 4px; text-transform: uppercase; }
        canvas { background: #1c2128; border: 1px solid #30363d; border-radius: 8px; }
        .tare-btn { background: #238636; color: #ffffff; border: 1px solid #2ea043; border-radius: 6px; padding: 5px 10px; font-size: 11px; font-weight: bold; letter-spacing: 0.5px; cursor: pointer; margin: 3px 0 6px 0; width: 85%; }
        .tare-btn:active { background: #2ea043; }
        .stop-btn { background: #da3633; color: #fff; border: none; width: 100%; padding: 18px 0; font-size: 20px; font-weight: bold; border-radius: 8px; cursor: pointer; }
        .stop-btn:active { background: #b62320; }
        .readout { font-family: monospace; font-size: 12px; color: #79c0ff; width: 100%; text-align: center; margin-top: 2px; }

        @media (max-width: 768px) {
            .panel-left, .panel-center { display: none !important; }
            .dashboard { display: block; height: calc(100vh - 20px); }
            .panel-right { width: 100%; height: 100%; justify-content: space-around; }
        }
    </style>
</head>
<body>
    <div class="dashboard">
        <div class="panel panel-left">
            <h3>Heading & Attitude</h3>
            <canvas id="compass" width="250" height="130"></canvas>
            <div id="compass-text" class="readout">HEADING: 000&deg;</div>
            <button class="tare-btn" onclick="sendCmd('SET_NORTH')">SET NORTH (TARE)</button>
            <canvas id="horizon" width="250" height="95"></canvas>
            <div id="imu-text" class="readout">PITCH: 0.0&deg; | ROLL: 0.0&deg;</div>
            <canvas id="battery" width="250" height="75"></canvas>
            <div id="bat-text" class="readout">BATTERY: -- V</div>
        </div>
        <div class="panel panel-center">
            <h3>360&deg; Tactical Radar</h3>
            <canvas id="radar" width="380" height="380"></canvas>
            <div id="radar-text" class="readout">SONAR: -- cm | TOF: -- mm</div>
        </div>
        <div class="panel panel-right">
            <h3>Command Joystick</h3>
            <canvas id="joystick" width="260" height="260"></canvas>
            <button class="stop-btn" onclick="sendCmd('SPIN')">EMERGENCY SPIN</button>
        </div>
    </div>
    <script>
        let telemetry = { sonar: 99, tof: 999, v_bat: 7.8, pitch: 0, roll: 0, heading: 0 };
        let active = false, lastCmd = 'STOP';
        let stickX = 130, stickY = 130;

        function drawCompass() {
            const c = document.getElementById('compass'), ctx = c.getContext('2d');
            const cx = c.width / 2, cy = c.height / 2, radius = 55;
            ctx.clearRect(0, 0, c.width, c.height);

            ctx.beginPath();
            ctx.arc(cx, cy, radius, 0, Math.PI * 2);
            ctx.strokeStyle = '#388bfd'; ctx.lineWidth = 3; ctx.stroke();

            ctx.font = 'bold 12px monospace';
            ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
            const cardinals = [
                { label: 'N', a: -Math.PI/2, color: '#f85149' },
                { label: 'E', a: 0,          color: '#79c0ff' },
                { label: 'S', a: Math.PI/2,  color: '#79c0ff' },
                { label: 'W', a: Math.PI,    color: '#79c0ff' }
            ];
            cardinals.forEach(pt => {
                let x = cx + (radius - 12) * Math.cos(pt.a);
                let y = cy + (radius - 12) * Math.sin(pt.a);
                ctx.fillStyle = pt.color; ctx.fillText(pt.label, x, y);
            });

            ctx.save();
            ctx.translate(cx, cy);
            let headingRad = (telemetry.heading - 90) * Math.PI / 180;
            ctx.rotate(headingRad);

            ctx.beginPath(); ctx.moveTo(0, -5); ctx.lineTo(radius - 16, 0); ctx.lineTo(0, 5);
            ctx.closePath(); ctx.fillStyle = '#f85149'; ctx.fill();

            ctx.beginPath(); ctx.moveTo(0, -5); ctx.lineTo(-(radius - 16), 0); ctx.lineTo(0, 5);
            ctx.closePath(); ctx.fillStyle = '#ffffff'; ctx.fill();

            ctx.beginPath(); ctx.arc(0, 0, 4, 0, Math.PI * 2);
            ctx.fillStyle = '#f2cc60'; ctx.fill();
            ctx.restore();
        }
        
        function drawHorizon() {
            const c = document.getElementById('horizon'), ctx = c.getContext('2d'), w = c.width, h = c.height;
            ctx.clearRect(0, 0, w, h);
            ctx.save();
            ctx.translate(w / 2, h / 2);
            ctx.rotate(telemetry.roll * Math.PI / 180);
            let pitchOffset = telemetry.pitch * 1.2;
            ctx.fillStyle = '#1f6beb'; ctx.fillRect(-w, -h + pitchOffset, w * 2, h);
            ctx.fillStyle = '#8e562e'; ctx.fillRect(-w, pitchOffset, w * 2, h);
            ctx.strokeStyle = '#ffffff'; ctx.lineWidth = 2;
            ctx.beginPath(); ctx.moveTo(-50, pitchOffset); ctx.lineTo(50, pitchOffset); ctx.stroke();
            ctx.restore();
            ctx.strokeStyle = '#f2cc60'; ctx.lineWidth = 2;
            ctx.beginPath(); ctx.arc(w/2, h/2, 6, 0, Math.PI * 2); ctx.stroke();
        }

        function drawBattery() {
            const c = document.getElementById('battery'), ctx = c.getContext('2d');
            ctx.clearRect(0, 0, c.width, c.height);
            let pct = Math.min(Math.max((telemetry.v_bat - 6.0) / (8.4 - 6.0), 0), 1);
            ctx.beginPath(); ctx.arc(125, 52, 32, Math.PI, 0); ctx.lineWidth = 8; ctx.strokeStyle = '#30363d'; ctx.stroke();
            if (pct > 0) {
                ctx.beginPath(); ctx.arc(125, 52, 32, Math.PI, Math.PI + (pct * Math.PI));
                ctx.lineWidth = 8; ctx.strokeStyle = telemetry.v_bat >= 6.8 ? '#3fb950' : (telemetry.v_bat >= 6.6 ? '#f2cc60' : '#f85149');
                ctx.stroke(); // <--- THIS WAS MISSING!
            }
        }

        function drawRadar() {
            const c = document.getElementById('radar'), ctx = c.getContext('2d');
            const cx = c.width / 2, cy = c.height / 2, radius = 160;
            ctx.clearRect(0, 0, c.width, c.height);

            ctx.strokeStyle = '#388bfd'; ctx.lineWidth = 1.5;
            [40, 80, 120, 160].forEach(r => { ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke(); });

            ctx.strokeStyle = '#58a6ff';
            ctx.beginPath(); ctx.moveTo(cx - radius, cy); ctx.lineTo(cx + radius, cy);
            ctx.moveTo(cx, cy - radius); ctx.lineTo(cx, cy + radius); ctx.stroke();

            if (telemetry.sonar >= 2 && telemetry.sonar <= 50) {
                let scaled = (Math.log(1 + telemetry.sonar) / Math.log(1 + 50)) * radius;
                ctx.fillStyle = '#3fb950'; ctx.beginPath(); ctx.arc(cx, cy - scaled, 7, 0, Math.PI * 2); ctx.fill();
            }
            if (telemetry.tof >= 10 && telemetry.tof <= 300) {
                let scaled = (Math.log(1 + telemetry.tof) / Math.log(1 + 300)) * radius;
                ctx.fillStyle = '#f85149'; ctx.beginPath(); ctx.arc(cx, cy + scaled, 7, 0, Math.PI * 2); ctx.fill();
            }
        }

        function drawJoystick() {
            const c = document.getElementById('joystick'), ctx = c.getContext('2d');
            const cx = c.width / 2, cy = c.height / 2;
            ctx.clearRect(0, 0, c.width, c.height);

            ctx.beginPath(); ctx.arc(cx, cy, 100, 0, Math.PI * 2);
            ctx.strokeStyle = '#30363d'; ctx.lineWidth = 3; ctx.stroke();

            ctx.strokeStyle = '#485e75'; ctx.lineWidth = 1.5;
            [25, 50, 75].forEach(r => { ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke(); });

            ctx.strokeStyle = '#30363d'; ctx.lineWidth = 1;
            ctx.beginPath();
            ctx.moveTo(cx - 100, cy); ctx.lineTo(cx + 100, cy);
            ctx.moveTo(cx, cy - 100); ctx.lineTo(cx, cy + 100);
            ctx.stroke();

            ctx.beginPath(); ctx.arc(cx, cy, 12, 0, Math.PI * 2);
            ctx.strokeStyle = '#388bfd'; ctx.lineWidth = 1.5; ctx.stroke();

            ctx.beginPath(); ctx.arc(stickX, stickY, 24, 0, Math.PI * 2);
            ctx.fillStyle = 'rgba(88, 166, 255, 0.75)'; ctx.fill();
            ctx.strokeStyle = '#79c0ff'; ctx.lineWidth = 2; ctx.stroke();
        }

        function renderAll() { drawCompass(); drawHorizon(); drawBattery(); drawRadar(); drawJoystick(); }

        setInterval(() => {
            fetch('/telemetry')
                .then(r => r.json())
                .then(data => {
                    telemetry = data;
                    document.getElementById('compass-text').innerHTML = `HEADING: ${Math.round(data.heading).toString().padStart(3, '0')}&deg;`;
                    document.getElementById('imu-text').innerHTML = `PITCH: ${data.pitch.toFixed(1)}&deg; | ROLL: ${data.roll.toFixed(1)}&deg;`;
                    document.getElementById('bat-text').innerText = `BATTERY: ${data.v_bat.toFixed(2)} V`;
                    document.getElementById('radar-text').innerText = `SONAR: ${Math.round(data.sonar)} cm | TOF: ${Math.round(data.tof)} mm`;
                    renderAll();
                }).catch(e => {});
        }, 120);

        function sendCmd(cmd) {
            if (cmd !== lastCmd || cmd === 'SPIN' || cmd === 'SET_NORTH') { 
                if (cmd !== 'SET_NORTH') lastCmd = cmd; 
                fetch('/cmd?dir=' + cmd).catch(e => {}); 
            }
        }


        const joyCanvas = document.getElementById('joystick');

        function handleMove(e) {
                    if (!active) return;
                    const touch = e.touches ? e.touches[0] : e;
                    const rect = joyCanvas.getBoundingClientRect();
                    const cx = joyCanvas.width / 2, cy = joyCanvas.height / 2;
                    
                    let dx = touch.clientX - rect.left - cx;
                    let dy = touch.clientY - rect.top - cy;
                    const dist = Math.hypot(dx, dy);

                    if (dist > 100) { dx = (dx / dist) * 100; dy = (dy / dist) * 100; }

                    // --- STRICTER AXIAL SNAP (2.2 ratio) ---
                    if (dist > 25) {
                        if (Math.abs(dx) > Math.abs(dy) * 2.2) {
                            dy = 0; // Lock strictly horizontal (Left/Right)
                        } else if (Math.abs(dy) > Math.abs(dx) * 2.2) {
                            dx = 0; // Lock strictly vertical (FWD/REV)
                        }
                    }
                    
                    stickX = cx + dx; stickY = cy + dy;
                    drawJoystick();

                    // Center deadband reset (more forgiving inner zone < 20px)
                    if (dist < 20) {
                        if (lastCmd !== 'STOP') {
                            sendCmd('STOP');
                        }
                        commandDispatched = false;
                        return;
                    }

                    // --- HYBRID BEHAVIOR SPLIT ---
                    if (Math.abs(dx) > Math.abs(dy)) {
                        // LEFT / RIGHT TURNS: Lowered threshold from 55 to 45 for snappier flicks
                        if (dist >= 45) {
                            if (!commandDispatched) {
                                sendCmd(dx > 0 ? 'RIGHT' : 'LEFT');
                                commandDispatched = true; 
                            }
                        }
                    } else {
                        // FWD / REV: Smooth continuous flow with an extended stroke deadband (40px)
                        if (dist >= 40) {
                            sendCmd(dy > 0 ? 'REV' : 'FWD');
                        } else {
                            if (lastCmd !== 'STOP') {
                                sendCmd('STOP');
                            }
                        }
                    }
                }

        function endMove() { 
            active = false; stickX = joyCanvas.width / 2; stickY = joyCanvas.height / 2; 
            drawJoystick(); sendCmd('STOP'); 
        }

        joyCanvas.addEventListener('touchstart', (e) => { active = true; handleMove(e); });
        joyCanvas.addEventListener('touchmove', handleMove);
        joyCanvas.addEventListener('touchend', endMove);
        joyCanvas.addEventListener('mousedown', (e) => { active = true; handleMove(e); });
        window.addEventListener('mousemove', handleMove);
        window.addEventListener('mouseup', endMove);

        renderAll();
    </script>
</body>
</html>
"""

# Reset Motors & Render Initial LCD State
robot.motors_stop()
draw_radar_hud(99, 999, "READY")
last_radar_update = 0
last_turn_pulse = 0
pulse_state = False
current_dir = "STOP"

HTML_BYTES = HTML_PAGE.encode('utf-8')
HTML_HEADER = f"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: {len(HTML_BYTES)}\r\nConnection: close\r\n\r\n".encode('utf-8')

# --- Main Engine Loop ---
while True:
    now = time.ticks_ms()
    
    # Periodic Non-Blocking Battery Protection Check
    robot.update_battery_protection()
    
    # 1. Non-Blocking Socket Handler
    try:
        conn, addr = server.accept()
        req = conn.recv(1024).decode('utf-8')
        
        if 'GET /cmd?dir=' in req:
            cmd = req.split('GET /cmd?dir=')[1].split(' ')[0]
            
            # --- SOLUTION 2: BACKEND COMMAND FILTERING --- (2026-10-09 -Update)
            # Always allow instant execution for safety commands or state resets            
            if cmd in ('SET_NORTH', 'SPIN', 'STOP') or cmd != current_dir:
                if cmd == 'SET_NORTH':
                    heading_offset_deg = current_heading_deg
                elif cmd == 'SPIN':
                    execute_180_spin(robot)
                    current_dir = 'STOP'
                else:
                    current_dir = cmd
            # ---------------------------------------------
            conn.send(b'HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nConnection: close\r\n\r\nOK')
            
        elif 'GET /telemetry' in req:
            json_str = '{"sonar":%.1f, "tof":%d, "v_bat":%.2f, "pitch":%.1f, "roll":%.1f, "heading":%.1f}' % (
                current_telemetry["sonar"], 
                current_telemetry["tof"],
                current_telemetry["v_bat"],
                current_telemetry["pitch"],
                current_telemetry["roll"],
                current_telemetry["heading"]
            )
            conn.send(('HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\n\r\n' + json_str).encode('utf-8'))
        else:
            conn.send(HTML_HEADER)
            conn.sendall(HTML_BYTES)
            
        conn.close()
    except OSError:
        pass

    # 2. Physical E-Stop / SW5 Spin Override
    if robot.is_emergency_stop_pressed():
        execute_180_spin(robot)
        current_dir = 'STOP'

    # 3. Sensor Sampling & Safety Control (120ms Cycle)
    if time.ticks_diff(now, last_radar_update) >= 60:  # Reduced from 120ms
        sonar_d = robot.read_sonar(now)
        robot.check_rear_threat(now)
        tof_d = robot.rear_dist_mm

        v_bat = robot.get_battery_voltage()
        pitch, roll, heading = update_heading_and_attitude()

        current_telemetry["sonar"] = sonar_d
        current_telemetry["tof"] = tof_d
        current_telemetry["v_bat"] = v_bat
        current_telemetry["pitch"] = pitch
        current_telemetry["roll"] = roll
        current_telemetry["heading"] = heading

        status_msg = "LIVE LINK"

        if current_dir == 'FWD':
            if (1.0 <= sonar_d <= 8.0) or (sonar_d == 999):
                robot.motors_stop()
                current_dir = 'STOP'  # <--- CRITICAL: Clears the active FWD state so it stops listening to the held joystick!
                status_msg = "FRONT BLOCKED"
            else:
                robot.drive_forward()

        elif current_dir == 'REV':
            if 0 < tof_d <= 80:  # Increased from 45 to stop earlier
                robot.motors_stop()
                status_msg = "REAR BLOCKED"
            else:
                robot.drive_reverse()

        elif current_dir in ('LEFT', 'RIGHT'):
            if time.ticks_diff(now, last_turn_pulse) >= (50 if pulse_state else 100):
                pulse_state = not pulse_state
                last_turn_pulse = now
                if pulse_state:
                    if current_dir == 'LEFT': robot.spin_left()
                    else: robot.spin_right()
                else:
                    robot.motors_stop()

        elif current_dir == 'STOP':
            robot.motors_stop()

        draw_radar_hud(sonar_d, tof_d, status_msg)
        last_radar_update = now

    time.sleep_ms(10)