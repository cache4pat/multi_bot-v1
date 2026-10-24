"""
================================================================================
BEAPER - Concrete Beaper Hardware Manager
Module: system_hal_beaper.py
Author: Custom vehicle generation by cache4pat
        Digital Assistant Support: GEMINI
Legacy Ancestry: Reorganized system_HAL structure
Description: Binds BSP pins and external drivers into a cohesive OOP robot class.
================================================================================
"""
import time
from machine import I2C, Pin
from bsp_beapernano import *
from vehicle_base import VehicleBase
from ToFDistanceSensor_VL53L4CD import VL53L4CD
from SixAxisTrackingDevice_mpu6050 import MPU6050

MORSE_MAP = {
    '.-': 'A', '-...': 'B', '-.-.': 'C', '-..': 'D', '.': 'E',
    '..-.': 'F', '--.': 'G', '....': 'H', '..': 'I', '.---': 'J',
    '-.-': 'K', '.-..': 'L', '--': 'M', '-.': 'N', '---': 'O',
    '.--.': 'P', '--.-': 'Q', '.-.': 'R', '...': 'S', '-': 'T',
    '..-': 'U', '...-': 'V', '.--': 'W', '-..-': 'X', '-.--': 'Y',
    '--..': 'Z', '.----': '1', '..---': '2', '...--': '3', '....-': '4',
    '.....': '5', '-....': '6', '--...': '7', '---..': '8', '----.': '9',
    '-----': '0'
}

def calculate_morse_timings(wpm=10, manual_fudge_factor=1.2):
    base_dot = 1200 / wpm
    fudged_dot = base_dot * manual_fudge_factor
    fudged_dash = (base_dot * 3) * manual_fudge_factor
    return {
        'min_pulse_ms': 35,
        'midpoint_ms': int((fudged_dot + fudged_dash) / 2),
        'letter_gap_ms': int((base_dot * 3) * (manual_fudge_factor * 1.5)),
        'word_timeout_ms': int(((base_dot * 3) * (manual_fudge_factor * 1.5)) * 5.0),
        'wpm': wpm
    }

class MorseLightSensor:
    def __init__(self, threshold=25000, wpm=10, manual_fudge_factor=1.2):
        self.threshold = threshold
        self.is_high = False
        self.last_transition_time = time.ticks_ms()
        self.pulse_pattern = ""
        self.cfg = calculate_morse_timings(wpm, manual_fudge_factor)

    def process(self):
        current_level = 65535 - ADC2.read_u16()
        now = time.ticks_ms()
        currently_lit = current_level > self.threshold

        if currently_lit and not self.is_high:
            self.is_high = True
            self.last_transition_time = now
        elif not currently_lit and self.is_high:
            light_duration = time.ticks_diff(now, self.last_transition_time)
            self.is_high = False
            self.last_transition_time = now
            if light_duration >= self.cfg['min_pulse_ms']:
                self.pulse_pattern += "." if light_duration < self.cfg['midpoint_ms'] else "-"

        if not self.is_high and len(self.pulse_pattern) > 0:
            if time.ticks_diff(now, self.last_transition_time) > self.cfg['letter_gap_ms']:
                pattern = self.pulse_pattern
                self.pulse_pattern = ""
                return pattern, MORSE_MAP.get(pattern, "?"), current_level
        return None, None, current_level

