"""
================================================================================
BEAPER - Board Support Package (BSP)
Module: bsp_beapernano.py
Legacy Ancestry: Uses June 2026 mirobotech cloned imports on modified BEAPER-Nano hardware
Description: Low-level pin mapping, hardware registers, switches, and basic BSP routines.
================================================================================
"""
import time
import machine
from machine import Pin, ADC, PWM, I2C

# --- Board Piezo Buzzer ---
LS1_PIN = const(17)
LS1 = PWM(Pin(LS1_PIN), freq=1000, duty_u16=0)

def play_tone(frequency, duration=None):
    if frequency <= 0:
        LS1.duty_u16(0)
        return
    LS1.freq(frequency)
    LS1.duty_u16(32768)
    if duration is not None:
        time.sleep_ms(duration)
        LS1.duty_u16(0)

def noTone(duration=None):
    LS1.duty_u16(0)
    if duration is not None:
        time.sleep_ms(duration)

def beep(duration=100):
    play_tone(1000, duration)

# --- On-Board Nano ESP32 RGB LEDs (Active LOW) ---
LED_BUILTIN = Pin(48, Pin.OUT)
LED_RGB_RED   = PWM(Pin(46), freq=1000, duty_u16=65535)
LED_RGB_GREEN = PWM(Pin(0), freq=1000, duty_u16=65535)
LED_RGB_BLUE  = PWM(Pin(45), freq=1000, duty_u16=65535)

def nano_led_on(): LED_BUILTIN.value(1)
def nano_led_off(): LED_BUILTIN.value(0)
def nano_led_toggle(): LED_BUILTIN.value(not LED_BUILTIN.value())

def nano_rgb_red(brightness): LED_RGB_RED.duty_u16(65535 - brightness)
def nano_rgb_green(brightness): LED_RGB_GREEN.duty_u16(65535 - brightness)
def nano_rgb_blue(brightness): LED_RGB_BLUE.duty_u16(65535 - brightness)

# --- Board LEDs & Motors ---
LED2_PIN = const(7)
LED3_PIN = const(8)
LED4_PIN = const(9)
LED5_PIN = const(10)

LED2 = Pin(LED2_PIN, Pin.OUT)
LED3 = Pin(LED3_PIN, Pin.OUT)
LED4 = Pin(LED4_PIN, Pin.OUT)
LED5 = Pin(LED5_PIN, Pin.OUT)
LEDS = (LED2, LED3, LED4, LED5)

def leds_on():
    for l in LEDS: l.value(1)
def leds_off():
    for l in LEDS: l.value(0)

# --- Switches (Active LOW) ---
SW2 = Pin(44, Pin.IN, Pin.PULL_UP)
SW3 = Pin(43, Pin.IN, Pin.PULL_UP)
SW4 = Pin(5, Pin.IN, Pin.PULL_UP)
SW5 = Pin(6, Pin.IN, Pin.PULL_UP)
SWITCHES = (SW2, SW3, SW4, SW5)

# --- Motor Drivers ---
M1A = Pin(7, Pin.OUT, value=0)
M1B = Pin(8, Pin.OUT, value=0)
M2A = Pin(9, Pin.OUT, value=0)
M2B = Pin(10, Pin.OUT, value=0)

def motors_stop():
    M1A.value(0); M1B.value(0); M2A.value(0); M2B.value(0)

def left_motor_forward(): M1A.value(1); M1B.value(0)
def left_motor_reverse(): M1A.value(0); M1B.value(1)
def left_motor_stop(): M1A.value(0); M1B.value(0)

def right_motor_forward(): M2A.value(0); M2B.value(1)
def right_motor_reverse(): M2A.value(1); M2B.value(0)
def right_motor_stop(): M2A.value(0); M2B.value(0)

# --- Analog Inputs ---
ADC0 = ADC(Pin(1), atten=ADC.ATTN_11DB)
ADC1 = ADC(Pin(2), atten=ADC.ATTN_11DB)
ADC2 = ADC(Pin(3), atten=ADC.ATTN_11DB)
ADC3 = ADC(Pin(4), atten=ADC.ATTN_11DB)

def light_level(): return 65535 - ADC0.read_u16()
def temp_level(): return ADC1.read_u16()
def Q1_level(): return 65535 - ADC0.read_u16()
def Q2_level(): return 65535 - ADC1.read_u16()
def Q3_level(): return 65535 - ADC2.read_u16()
def RV1_level(): return ADC2.read_u16()
def RV2_level(): return ADC3.read_u16()

# --- Battery Management ---
WARN_BATTERY_VOLTAGE = 6.4
KILL_BATTERY_VOLTAGE = 6.2

def read_battery_voltage():
    raw = ADC3.read_u16()
    return (raw / 65535.0) * 3.3 * 6.459

def play_double_beep():
    try:
        play_tone(2400, 80); time.sleep_ms(60); play_tone(2400, 80)
    except Exception: pass

# --- Sonar & I2C Header Pins ---
SONAR_TRIG = Pin(13, Pin.OUT, value=0)
SONAR_ECHO = Pin(14, Pin.IN)
QWIIC = I2C(id=0, scl=Pin(12), sda=Pin(11), freq=400000)

def sonar_range(_max_range=100):
    if SONAR_ECHO.value() == 1: return -2
    SONAR_TRIG.value(1); time.sleep_us(10); SONAR_TRIG.value(0)
    _max_echo = int((_max_range + 1) * 58.2)
    if machine.time_pulse_us(SONAR_ECHO, 0, 2500) < 0: return -1
    duration = machine.time_pulse_us(SONAR_ECHO, 1, _max_echo)
    return duration / 58.2 if duration >= 0 else 0