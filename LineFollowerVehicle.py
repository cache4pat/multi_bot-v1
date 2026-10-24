"""
================================================================================
BEAPER Standalone Line Follower
MODULE: LineFollowerVehicle.py
Author: Custom vehicle generation by cache4pat
        Digital Assistant Support: GEMINI
Legacy Ancestry: from October 19, 2026 'ManualVehicle.py'
Uses New 'main.py' Menu and system_hal_beaper; but NO WiFi Dashboard

Features: 
  - Menu 'LFV' started from main.py via SW4
  - Black Line Follow Tracking using Q2 and Q3 Sensors
  - Magnetic (SW5) Kill Switch
  
================================================================================
"""

import time
import math
import LCDconfig_ST7789 as lcd_config
from system_hal_beaper import BeaperHardware

# --- Initialize Hardware ---
robot = BeaperHardware()
lcd = lcd_config.config()


# For Line Looper escape avoidance
last_line_dir = 'CENTER'
LINE_THRESHOLD = 45000

def draw_lfr_hud(v_bat, q2, q3, status_str):
    lcd.fill(lcd.BLACK)
    lcd.text16("LINE FOLLOWER", 40, 10, lcd.CYAN)
    lcd.text16("---------------------", 10, 25, lcd.WHITE)
    
    lcd.text16(f"Bat: {v_bat:4.2f}V", 20, 55, lcd.GREEN if v_bat >= 6.4 else lcd.RED)
    lcd.text16(f"Q2 (Left):  {q2}", 20, 85, lcd.WHITE)
    lcd.text16(f"Q3 (Right): {q3}", 20, 110, lcd.WHITE)
    
    # Status display box
    lcd.text16(status_str, 20, 162, lcd.GREEN if "FWD" in status_str else lcd.YELLOW)
    
    lcd.text16("SW5 (Mag) to STOP", 20, 215, lcd.WHITE50)
    lcd.update()

# Initial state setup
robot.motors_stop()
last_lcd_update = 0

# Separate timers for lightning-fast control vs slow LCD refresh
last_control_time = 0
last_lcd_update = 0

CONTROL_INTERVAL_MS = 15  # Fast, responsive motor corrections
LCD_INTERVAL_MS = 250     # Slower screen updates so it doesn't lag the robot

while True:
    now = time.ticks_ms()
    
    if not robot.update_battery_protection():
        robot.motors_stop()
        break

    if robot.is_emergency_stop_pressed():
        robot.motors_stop()
        lcd.fill(lcd.BLACK)
        lcd.text16("EMERGENCY STOP", 30, 110, lcd.RED)
        lcd.update()
        time.sleep(1)
        break

    # 1. FAST CONTROL LOOP (Runs every 15ms unhindered by screen drawing)
    if time.ticks_diff(now, last_control_time) >= CONTROL_INTERVAL_MS:
        q2_val = robot.get_q2_level() 
        q3_val = robot.get_q3_level() 
        
        left_on_line  = q2_val < LINE_THRESHOLD
        right_on_line = q3_val < LINE_THRESHOLD
        
        status_msg = "SEARCHING..."

        if left_on_line and right_on_line:
            robot.drive_forward()
            last_line_dir = 'CENTER'
            status_msg = "LINE: FWD"
        elif left_on_line and not right_on_line:
            robot.pivot_left()
            last_line_dir = 'LEFT'
            status_msg = "LINE: CORR L"
        elif right_on_line and not left_on_line:
            robot.pivot_right()
            last_line_dir = 'RIGHT'
            status_msg = "LINE: CORR R"
        else:
            # Line lost completely: use the last known side, or default to a safe searching pivot
            if last_line_dir == 'LEFT':
                robot.pivot_left()
                status_msg = "LINE: REAC L"
            elif last_line_dir == 'RIGHT':
                robot.pivot_right()
                status_msg = "LINE: REAC R"
            else:
                robot.pivot_right()  # Default sweep to find line instead of driving away!
                status_msg = "LINE: SEARCH"
                
        last_control_time = now

    # 2. SLOW LCD REFRESH (Updates screen periodically without choking motor response)
    if time.ticks_diff(now, last_lcd_update) >= LCD_INTERVAL_MS:
        v_bat = robot.get_battery_voltage()
        draw_lfr_hud(v_bat, q2_val, q3_val, status_msg)
        last_lcd_update = now

    time.sleep_ms(2)