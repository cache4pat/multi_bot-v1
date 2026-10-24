"""
================================================================================
BEAPER Sumo Robot - Dual-Personality Boot Selector with Dynamic Morse Selection
MODULE: main.py
Author: Custom vehicle generation by cache4pat
        Digital Assistant Support: GEMINI
Legacy Ancestry: 'main.py' Sept 28, 2026 version
Updated October 19, 2026: System_HAL restructured to system_hal_beaper with helpers
Multi Personality Support; with Added Line Follower Vehicle Personality
================================================================================
"""


import time
import graphCreator
import LCDconfig_ST7789 as lcd_config
from system_hal_beaper import BeaperHardware

# --- Constants ---
HUD_UPDATE_MS = const(200)

# --- Initialize Hardware Abstraction & Display ---
robot = BeaperHardware(target_wpm=10)
lcd = lcd_config.config()

def draw_boot_menu(v_bat, morse_word="---"):
    lcd.fill(lcd.BLACK)
  
    # Header & Battery Monitor (Green if >= 6.4V, Red if Low)
    lcd.text16("CHECK BATTERY", 20, 20, lcd.CYAN)
    text_v = f"Level: {v_bat:4.2f}V"
    v_color = lcd.GREEN if v_bat >= 6.4 else lcd.RED
    lcd.text16(text_v, 20, 40, v_color)
  
    # Graph bar safely handles 0.0V when SW6 is OFF
    graphCreator.horizontal(
        lcd, x=20, y=55, width=200, length=8,
        value=max(0.0, v_bat), min_val=0.0, max_val=8.4,
        color=v_color, bg_color=lcd.BLUE50,
        border=1, border_color=lcd.WHITE50
    )
    
    # Personality Selection Options
    lcd.text16("PICK ROBOT TYPE:", 20, 85, lcd.CYAN)
    lcd.text16("---------------", 20, 95, lcd.WHITE)
    
    lcd.text16("SW2 -> 'BOT'", 30, 120, lcd.WHITE)
    lcd.text16("SW3 -> 'CAR'", 30, 140, lcd.CYAN)

    # Live Morse Output Display
    disp_word = morse_word if morse_word else "---"
    lcd.text16(f"or CODE: {disp_word}", 30, 160, lcd.GREEN)
    
    lcd.text16("SW4 -> 'LFV'", 30, 190, lcd.YELLOW)
    
 
    
    lcd.update()

# --- Initial Setup ---
robot.stop_all()
selection = None
last_hud_update = 0
display_word = "---"

# Initial screen draw
draw_boot_menu(robot.get_battery_voltage(), display_word)

# --- Main Launcher Polling Loop ---
while selection is None:
    now = time.ticks_ms()
    
    # 1. Hardware Button Polling (SW2 for BOT, SW3 for CAR, SW4 for LFR)
 
    if robot.is_start_button_pressed():
        selection = "BOT"
    elif robot.is_sw3_pressed():
        selection = "CAR"        
    elif robot.is_sw4_pressed():
        selection = "LFR"                      

    # 2. Optical Morse Polling
    last_char, current_word = robot.poll_morse_command()
    if current_word != display_word:
        display_word = current_word
        draw_boot_menu(robot.get_battery_voltage(), display_word)
        last_hud_update = now

    # Check for Morse Trigger Keywords
    if "BOT" in current_word:
        selection = "BOT"
    elif "CAR" in current_word:
        selection = "CAR"
    elif "LFR" in current_word:
        selection = "LFR"    

    # 3. Periodic HUD Refresh for Battery Level
    if time.ticks_diff(now, last_hud_update) >= HUD_UPDATE_MS:
        robot.update_battery_protection()  # <--- Triggers non-blocking warning beep if <= 6.2V
        draw_boot_menu(robot.get_battery_voltage(), display_word)
        last_hud_update = now

    time.sleep_ms(10)

# --- Audio Confirmation ---
robot.play_tone(1000, 150)
robot.clear_morse_buffer()

# --- Personality Hand-off Execution ---
if selection == "BOT":
    lcd.fill(lcd.BLACK)
    lcd.text16("LOADING SUMO...", 30, 90, lcd.GREEN)
    lcd.update()
    time.sleep_ms(500)
    import AutonomousSumoBot

elif selection == "CAR":
    lcd.fill(lcd.BLACK)
    lcd.text16("LOADING FLOOR CAR...", 20, 90, lcd.YELLOW)
    lcd.update()
    time.sleep_ms(500)
    import ManualVehicle
    
elif selection == "LFR":
    lcd.fill(lcd.BLACK)
    lcd.text16("LOADING Line FOLLOWER...", 20, 90, lcd.YELLOW)
    lcd.update()
    time.sleep_ms(500)
    import LineFollowerVehicle
    
    