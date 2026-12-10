#!/usr/bin/env python3
"""Generate the OpenVAG Rev A schematic from a reviewed component/net definition.

This is a build tool, not a source of truth: the generated .kicad_sch is committed and can be
edited in KiCad. Re-running this script overwrites it, so schematic edits must be reflected here.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from kicad_sch_api import create_schematic, get_symbol_cache

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "lib" / "openvag.kicad_sym"
OUT = ROOT / "openvag.kicad_sch"

# ---------------------------------------------------------------------------
# Component definition.  ref: (lib_id, value, footprint, mpn, manufacturer, description, dnp)
# ---------------------------------------------------------------------------
C = {
    # Input protection
    "F1": ("Device:Polyfuse", "0.75A/30V", "Fuse:Fuse_1206_3216Metric",
           "0ZCK0075FF2E", "Bel Fuse", "Resettable PTC fuse, 0.75 A hold", False),
    "D1": ("Device:D_TVS", "SMCJ33CA", "Diode_SMD:D_SMC",
           "SMCJ33CA", "Littelfuse", "1500 W bidirectional TVS, 33 V standoff", False),
    "Q1": ("Transistor_FET:Q_PMOS_GDS", "DMPH6050SK3Q-13", "Package_TO_SOT_SMD:TO-252-2",
           "DMPH6050SK3Q-13", "Diodes Inc.", "AEC-Q101 P-MOSFET, -60 V, 50 mOhm", False),
    "D2": ("Device:D_Zener", "BZT52C15", "Diode_SMD:D_SOD-123",
           "BZT52C15-7-F", "Diodes Inc.", "15 V zener, gate clamp", False),
    "R1": ("Device:R", "100k", "Resistor_SMD:R_0603_1608Metric",
           "RC0603FR-07100KL", "Yageo", "Resistor 100k 1%", False),
    "R2": ("Device:R", "10k", "Resistor_SMD:R_0603_1608Metric",
           "RC0603FR-0710KL", "Yageo", "Resistor 10k 1%", False),
    "C1": ("Device:C", "10uF/50V", "Capacitor_SMD:C_1210_3225Metric",
           "GRM32ER71H106KA12L", "Murata", "10 uF 50 V X7R", False),
    "C2": ("Device:C", "10uF/50V", "Capacitor_SMD:C_1210_3225Metric",
           "GRM32ER71H106KA12L", "Murata", "10 uF 50 V X7R", False),
    "C3": ("Device:C", "100nF/50V", "Capacitor_SMD:C_0603_1608Metric",
           "CL10B104KB8NNNC", "Samsung", "100 nF 50 V X7R", False),
    "D3": ("Device:D_TVS", "SMCJ33CA (DNP)", "Diode_SMD:D_SMC",
           "SMCJ33CA", "Littelfuse", "Optional second clamp, DNP", True),

    # 5 V buck
    "U3": ("Regulator_Switching:LM5164DDA", "LM5164QDDARQ1",
           "Package_SO:HSOP-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.1mm",
           "LM5164QDDARQ1", "Texas Instruments", "100 V, 1 A synchronous buck, AEC-Q100", False),
    "R4": ("Device:R", "100k", "Resistor_SMD:R_0603_1608Metric",
           "RC0603FR-07100KL", "Yageo", "FB top 100k 1%", False),
    "R5": ("Device:R", "30.1k", "Resistor_SMD:R_0603_1608Metric",
           "RC0603FR-0730K1L", "Yageo", "FB bottom 30.1k 1%", False),
    "R6": ("Device:R", "100k", "Resistor_SMD:R_0603_1608Metric",
           "RC0603FR-07100KL", "Yageo", "UVLO top 100k 1%", False),
    "R7": ("Device:R", "22k", "Resistor_SMD:R_0603_1608Metric",
           "RC0603FR-0722KL", "Yageo", "UVLO bottom 22k 1%", False),
    "R8": ("Device:R", "100k", "Resistor_SMD:R_0603_1608Metric",
           "RC0603FR-07100KL", "Yageo", "PGOOD pull-up 100k", False),
    "R9": ("Device:R", "32.4k", "Resistor_SMD:R_0603_1608Metric",
           "RC0603FR-0732K4L", "Yageo", "RON 32.4k 1%", False),
    "C4": ("Device:C", "2.2nF/50V", "Capacitor_SMD:C_0603_1608Metric",
           "CL10B222KB8NNNC", "Samsung", "Bootstrap 2.2 nF", False),
    "C5": ("Device:C", "10uF/50V", "Capacitor_SMD:C_1210_3225Metric",
           "GRM32ER71H106KA12L", "Murata", "Input 10 uF 50 V", False),
    "C6": ("Device:C", "100nF/50V", "Capacitor_SMD:C_0603_1608Metric",
           "CL10B104KB8NNNC", "Samsung", "Input 100 nF", False),
    "L1": ("Device:L", "22uH", "Inductor_SMD:L_6.3x6.3_H3",
           "744774122", "Wurth Elektronik", "22 uH, 1.5 A shielded", False),
    "C7": ("Device:C", "22uF/10V", "Capacitor_SMD:C_1210_3225Metric",
           "GRM32ER61A226KE20L", "Murata", "Output 22 uF 10 V", False),
    "C8": ("Device:C", "22uF/10V", "Capacitor_SMD:C_1210_3225Metric",
           "GRM32ER61A226KE20L", "Murata", "Output 22 uF 10 V", False),
    "C9": ("Device:C", "100nF/50V", "Capacitor_SMD:C_0603_1608Metric",
           "CL10B104KB8NNNC", "Samsung", "Output 100 nF", False),
    "C29": ("Device:C", "100nF/50V", "Capacitor_SMD:C_0603_1608Metric",
           "CL10B104KB8NNNC", "Samsung", "UVLO filter 100 nF", False),
    "D9": ("Device:D_Schottky", "SS14", "Diode_SMD:D_SMA",
           "SS14", "Vishay", "1 A 40 V Schottky, ORing", False),
    "C10": ("Device:C", "10uF/10V", "Capacitor_SMD:C_1210_3225Metric",
            "GRM32ER61A106KA01L", "Murata", "5V_SYS bulk", False),
    "C11": ("Device:C", "100nF/50V", "Capacitor_SMD:C_0603_1608Metric",
            "CL10B104KB8NNNC", "Samsung", "5V_SYS decoupling", False),


    # 3.3 V LDO and LEDs
    "U4": ("openvag:TPS7B8233", "TPS7B8233QDGNRQ1",
           "Package_SO:HVSSOP-8-1EP_3x3mm_P0.65mm_EP1.57x1.89mm",
           "TPS7B8233QDGNRQ1", "Texas Instruments", "40 V, 300 mA, 3.3 V LDO, AEC-Q100", False),
    "R10": ("Device:R", "100k", "Resistor_SMD:R_0603_1608Metric",
            "RC0603FR-07100KL", "Yageo", "LDO EN pull-up", False),
    "C12": ("Device:C", "1uF/16V", "Capacitor_SMD:C_0603_1608Metric",
            "CL10B105KO8NNNC", "Samsung", "LDO input 1 uF", False),
    "C13": ("Device:C", "10uF/10V", "Capacitor_SMD:C_1210_3225Metric",
            "GRM32ER61A106KA01L", "Murata", "LDO output 10 uF", False),
    "C14": ("Device:C", "100nF/50V", "Capacitor_SMD:C_0603_1608Metric",
            "CL10B104KB8NNNC", "Samsung", "LDO output 100 nF", False),
    "LED1": ("Device:LED", "Green", "LED_SMD:LED_0603_1608Metric",
             "APT1608SGC", "Kingbright", "Power LED", False),
    "R11": ("Device:R", "1k", "Resistor_SMD:R_0603_1608Metric",
            "RC0603FR-071KL", "Yageo", "Power LED resistor", False),
    "LED2": ("Device:LED", "Blue", "LED_SMD:LED_0603_1608Metric",
             "APT1608SBC", "Kingbright", "Status LED", False),
    "R12": ("Device:R", "1k", "Resistor_SMD:R_0603_1608Metric",
            "RC0603FR-071KL", "Yageo", "Status LED resistor", False),
    "LED3": ("Device:LED", "Amber", "LED_SMD:LED_0603_1608Metric",
             "APT1608SYC", "Kingbright", "CAN activity LED", False),
    "R13": ("Device:R", "1k", "Resistor_SMD:R_0603_1608Metric",
            "RC0603FR-071KL", "Yageo", "CAN LED resistor", False),

    # USB
    "J2": ("Connector:USB_C_Receptacle_USB2.0_16P", "USB-C",
           "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12",
           "TYPE-C-31-M-12", "HRO", "USB-C 16-pin receptacle", False),
    "R14": ("Device:R", "5.1k", "Resistor_SMD:R_0603_1608Metric",
            "RC0603FR-075K1L", "Yageo", "CC1 Rd", False),
    "R15": ("Device:R", "5.1k", "Resistor_SMD:R_0603_1608Metric",
            "RC0603FR-075K1L", "Yageo", "CC2 Rd", False),
    "U6": ("Power_Protection:USBLC6-2SC6", "USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6",
           "USBLC6-2SC6", "STMicroelectronics", "USB ESD protection", False),
    "R16": ("Device:R", "22", "Resistor_SMD:R_0603_1608Metric",
            "RC0603FR-0722RL", "Yageo", "USB D- series", False),
    "R17": ("Device:R", "22", "Resistor_SMD:R_0603_1608Metric",
            "RC0603FR-0722RL", "Yageo", "USB D+ series", False),
    "C15": ("Device:C", "1uF/10V", "Capacitor_SMD:C_0603_1608Metric",
            "CL10B105KP8NNNC", "Samsung", "USB VBUS 1 uF", False),
    "D8": ("Device:D_Schottky", "SS14", "Diode_SMD:D_SMA",
           "SS14", "Vishay", "USB VBUS ORing", False),

    # ESP32-S3
    "U1": ("RF_Module:ESP32-S3-WROOM-1", "ESP32-S3-WROOM-1-N8R2",
           "RF_Module:ESP32-S3-WROOM-1",
           "ESP32-S3-WROOM-1-N8R2", "Espressif", "ESP32-S3, 8 MB flash, 2 MB PSRAM", False),
    "R18": ("Device:R", "10k", "Resistor_SMD:R_0603_1608Metric",
            "RC0603FR-0710KL", "Yageo", "EN pull-up", False),
    "C16": ("Device:C", "100nF/50V", "Capacitor_SMD:C_0603_1608Metric",
            "CL10B104KB8NNNC", "Samsung", "EN RC", False),
    "SW1": ("Switch:SW_Push", "RESET", "Button_Switch_SMD:SW_Push_1TS009xxxx-xxxx-xxxx_6x6x5mm",
            "TS-1088-AR02016", "XKB", "Reset button", False),
    "SW2": ("Switch:SW_Push", "BOOT", "Button_Switch_SMD:SW_Push_1TS009xxxx-xxxx-xxxx_6x6x5mm",
            "TS-1088-AR02016", "XKB", "Boot button", False),
    "R19": ("Device:R", "10k", "Resistor_SMD:R_0603_1608Metric",
            "RC0603FR-0710KL", "Yageo", "BOOT pull-up", False),
    "C17": ("Device:C", "100nF/50V", "Capacitor_SMD:C_0603_1608Metric",
            "CL10B104KB8NNNC", "Samsung", "BOOT debounce", False),
    "R20": ("Device:R", "10k", "Resistor_SMD:R_0603_1608Metric",
            "RC0603FR-0710KL", "Yageo", "GPIO46 pulldown", False),
    "R21": ("Device:R", "10k", "Resistor_SMD:R_0603_1608Metric",
            "RC0603FR-0710KL", "Yageo", "GPIO45 pulldown", False),
    "C18": ("Device:C", "10uF/10V", "Capacitor_SMD:C_0805_2012Metric",
            "CL21A106KPFNNNE", "Samsung", "3V3 bulk", False),
    "C19": ("Device:C", "100nF/50V", "Capacitor_SMD:C_0603_1608Metric",
            "CL10B104KB8NNNC", "Samsung", "3V3 decoupling", False),
    "R22": ("Device:R", "10k", "Resistor_SMD:R_0603_1608Metric",
            "RC0603FR-0710KL", "Yageo", "CAN TXD pull-up", False),
    "R23": ("Device:R", "100k", "Resistor_SMD:R_0603_1608Metric",
            "RC0603FR-07100KL", "Yageo", "CAN silent pulldown", False),
    "J3": ("Connector_Generic:Conn_01x03", "CAN SILENT", "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical",
           "PZ254V-11-03P", "XKB", "CAN silent-mode jumper", False),

    # CAN
    "U2": ("Interface_CAN_LIN:TJA1051T-3", "TJA1051T/3,118", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
           "TJA1051T/3,118", "NXP", "High-speed CAN transceiver, 3.3 V VIO", False),
    "C22": ("Device:C", "100nF/50V", "Capacitor_SMD:C_0603_1608Metric",
            "CL10B104KB8NNNC", "Samsung", "CAN VCC decoupling", False),
    "C23": ("Device:C", "100nF/50V", "Capacitor_SMD:C_0603_1608Metric",
            "CL10B104KB8NNNC", "Samsung", "CAN VIO decoupling", False),
    "D4": ("openvag:PESD2CAN", "PESD2CAN", "Package_TO_SOT_SMD:SOT-23",
           "PESD2CAN,215", "Nexperia", "Dual CAN ESD protection", False),
    "L2": ("Device:L_Coupled", "51uH CMC (DNP)", "Inductor_SMD:L_CommonMode_Wuerth_WE-SL2",
           "744232090", "Wurth Elektronik", "Optional common-mode choke, DNP", True),
    "R30": ("Device:R", "0R", "Resistor_SMD:R_0603_1608Metric",
            "RC0603JR-070RL", "Yageo", "0R link / optional CMC bypass", False),
    "R31": ("Device:R", "0R", "Resistor_SMD:R_0603_1608Metric",
            "RC0603JR-070RL", "Yageo", "0R link / optional CMC bypass", False),
    "R42": ("Device:R", "60.4R (DNP)", "Resistor_SMD:R_0603_1608Metric",
            "RC0603FR-0760R4L", "Yageo", "Split termination, DNP bench only", True),
    "R43": ("Device:R", "60.4R (DNP)", "Resistor_SMD:R_0603_1608Metric",
            "RC0603FR-0760R4L", "Yageo", "Split termination, DNP bench only", True),
    "C28": ("Device:C", "4.7nF (DNP)", "Capacitor_SMD:C_0603_1608Metric",
            "CL10B472KB8NNNC", "Samsung", "Split termination capacitor, DNP", True),

    # K-line
    "U5": ("openvag:L9637D", "L9637D", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
           "L9637D013TR", "STMicroelectronics", "ISO 9141-2 K-line transceiver", False),
    "R35": ("Device:R", "100", "Resistor_SMD:R_0805_2012Metric",
            "RC0805FR-07100RL", "Yageo", "K-line VS series", False),
    "D5": ("Device:D_TVS", "SMBJ22A", "Diode_SMD:D_SMB",
           "SMBJ22A", "Littelfuse", "K-line VS clamp", False),
    "C24": ("Device:C", "10uF/35V", "Capacitor_SMD:C_1210_3225Metric",
            "GRM32ER7YA106KA12L", "Murata", "K-line VS bulk", False),
    "C25": ("Device:C", "100nF/50V", "Capacitor_SMD:C_0603_1608Metric",
            "CL10B104KB8NNNC", "Samsung", "K-line VS decoupling", False),
    "J4": ("Connector_Generic:Conn_01x02", "KLINE EN", "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
           "PZ254V-11-02P", "XKB", "K-line pull-up enable jumper", False),
    "R36": ("Device:R", "510", "Resistor_SMD:R_0805_2012Metric",
            "RC0805FR-07510RL", "Yageo", "K-line pull-up", False),
    "D6": ("Device:D_TVS", "PESD15VL1BA", "Diode_SMD:D_SOD-323",
           "PESD15VL1BA,115", "Nexperia", "K-line ESD protection", False),
    "R37": ("Device:R", "0R", "Resistor_SMD:R_0603_1608Metric",
            "RC0603JR-070RL", "Yageo", "0R link / optional CMC bypass", False),
    "U7": ("Logic_LevelTranslator:SN74LVC1T45DCK", "SN74LVC1T45DCK",
           "Package_TO_SOT_SMD:SOT-363_SC-70-6",
           "SN74LVC1T45DCKR", "Texas Instruments", "K-line TX level shifter", False),
    "U8": ("Logic_LevelTranslator:SN74LVC1T45DCK", "SN74LVC1T45DCK",
           "Package_TO_SOT_SMD:SOT-363_SC-70-6",
           "SN74LVC1T45DCKR", "Texas Instruments", "K-line RX level shifter", False),
    "C26": ("Device:C", "100nF/50V", "Capacitor_SMD:C_0603_1608Metric",
            "CL10B104KB8NNNC", "Samsung", "U7 decoupling", False),
    "C27": ("Device:C", "100nF/50V", "Capacitor_SMD:C_0603_1608Metric",
            "CL10B104KB8NNNC", "Samsung", "U8 decoupling", False),
    "R40": ("Device:R", "10k", "Resistor_SMD:R_0603_1608Metric",
            "RC0603FR-0710KL", "Yageo", "K-line TX fail-safe", False),

    # Senses
    "R24": ("Device:R", "150k", "Resistor_SMD:R_0603_1608Metric",
            "RC0603FR-07150KL", "Yageo", "VBAT sense top", False),
    "R25": ("Device:R", "10k", "Resistor_SMD:R_0603_1608Metric",
            "RC0603FR-0710KL", "Yageo", "VBAT sense bottom", False),
    "C20": ("Device:C", "100nF/50V", "Capacitor_SMD:C_0603_1608Metric",
            "CL10B104KB8NNNC", "Samsung", "VBAT sense filter", False),
    "D10": ("Device:D_Zener", "BZT52C3V3", "Diode_SMD:D_SOD-123",
            "BZT52C3V3-7-F", "Diodes Inc.", "VBAT sense clamp", False),
    "R26": ("Device:R", "150k", "Resistor_SMD:R_0603_1608Metric",
            "RC0603FR-07150KL", "Yageo", "IGN sense top", False),
    "R27": ("Device:R", "22k", "Resistor_SMD:R_0603_1608Metric",
            "RC0603FR-0722KL", "Yageo", "IGN sense bottom", False),
    "C21": ("Device:C", "100nF/50V", "Capacitor_SMD:C_0603_1608Metric",
            "CL10B104KB8NNNC", "Samsung", "IGN sense filter", False),
    "D11": ("Device:D_Zener", "BZT52C3V3", "Diode_SMD:D_SOD-123",
            "BZT52C3V3-7-F", "Diodes Inc.", "IGN sense clamp", False),

    # Connector and test points
    "J1": ("Connector_Generic:Conn_01x06", "OBD PIGTAIL",
           "Connector_JST:JST_GH_SM06B-GHS-TB_1x06-1MP_P1.25mm_Horizontal",
           "SM06B-GHS-TB(LF)(SN)", "JST", "6-pin OBD pigtail connector", False),
}

# Test points are generated separately.
for i in range(1, 15):
    C[f"TP{i}"] = ("Connector:TestPoint", f"TP{i}", "TestPoint:TestPoint_Pad_D1.5mm",
                   "TestPoint", "Generic", "Test point", False)

# ---------------------------------------------------------------------------
# Net definition: (ref, pin) -> net name
# ---------------------------------------------------------------------------
N: dict[tuple[str, str], str] = {}

def net(name: str, *pins: tuple[str, str]) -> None:
    for p in pins:
        if p in N and N[p] != name:
            raise SystemExit(f"pin {p} assigned to {N[p]} and {name}")
        N[p] = name

# Power input
net("VBAT", ("J1", "1"), ("F1", "1"))
net("VBAT_F", ("F1", "2"), ("D1", "1"), ("Q1", "3"), ("R1", "2"), ("D2", "1"))
net("GND", ("D1", "2"), ("R2", "2"))
net("Q1_G", ("Q1", "1"), ("R1", "1"), ("R2", "1"), ("D2", "2"))
net("VBAT_PROT", ("Q1", "2"), ("C1", "1"), ("C2", "1"), ("C3", "1"),
    ("U3", "2"), ("R6", "1"), ("R24", "1"), ("R35", "1"), ("D3", "1"), ("TP1", "1"))
net("GND", ("C1", "2"), ("C2", "2"), ("C3", "2"), ("D3", "2"), ("TP4", "1"))

# Buck
net("BUCK_EN", ("U3", "3"), ("R6", "2"), ("R7", "1"), ("C29", "1"))
net("GND", ("R7", "2"), ("C29", "2"), ("U3", "1"), ("U3", "9"))
net("VBAT_PROT", ("C5", "1"), ("C6", "1"))
net("GND", ("C5", "2"), ("C6", "2"))
net("RON_5V", ("U3", "4"), ("R9", "1"))
net("GND", ("R9", "2"))
net("FB_5V", ("U3", "5"), ("R4", "2"), ("R5", "1"))
net("GND", ("R5", "2"))
net("BUCK_PGOOD", ("U3", "6"), ("R8", "2"), ("TP11", "1"), ("U1", "7"))
net("BST_5V", ("U3", "7"), ("C4", "2"))
net("SW_5V", ("U3", "8"), ("C4", "1"), ("L1", "1"))
net("5V_BUCK", ("L1", "2"), ("C7", "1"), ("C8", "1"), ("C9", "1"), ("R4", "1"), ("D9", "2"))
net("5V_SYS", ("D9", "1"), ("D8", "1"), ("C10", "1"), ("C11", "1"),
    ("U4", "1"), ("U2", "3"), ("U5", "3"), ("U7", "6"), ("U8", "6"),
    ("C22", "1"), ("C26", "1"), ("C27", "1"), ("TP2", "1"))
net("GND", ("C7", "2"), ("C8", "2"), ("C9", "2"), ("C10", "2"), ("C11", "2"),
    ("C22", "2"), ("C26", "2"), ("C27", "2"))
net("3V3", ("U4", "8"), ("C13", "1"), ("C14", "1"), ("U1", "2"), ("C18", "1"), ("C19", "1"),
    ("R18", "1"), ("R19", "1"), ("R8", "1"), ("R22", "1"), ("U2", "5"), ("U7", "1"), ("U8", "1"),
    ("U7", "4"), ("LED1", "2"), ("LED2", "2"), ("LED3", "2"), ("TP3", "1"), ("J3", "3"),
    ("C23", "1"))
net("5V_SYS", ("C12", "1"), ("R10", "1"))
net("GND", ("C12", "2"), ("C23", "2"))
net("GND", ("U4", "4"), ("U4", "5"), ("U4", "6"), ("U4", "9"), ("C13", "2"), ("C14", "2"),
    ("C18", "2"), ("C19", "2"), ("C16", "2"), ("C17", "2"), ("SW1", "2"), ("SW2", "2"),
    ("R20", "2"), ("R21", "2"), ("R23", "2"), ("J3", "1"), ("R11", "2"))
net("LDO_EN", ("U4", "2"), ("R10", "2"))

# USB
net("USB_VBUS", ("J2", "A4"), ("J2", "A9"), ("J2", "B4"), ("J2", "B9"),
    ("U6", "5"), ("C15", "1"), ("D8", "2"))
net("GND", ("J2", "A1"), ("J2", "A12"), ("J2", "B1"), ("J2", "B12"), ("J2", "SH"),
    ("C15", "2"), ("U6", "2"), ("R14", "2"), ("R15", "2"))
net("USB_CC1", ("J2", "A5"), ("R14", "1"))
net("USB_CC2", ("J2", "B5"), ("R15", "1"))
net("USB_DP_CON", ("J2", "A6"), ("J2", "B6"), ("U6", "3"))
net("USB_DM_CON", ("J2", "A7"), ("J2", "B7"), ("U6", "1"))
net("USB_DP", ("U6", "4"), ("R17", "1"))
net("USB_DM", ("U6", "6"), ("R16", "1"))
net("USB_DP_ESP", ("R17", "2"), ("U1", "14"))
net("USB_DM_ESP", ("R16", "2"), ("U1", "13"))

# ESP32
net("EN", ("U1", "3"), ("R18", "2"), ("C16", "1"), ("SW1", "1"), ("TP10", "1"))
net("BOOT", ("U1", "27"), ("R19", "2"), ("C17", "1"), ("SW2", "1"))
net("GPIO46_PD", ("U1", "16"), ("R20", "1"))
net("GPIO45_PD", ("U1", "26"), ("R21", "1"))
net("GND", ("U1", "1"), ("U1", "40"), ("U1", "41"))
net("CAN_TX", ("U1", "4"), ("U2", "1"), ("R22", "2"), ("TP8", "1"))
net("CAN_RX", ("U1", "5"), ("U2", "4"), ("TP9", "1"))
net("CAN_SILENT", ("U1", "6"), ("U2", "8"), ("R23", "1"), ("J3", "2"))
net("IGN_SENSE", ("U1", "12"), ("R26", "2"), ("R27", "1"), ("C21", "1"), ("D11", "1"))
net("KLINE_TX", ("U1", "10"), ("U7", "3"))
net("KLINE_RX", ("U1", "11"), ("U8", "3"))
net("VBAT_SENSE", ("U1", "39"), ("R24", "2"), ("R25", "1"), ("C20", "1"), ("D10", "1"), ("TP12", "1"))
net("GND", ("R25", "2"), ("C20", "2"), ("D10", "2"), ("R27", "2"), ("C21", "2"), ("D11", "2"))
net("LED1_K", ("LED1", "1"), ("R11", "1"))
net("LED2_K", ("LED2", "1"), ("R12", "1"))
net("LED3_K", ("LED3", "1"), ("R13", "1"))
net("LED_STAT", ("U1", "31"), ("R12", "2"))
net("LED_CAN", ("U1", "32"), ("R13", "2"))
net("UART0_TX", ("U1", "37"), ("TP13", "1"))
net("UART0_RX", ("U1", "36"), ("TP14", "1"))

# CAN
net("CAN_H_TRX", ("U2", "7"), ("R30", "1"), ("L2", "1"))
net("CAN_L_TRX", ("U2", "6"), ("R31", "1"), ("L2", "3"))
net("CAN_H_BUS", ("R30", "2"), ("L2", "2"), ("D4", "1"), ("J1", "3"), ("R42", "1"), ("TP5", "1"))
net("CAN_L_BUS", ("R31", "2"), ("L2", "4"), ("D4", "2"), ("J1", "4"), ("R43", "1"), ("TP6", "1"))
net("GND", ("U2", "2"), ("D4", "3"))
net("CAN_SPLIT", ("R42", "2"), ("R43", "2"), ("C28", "1"))
net("GND", ("C28", "2"))

# K-line
net("KLINE_VS", ("U5", "7"), ("R35", "2"), ("D5", "1"), ("C24", "1"), ("C25", "1"), ("J4", "1"))
net("GND", ("D5", "2"), ("C24", "2"), ("C25", "2"), ("U5", "5"), ("D6", "2"), ("U7", "2"), ("U8", "2"))
net("KLINE_K", ("U5", "6"), ("R36", "2"), ("D6", "1"), ("R37", "1"))
net("KLINE_PULL", ("J4", "2"), ("R36", "1"))
net("KLINE_BUS", ("R37", "2"), ("J1", "5"), ("TP7", "1"))
net("KLINE_TX_5V", ("U7", "5"), ("U5", "4"), ("R40", "2"))
net("KLINE_RX_5V", ("U8", "5"), ("U5", "1"))
# U7 DIR is tied to VCCA (3V3); U8 DIR is tied to GND (B->A)
net("GND", ("U8", "4"), ("U5", "8"))
# R40 pull-up to 5V_SYS
net("5V_SYS", ("R40", "1"))

# Senses (already above); IGN input and connector
net("IGN_IN", ("J1", "6"), ("R26", "1"))
# GND for connector
net("GND", ("J1", "2"))

# LEDs already netted

# ---------------------------------------------------------------------------
# Placement
# ---------------------------------------------------------------------------
POS: dict[str, tuple[float, float]] = {
    # input protection
    "F1": (40, 50), "D1": (120, 50), "Q1": (200, 50),
    "D2": (40, 120), "R1": (120, 120), "R2": (200, 120),
    "C1": (40, 190), "C2": (120, 190), "C3": (200, 190), "D3": (270, 190),
    # buck
    "U3": (370, 70), "R4": (470, 40), "R5": (530, 40), "R6": (470, 100),
    "R7": (530, 100), "R8": (470, 160), "R9": (530, 160), "C4": (600, 40),
    "C5": (600, 100), "C6": (600, 160), "C29": (600, 220), "L1": (370, 180),
    "C7": (450, 250), "C8": (510, 250), "C9": (570, 250), "D9": (640, 250),
    # LDO / LEDs
    "U4": (760, 70), "R10": (860, 40), "C12": (860, 100), "C13": (860, 160),
    "C14": (760, 160), "LED1": (720, 230), "R11": (760, 230),
    "LED2": (820, 230), "R12": (860, 230), "LED3": (920, 230), "R13": (960, 230),
    # USB
    "J2": (1060, 70), "R14": (1010, 160), "R15": (1070, 160), "U6": (1010, 230),
    "R16": (1080, 230), "R17": (1140, 230), "C15": (1140, 160), "D8": (1080, 300),
    # ESP32
    "U1": (100, 420), "R18": (230, 330), "C16": (280, 330), "SW1": (230, 380),
    "R19": (230, 430), "C17": (280, 430), "SW2": (230, 480),
    "R20": (230, 530), "R21": (280, 530), "C18": (40, 560), "C19": (80, 560),
    "R22": (230, 580), "R23": (280, 580), "J3": (40, 620),
    # CAN
    "U2": (390, 400), "C22": (480, 340), "C23": (540, 340), "D4": (480, 420),
    "L2": (390, 490), "R30": (460, 490), "R31": (530, 490),
    "R42": (600, 490), "R43": (600, 540), "C28": (660, 540),
    "TP5": (330, 550), "TP6": (390, 550), "TP8": (450, 550), "TP9": (510, 550),
    # K-line
    "U5": (740, 400), "R35": (850, 340), "D5": (900, 340), "C24": (950, 340),
    "C25": (1000, 340), "J4": (750, 480), "R36": (810, 480), "D6": (870, 480),
    "R37": (930, 480), "U7": (750, 560), "U8": (810, 560), "C26": (870, 560),
    "C27": (930, 560), "R40": (990, 560), "TP7": (1000, 480),
    # senses
    "R24": (1080, 380), "R25": (1130, 380), "C20": (1170, 380), "D10": (1080, 430),
    "R26": (1080, 500), "R27": (1130, 500), "C21": (1170, 500), "D11": (1080, 550),
    # connector / test points
    "J1": (100, 730), "TP1": (220, 680), "TP2": (270, 680), "TP3": (320, 680),
    "TP4": (370, 680), "TP10": (220, 740), "TP11": (270, 740), "TP12": (320, 740),
    "TP13": (370, 740), "TP14": (420, 740),
    # power OR caps
    "C10": (460, 730), "C11": (510, 730),
    # UART/BOOT etc already
}

# Sanity: every component has a position
missing = [r for r in C if r not in POS]
if missing:
    raise SystemExit(f"missing placement: {missing}")

# PWR_FLAG markers (one per externally supplied power net)
PWR_NETS = ["VBAT", "GND", "VBAT_PROT", "5V_BUCK", "5V_SYS", "USB_VBUS", "KLINE_VS"]

# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
os.environ.setdefault("KICAD_SYMBOL_DIR", str(Path.home() / "Applications/KiCad.app/Contents/SharedSupport/symbols"))
cache = get_symbol_cache()
cache.add_library_path(str(LIB))

sch = create_schematic("OpenVAG Diagnostic Adapter")
sch.set_paper_size("A0")
sch.set_title_block(
    title="OpenVAG Diagnostic Adapter",
    date="2026-12-08",
    rev="A",
    company="OpenVAG open-source project",
    comments={1: "ESP32-S3 / TJA1051T/3 / L9637D - Golf V PQ35 target"},
)

# Add components
for ref, (lib_id, value, footprint, mpn, mfr, desc, dnp) in C.items():
    x, y = POS[ref]
    comp = sch.components.add(lib_id, ref, value, (x, y), footprint=footprint)
    comp.set_property("MPN", mpn)
    comp.set_property("Manufacturer", mfr)
    comp.set_property("Description", desc)
    if dnp:
        comp.set_property("DNP", "yes")

# Add wires + global labels for every netted pin; no-connect for the rest.
nc_pins = {
    ("U1", "8"), ("U1", "9"), ("U1", "15"), ("U1", "17"), ("U1", "18"), ("U1", "19"),
    ("U1", "20"), ("U1", "21"), ("U1", "22"), ("U1", "23"), ("U1", "24"), ("U1", "25"),
    ("U1", "28"), ("U1", "29"), ("U1", "30"), ("U1", "33"), ("U1", "34"), ("U1", "35"),
    ("U1", "38"),
    ("U4", "3"), ("U4", "7"), ("U5", "2"), ("J2", "A8"), ("J2", "B8"),
}

for ref, (lib_id, value, footprint, mpn, mfr, desc, dnp) in C.items():
    x, y = POS[ref]
    for pin in sch.components.get(ref).pins:
        p = (ref, pin.number)
        abs_pos = sch.get_component_pin_position(ref, pin.number)
        if p in N:
            name = N[p]
            # Pin orientation tells which side of the symbol body the connection is on.
            # 0 = left side, 180 = right side, 90 = bottom, 270 = top.
            if pin.rotation == 0:
                end = (abs_pos.x - 6.35, abs_pos.y)
                rot = 180
            elif pin.rotation == 180:
                end = (abs_pos.x + 6.35, abs_pos.y)
                rot = 0
            elif pin.rotation == 90:
                end = (abs_pos.x, abs_pos.y + 6.35)
                rot = 270
            else:
                end = (abs_pos.x, abs_pos.y - 6.35)
                rot = 90
            sch.add_wire((abs_pos.x, abs_pos.y), end)
            sch.add_label(name, end, rotation=rot)
        elif p in nc_pins:
            sch.no_connects.add((abs_pos.x, abs_pos.y))
        elif pin.pin_type in ("power_in", "power_out") and pin.name in ("GND",):
            # Should have been netted; fail loudly rather than silently leaving a floating ground.
            raise SystemExit(f"unconnected ground pin {p}")
        else:
            raise SystemExit(f"unhandled pin {p} ({pin.name}) on {ref}")

# PWR_FLAGs: place them in a strip and connect to the named net via a wire + global label.
for i, name in enumerate(PWR_NETS):
    x = 700 + i * 60
    y = 810
    sch.components.add("power:PWR_FLAG", f"#FLG{i+1:02d}", "PWR_FLAG", (x, y))
    pin = sch.get_component_pin_position(f"#FLG{i+1:02d}", "1")
    end = (pin.x, pin.y + 6.35)
    sch.add_wire((pin.x, pin.y), end)
    sch.add_label(name, end, rotation=270)

# Block titles and frames
blocks = [
    ("INPUT PROTECTION", 20, 20, 280, 210),
    ("5 V BUCK / ORing", 350, 20, 330, 260),
    ("3.3 V LDO + LEDs", 690, 20, 300, 250),
    ("USB-C", 980, 20, 190, 300),
    ("ESP32-S3", 20, 310, 300, 340),
    ("CAN / TP 2.0", 330, 310, 350, 270),
    ("K-LINE", 690, 310, 360, 300),
    ("SENSES", 1040, 310, 140, 260),
    ("OBD CONNECTOR / TEST POINTS", 20, 660, 560, 130),
]
for title, x, y, w, h in blocks:
    sch.add_rectangle((x, y), (x + w, y + h), stroke_width=0.2, fill_type="none")
    sch.add_text(title, (x + 3, y - 3), size=2.0, bold=True)

sch.add_text("OpenVAG Rev A - do not populate R42/R43/C28 or fit L2; no 120 ohm termination on vehicle bus.",
             (20, 815), size=2.0)

sch.save(OUT)
print(f"wrote {OUT}")
