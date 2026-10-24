"""
================================================================================
MicroPython MPU6050 I2C Driver
Module: SixAxisTrackingDevice_mpu6050.py
Author: Custom vehicle generation by cache4pat
        Digital Assistant Support: GEMINI
Legacy Ancestry: 'mpu6050_v2.py' August 1, 2026 
v2 UPDATE: Sept 25, 2026 expanding init function, adding def get_accel_data(self)
Description: Lightweight, bare-metal MicroPython driver for reading raw accelerometer,
             gyroscope, and Z-axis yaw values from an MPU-6050 sensor via I2C.
================================================================================
"""

import struct
from machine import I2C

class MPU6050:
    def __init__(self, i2c, addr=0x68):
        self.i2c = i2c
        self.addr = addr
        try:
            self.i2c.writeto_mem(self.addr, 0x6B, b'\x00')
        except Exception as e:
            print("MPU6050 init error:", e)

    def get_raw_values(self):
        data = self.i2c.readfrom_mem(self.addr, 0x3B, 14)
        v = struct.unpack('>hhhhhhh', data)
        return {
            'Ax': v[0], 'Ay': v[1], 'Az': v[2],
            'Temp': v[3] / 340.0 + 36.53,
            'Gx': v[4], 'Gy': v[5], 'Gz': v[6]
        }

    def get_gyro_z(self):
        """Returns raw Z-axis gyro value (Yaw rate)."""
        data = self.i2c.readfrom_mem(self.addr, 0x47, 2)
        return struct.unpack('>h', data)[0]

    def get_accel_data(self):
        """
        Reads raw 16-bit accelerometer data (Registers 0x3B to 0x40).
        Returns a dict with 'x', 'y', and 'z' integer values.
        """
        try:
            raw = self.i2c.readfrom_mem(self.addr, 0x3B, 6)
            ax, ay, az = struct.unpack('>hhh', raw)
            return {'x': ax, 'y': ay, 'z': az}
        except Exception as e:
            print("MPU6050 accel read error:", e)
            return {'x': 0, 'y': 0, 'z': 0}