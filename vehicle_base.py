"""
================================================================================
BEAPER - Abstract Vehicle Interface Contract
Module: vehicle_base.py
Author: Custom vehicle generation by cache4pat
        Digital Assistant Support: GEMINI
Legacy Ancestry: Part of modernized system_HAL structuring.
Description: Defines standard structural methods for all vehicle types (Polymorphism).
================================================================================
"""

class VehicleBase:
    def drive_forward(self): raise NotImplementedError
    def drive_reverse(self): raise NotImplementedError
    def spin_left(self): raise NotImplementedError
    def spin_right(self): raise NotImplementedError
    def motors_stop(self): raise NotImplementedError
    def get_battery_voltage(self): raise NotImplementedError
    def check_edge(self): raise NotImplementedError
    def cleanup(self): raise NotImplementedError