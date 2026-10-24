"""
================================================================================
MicroPython Driver for ST VL53L4CD Time-of-Flight Sensor
Module: ToFDistanceSensor_VL53L4CD.py
Legacy Ancestry: 'VL53L4CD.py' from June 20, 2026 mirobo.tech Clone 
Description: Full-featured driver ported from ST's VL53L4CD_ULD_DRIVER v2.2.3.
             Supports distance measurement, timing budget control, signal thresholds,
             and non-blocking polling interfaces.
================================================================================
"""

from micropython import const
import time
import struct

# ---------------------------------------------------------------------------
# Register addresses
# ---------------------------------------------------------------------------
_SOFT_RESET                         = const(0x0000)
_I2C_SLAVE__DEVICE_ADDRESS          = const(0x0001)
_VHV_CONFIG__TIMEOUT_MACROP_LOOP_BOUND = const(0x0008)
_XTALK_PLANE_OFFSET_KCPS            = const(0x0016)
_XTALK_X_PLANE_GRADIENT_KCPS        = const(0x0018)
_XTALK_Y_PLANE_GRADIENT_KCPS        = const(0x001A)
_RANGE_OFFSET_MM                    = const(0x001E)
_INNER_OFFSET_MM                    = const(0x0020)
_OUTER_OFFSET_MM                    = const(0x0022)
_GPIO_HV_MUX__CTRL                  = const(0x0030)
_GPIO__TIO_HV_STATUS                = const(0x0031)
_SYSTEM__INTERRUPT                  = const(0x0046)
_RANGE_CONFIG_A                     = const(0x005E)
_RANGE_CONFIG_B                     = const(0x0061)
_RANGE_CONFIG__SIGMA_THRESH         = const(0x0064)
_MIN_COUNT_RATE_RTN_LIMIT_MCPS      = const(0x0066)
_INTERMEASUREMENT_MS                = const(0x006C)
_THRESH_HIGH                        = const(0x0072)
_THRESH_LOW                         = const(0x0074)
_SYSTEM__INTERRUPT_CLEAR            = const(0x0086)
_SYSTEM_START                       = const(0x0087)
_RESULT__RANGE_STATUS               = const(0x0089)
_RESULT__SPAD_NB                    = const(0x008C)
_RESULT__SIGNAL_RATE                = const(0x008E)
_RESULT__AMBIENT_RATE               = const(0x0090)
_RESULT__SIGMA                      = const(0x0092)
_RESULT__DISTANCE                   = const(0x0096)
_RESULT__OSC_CALIBRATE_VAL          = const(0x00DE)
_FIRMWARE__SYSTEM_STATUS            = const(0x00E5)
_IDENTIFICATION__MODEL_ID           = const(0x010F)

_MODEL_ID = const(0xEBAA)

_DEFAULT_CONFIGURATION = bytes([
    0x00, 0x00, 0x00, 0x11, 0x02, 0x00, 0x02, 0x08,
    0x00, 0x08, 0x10, 0x01, 0x01, 0x00, 0x00, 0x00,
    0x00, 0xFF, 0x00, 0x0F, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x20, 0x0B, 0x00, 0x00, 0x02, 0x14, 0x21,
    0x00, 0x00, 0x05, 0x00, 0x00, 0x00, 0x00, 0xC8,
    0x00, 0x00, 0x38, 0xFF, 0x01, 0x00, 0x08, 0x00,
    0x00, 0x01, 0xCC, 0x07, 0x01, 0xF1, 0x05, 0x00,
    0xA0, 0x00, 0x80, 0x08, 0x38, 0x00, 0x00, 0x00,
    0x00, 0x0F, 0x89, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x01, 0x07, 0x05, 0x06, 0x06, 0x00,
    0x00, 0x02, 0xC7, 0xFF, 0x9B, 0x00, 0x00, 0x00,
    0x01, 0x00, 0x00,
])

_STATUS_RTN = (255, 255, 255, 5, 2, 4, 1, 7, 3,
               0, 255, 255, 9, 13, 255, 255, 255, 255, 10, 6,
               255, 255, 11, 12)