class BeaperHardware(VehicleBase):
    def __init__(self, target_wpm=10, detect_range_cm=45, edge_threshold=50000, 
                 tof_min_mm=12, tof_max_mm=150):
        self.detect_range_cm = detect_range_cm
        self.edge_threshold = edge_threshold
        self.tof_min_mm = tof_min_mm
        self.tof_max_mm = tof_max_mm
        self.last_beep_time = 0
        self.battery_killed = False

        try:
            self.tof = VL53L4CD(QWIIC)
            self.tof.set_range_timing(30, 0)
            self.tof.start_ranging()
        except Exception:
            self.tof = None

        try:
            self.imu = MPU6050(QWIIC)
            self.gyro_scale = 131.0
            self.z_offset = 0.0
        except Exception:
            self.imu = None

        self.sonar_distance = 999
        self.last_sonar_time = 0
        self.rear_dist_mm = 9999
        self.tof_threat_count = 0

        self.morse_cfg = calculate_morse_timings(wpm=target_wpm)
        self.morse_sensor = MorseLightSensor(threshold=25000, wpm=target_wpm)
        self.morse_word_buffer = ""
        self.last_char_time = time.ticks_ms()

    def update_battery_protection(self):
        voltage = self.get_battery_voltage()
        now = time.ticks_ms()
        if voltage <= KILL_BATTERY_VOLTAGE:
            self.motors_stop()
            self.battery_killed = True
            if time.ticks_diff(now, self.last_beep_time) > 1500:
                play_double_beep()
                self.last_beep_time = now
            return False
        elif voltage <= WARN_BATTERY_VOLTAGE:
            if time.ticks_diff(now, self.last_beep_time) > 4000:
                play_double_beep()
                self.last_beep_time = now
        self.battery_killed = False
        return True

    def poll_morse_command(self):
        char = None
        for _ in range(5):
            _, c, _ = self.morse_sensor.process()
            if c and c != "?": char = c
            time.sleep_us(500)
        now = time.ticks_ms()
        if char:
            self.morse_word_buffer += char
            self.last_char_time = now
            return char, self.morse_word_buffer
        if len(self.morse_word_buffer) > 0 and time.ticks_diff(now, self.last_char_time) > self.morse_cfg['word_timeout_ms']:
            self.morse_word_buffer = ""
        return None, self.morse_word_buffer

    def clear_morse_buffer(self): self.morse_word_buffer = ""

    def calibrate_gyro(self):
        if not self.imu: return
        total = sum(self.imu.get_gyro_z() for _ in range(100))
        self.z_offset = total / 100.0

    def get_gyro_z_deg_sec(self):
        if not self.imu: return 0.0
        deg_sec = (self.imu.get_gyro_z() - self.z_offset) / self.gyro_scale
        return 0.0 if abs(deg_sec) < 1.5 else deg_sec

    def stop_all(self):
        self.motors_stop()
        self.set_rgb(0, 0, 0)

    def is_sw3_pressed(self): return SW3.value() == 0
    def is_sw4_pressed(self): return SW4.value() == 0
    def is_emergency_stop_pressed(self): return SW5.value() == 0
    def is_start_button_pressed(self): return SW2.value() == 0

    def play_tone(self, freq, duration_ms=None): play_tone(freq, duration_ms)
    def set_rgb(self, red=0, green=0, blue=0):
        nano_rgb_red(red); nano_rgb_green(green); nano_rgb_blue(blue)

    def get_battery_voltage(self): return read_battery_voltage()
    
    # --- Floor & Line Sensor Wrappers (Option A) ---
    def get_q1_level(self):
        return Q1_level()

    def get_q2_level(self):
        return Q2_level()

    def get_q3_level(self):
        return Q3_level()    

    def check_edge(self):
        left = Q1_level() > self.edge_threshold
        right = Q2_level() > self.edge_threshold
        if left and right: return "both"
        elif left: return "left"
        elif right: return "right"
        return None

    def read_sonar(self, current_time_ms, interval_ms=30):
        if time.ticks_diff(current_time_ms, self.last_sonar_time) >= interval_ms:
            res = sonar_range(_max_range=self.detect_range_cm + 15)
            self.sonar_distance = res if res >= 0 else 999
            self.last_sonar_time = current_time_ms
        return self.sonar_distance

    def is_front_target_detected(self): return 0 < self.sonar_distance <= self.detect_range_cm

    def check_rear_threat(self, current_time_ms, required_cycles=2):
        if not self.tof:
            self.rear_dist_mm = 999
            return False
        try:
            if self.tof.data_ready():
                res = self.tof.get_result()
                self.tof.clear_interrupt()
                if res['range_status'] == 0 and res['distance_mm'] <= self.tof_max_mm:
                    self.rear_dist_mm = max(0, res['distance_mm'])
                    self.tof_threat_count += 1
                else:
                    self.rear_dist_mm = 999
                    self.tof_threat_count = max(0, self.tof_threat_count - 1)
        except Exception: pass
        return self.tof_threat_count >= required_cycles

    def clear_tof_queue(self):
        self.rear_dist_mm = 9999
        self.tof_threat_count = 0
        if not self.tof: return
        try:
            while self.tof.data_ready():
                self.tof.get_result(); self.tof.clear_interrupt()
        except Exception: pass

    def drive_forward(self): left_motor_forward(); right_motor_forward()
    def drive_reverse(self): left_motor_reverse(); right_motor_reverse()
    def spin_left(self): left_motor_reverse(); right_motor_forward()
    def spin_right(self): left_motor_forward(); right_motor_reverse()
    def motors_stop(self): motors_stop()
    def pivot_right(self):
        left_motor_forward()
        right_motor_stop()

    def pivot_left(self):
        left_motor_stop()
        right_motor_forward()

    def cleanup(self):
        self.stop_all()
        if self.tof:
            try:
                self.tof.stop_ranging()
            except Exception:
                pass
        try:
            QWIIC.deinit()
        except Exception:
            pass