class VL53L4CDError(Exception):
    pass


class VL53L4CD:
    DEFAULT_ADDRESS = const(0x29)

    ERR_NO_TARGET    = const(-1)
    ERR_SIGMA_HIGH   = const(-2)
    ERR_WRAP_AROUND  = const(-3)
    ERR_HARDWARE     = const(-4)

    def __init__(self, i2c, address=DEFAULT_ADDRESS):
        self._i2c = i2c
        self._addr = address
        self._init()

    def get_sensor_id(self):
        return self._rd_word(_IDENTIFICATION__MODEL_ID)

    def set_i2c_address(self, new_address):
        self._wr_byte(_I2C_SLAVE__DEVICE_ADDRESS, new_address >> 1)
        self._addr = new_address

    def start_ranging(self):
        tmp = self._rd_dword(_INTERMEASUREMENT_MS)
        if tmp == 0:
            self._wr_byte(_SYSTEM_START, 0x21)
        else:
            self._wr_byte(_SYSTEM_START, 0x40)

    def stop_ranging(self):
        self._wr_byte(_SYSTEM_START, 0x80)

    def clear_interrupt(self):
        self._wr_byte(_SYSTEM__INTERRUPT_CLEAR, 0x01)

    def data_ready(self):
        temp = self._rd_byte(_GPIO_HV_MUX__CTRL)
        int_pol = 0 if (temp & 0x10) >> 4 == 1 else 1
        status = self._rd_byte(_GPIO__TIO_HV_STATUS)
        return (status & 0x01) == int_pol

    def get_result(self):
        temp_8 = self._rd_byte(_RESULT__RANGE_STATUS) & 0x1F
        if temp_8 < 24:
            temp_8 = _STATUS_RTN[temp_8]

        raw_spads = self._rd_word(_RESULT__SPAD_NB)
        number_of_spad = raw_spads // 256

        signal_rate_kcps  = self._rd_word(_RESULT__SIGNAL_RATE)  * 8
        ambient_rate_kcps = self._rd_word(_RESULT__AMBIENT_RATE) * 8

        sigma_mm    = self._rd_word(_RESULT__SIGMA) // 4
        distance_mm = self._rd_word(_RESULT__DISTANCE)

        if raw_spads:
            signal_per_spad_kcps  = signal_rate_kcps  * 256 // raw_spads
            ambient_per_spad_kcps = ambient_rate_kcps * 256 // raw_spads
        else:
            signal_per_spad_kcps  = 0
            ambient_per_spad_kcps = 0

        return {
            'range_status':          temp_8,
            'distance_mm':           distance_mm,
            'ambient_rate_kcps':     ambient_rate_kcps,
            'ambient_per_spad_kcps': ambient_per_spad_kcps,
            'signal_rate_kcps':      signal_rate_kcps,
            'signal_per_spad_kcps':  signal_per_spad_kcps,
            'number_of_spad':        number_of_spad,
            'sigma_mm':              sigma_mm,
        }

    def get_range(self):
        while not self.data_ready():
            time.sleep_ms(1)

        result = self.get_result()
        self.clear_interrupt()

        status = result['range_status']
        if status == 0:
            return result['distance_mm']
        elif status == 2:
            return self.ERR_NO_TARGET
        elif status == 1:
            return self.ERR_SIGMA_HIGH
        elif status in (4, 7):
            return self.ERR_WRAP_AROUND
        else:
            return self.ERR_HARDWARE

    def set_range_timing(self, timing_budget_ms, inter_measurement_ms=0):
        osc_frequency = self._rd_word(0x0006)
        if osc_frequency == 0:
            raise VL53L4CDError("invalid osc_frequency (0)")

        if not (10 <= timing_budget_ms <= 200):
            raise VL53L4CDError("timing_budget_ms must be 10–200")

        timing_budget_us = timing_budget_ms * 1000
        macro_period_us  = (2304 * (0x40000000 // osc_frequency)) >> 6

        if inter_measurement_ms == 0:
            self._wr_dword(_INTERMEASUREMENT_MS, 0)
            timing_budget_us -= 2500

        elif inter_measurement_ms > timing_budget_ms:
            clock_pll = self._rd_word(_RESULT__OSC_CALIBRATE_VAL) & 0x3FF
            inter_meas_reg = int(1.055 * inter_measurement_ms * clock_pll)
            self._wr_dword(_INTERMEASUREMENT_MS, inter_meas_reg)
            timing_budget_us -= 4300
            timing_budget_us //= 2

        else:
            raise VL53L4CDError(
                "inter_measurement_ms must be 0 (continuous) "
                "or > timing_budget_ms (autonomous)"
            )

        self._wr_word(_RANGE_CONFIG_A,
                      self._encode_timeout(timing_budget_us, macro_period_us * 16))
        self._wr_word(_RANGE_CONFIG_B,
                      self._encode_timeout(timing_budget_us, macro_period_us * 12))

    def get_range_timing(self):
        tmp       = self._rd_dword(_INTERMEASUREMENT_MS)
        clock_pll = self._rd_word(_RESULT__OSC_CALIBRATE_VAL) & 0x3FF
        inter_ms  = tmp // int(1.065 * clock_pll) if clock_pll else 0

        osc_frequency         = self._rd_word(0x0006)
        range_config_macrop_h = self._rd_word(_RANGE_CONFIG_A)

        macro_period_us = (2304 * (0x40000000 // osc_frequency)) >> 6
        ls_byte = (range_config_macrop_h & 0x00FF) << 4
        ms_byte = (range_config_macrop_h & 0xFF00) >> 8
        ms_byte = 0x04 - (ms_byte - 1) - 1

        macro_period_us *= 16
        budget_ms = (((ls_byte + 1) * (macro_period_us >> 6))
                     - ((macro_period_us >> 6) >> 1)) >> 12

        if ms_byte < 12:
            budget_ms >>= ms_byte

        if tmp == 0:
            budget_ms += 2500
        else:
            budget_ms = budget_ms * 2 + 4300

        budget_ms //= 1000
        return int(budget_ms), int(inter_ms)

    def set_offset(self, offset_mm):
        temp = (offset_mm * 4) & 0xFFFF
        self._wr_word(_RANGE_OFFSET_MM, temp)
        self._wr_word(_INNER_OFFSET_MM, 0)
        self._wr_word(_OUTER_OFFSET_MM, 0)

    def get_offset(self):
        temp = self._rd_word(_RANGE_OFFSET_MM)
        temp = (temp << 3) >> 5
        if temp > 1024:
            temp -= 2048
        return temp

    def set_xtalk(self, xtalk_kcps):
        self._wr_word(_XTALK_X_PLANE_GRADIENT_KCPS, 0)
        self._wr_word(_XTALK_Y_PLANE_GRADIENT_KCPS, 0)
        self._wr_word(_XTALK_PLANE_OFFSET_KCPS, (xtalk_kcps << 9) & 0xFFFF)

    def get_xtalk(self):
        raw = self._rd_word(_XTALK_PLANE_OFFSET_KCPS)
        return round(raw / 512.0)

    def set_detection_thresholds(self, distance_low_mm, distance_high_mm, window):
        self._wr_byte(_SYSTEM__INTERRUPT, window)
        self._wr_word(_THRESH_HIGH, distance_high_mm)
        self._wr_word(_THRESH_LOW,  distance_low_mm)

    def get_detection_thresholds(self):
        high   = self._rd_word(_THRESH_HIGH)
        low    = self._rd_word(_THRESH_LOW)
        window = self._rd_byte(_SYSTEM__INTERRUPT) & 0x07
        return low, high, window

    def set_signal_threshold(self, signal_kcps):
        self._wr_word(_MIN_COUNT_RATE_RTN_LIMIT_MCPS, signal_kcps >> 3)

    def get_signal_threshold(self):
        return self._rd_word(_MIN_COUNT_RATE_RTN_LIMIT_MCPS) << 3

    def set_sigma_threshold(self, sigma_mm):
        if sigma_mm > (0xFFFF >> 2):
            raise VL53L4CDError("sigma_mm too large (max 16383)")
        self._wr_word(_RANGE_CONFIG__SIGMA_THRESH, sigma_mm << 2)

    def get_sigma_threshold(self):
        return self._rd_word(_RANGE_CONFIG__SIGMA_THRESH) >> 2

    def start_temperature_update(self):
        self._wr_byte(_VHV_CONFIG__TIMEOUT_MACROP_LOOP_BOUND, 0x81)
        self._wr_byte(0x0B, 0x92)
        self.start_ranging()

        deadline = time.ticks_add(time.ticks_ms(), 1000)
        while not self.data_ready():
            if time.ticks_diff(deadline, time.ticks_ms()) <= 0:
                raise VL53L4CDError("temperature update timed out")
            time.sleep_ms(1)

        self.clear_interrupt()
        self.stop_ranging()
        self._wr_byte(_VHV_CONFIG__TIMEOUT_MACROP_LOOP_BOUND, 0x09)
        self._wr_byte(0x0B, 0x00)

    def _init(self):
        deadline = time.ticks_add(time.ticks_ms(), 1000)
        while True:
            if self._rd_byte(_FIRMWARE__SYSTEM_STATUS) == 0x03:
                break
            if time.ticks_diff(deadline, time.ticks_ms()) <= 0:
                raise VL53L4CDError("sensor boot timed out")
            time.sleep_ms(1)

        for i, val in enumerate(_DEFAULT_CONFIGURATION):
            self._wr_byte(0x2D + i, val)

        self._wr_byte(_SYSTEM_START, 0x40)
        deadline = time.ticks_add(time.ticks_ms(), 1000)
        while not self.data_ready():
            if time.ticks_diff(deadline, time.ticks_ms()) <= 0:
                raise VL53L4CDError("VHV calibration timed out")
            time.sleep_ms(1)

        self.clear_interrupt()
        self.stop_ranging()
        self._wr_byte(_VHV_CONFIG__TIMEOUT_MACROP_LOOP_BOUND, 0x09)
        self._wr_byte(0x0B, 0x00)
        self._wr_word(0x0024, 0x0500)

        self.set_range_timing(50, 0)

    def _wr_byte(self, reg, val):
        self._i2c.writeto(self._addr, bytes([(reg >> 8) & 0xFF, reg & 0xFF, val & 0xFF]))

    def _wr_word(self, reg, val):
        self._i2c.writeto(self._addr, bytes([(reg >> 8) & 0xFF, reg & 0xFF, (val >> 8) & 0xFF, val & 0xFF]))

    def _wr_dword(self, reg, val):
        self._i2c.writeto(self._addr, bytes([(reg >> 8) & 0xFF, reg & 0xFF, (val >> 24) & 0xFF, (val >> 16) & 0xFF, (val >> 8) & 0xFF, val & 0xFF]))

    def _rd_byte(self, reg):
        self._i2c.writeto(self._addr, bytes([(reg >> 8) & 0xFF, reg & 0xFF]))
        return self._i2c.readfrom(self._addr, 1)[0]

    def _rd_word(self, reg):
        self._i2c.writeto(self._addr, bytes([(reg >> 8) & 0xFF, reg & 0xFF]))
        d = self._i2c.readfrom(self._addr, 2)
        return (d[0] << 8) | d[1]

    def _rd_dword(self, reg):
        self._i2c.writeto(self._addr, bytes([(reg >> 8) & 0xFF, reg & 0xFF]))
        d = self._i2c.readfrom(self._addr, 4)
        return (d[0] << 24) | (d[1] << 16) | (d[2] << 8) | d[3]

    @staticmethod
    def _encode_timeout(timing_budget_us, macro_period_x):
        tb = timing_budget_us << 12
        denom = macro_period_x >> 6
        ls_byte = ((tb + (denom >> 1)) // denom) - 1

        ms_byte = 0
        while ls_byte & 0xFFFFFF00:
            ls_byte >>= 1
            ms_byte  += 1

        return ((ms_byte << 8) | (ls_byte & 0xFF)) & 0xFFFF