#!/usr/bin/env python3
"""Generate the KiCad schematic of ReplicantSynth (hierarchical, global-label connectivity).
Run: python3 tools/gen_schematic.py -> hardware/synth/*.kicad_sch + project files

Standalone Syntakt-style modular synthesizer powered by:
  - Rockchip RK3566 (U1) + 2 GB LPDDR4X CXDB4CBAM-MK-A (U2, consigned) + RK817-5 PMIC/Audio Codec (U8)
  - Stereo Audio Out (J2, 3.5mm TRS) + MIDI IN/OUT (J7/J8, 3.5mm TRS-A) + USB-C (J4) + microSD (J6)
  - 2.0" IPS TFT 240x320 ST7789 SPI display header (J9, DNP)
  - 8x EC11 rotary encoders (ENC1..ENC8, DNP) + 24x SMD tactile keys (4x6 N-key rollover matrix)
"""
import csv, re, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import sch
from rename_ddr_nets import new as ddr_net

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "hardware" / "synth"
PROJ = "replicant_synth"
ROOT_UUID = sch.uid("rsynth_root")
RR = sch.Lib("rr", OUT / "rr.kicad_sym")
STK = {n: sch.Lib(n, sch.STOCK / f"{n}.kicad_sym") for n in
       ("Device", "Connector", "Connector_Audio", "Connector_Generic", "Isolator", "74xGxx", "Switch", "power")}

FP = dict(
    c04="Capacitor_SMD:C_0402_1005Metric",
    c06="Capacitor_SMD:C_0603_1608Metric",
    r04="Resistor_SMD:R_0402_1005Metric",
    ind="Inductor_SMD:L_Cenker_CKCS252010",
    xt32="Crystal:Crystal_SMD_3215-2Pin_3.2x1.5mm",
    xt24="Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
    sot5="Package_TO_SOT_SMD:SOT-23-5",
    so6="Package_SO:SO-5-6_4.55x3.7mm_P1.27mm",
    sod323="Diode_SMD:D_SOD-323",
    usbc="Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12",
    sd="Connector_Card:microSD_HC_Hirose_DM3AT-SF-PEJM5",
    trs="Connector_Audio:Jack_3.5mm_CUI_SJ-3523-SMT_Horizontal",
    jst2="Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical",
    hdr8="Connector_PinHeader_2.54mm:PinHeader_1x08_P2.54mm_Vertical",
    sw="Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A",
    enc="Rotary_Encoder:RotaryEncoder_Alps_EC11E-Switch_Vertical_H20mm",
)

CNT = {}


class Page(sch.Sheet):
    def __init__(self, name, title, paper="A1"):
        super().__init__(PROJ, ROOT_UUID, "/" + sch.uid("sheet", name), title, paper)
        self.name = name
        for l in (RR, *STK.values()):
            self.lib(l)
        self.cnt = CNT

    def ref(self, p):
        self.cnt[p] = self.cnt.get(p, 0) + 1
        return f"{p}{self.cnt[p]}"

    def ext(self, lib_id, unit=1):
        nick, name = lib_id.split(":")
        pins = self.libs[nick].pinsets(name).get(unit) or self.libs[nick].pinsets(name)[1]
        xs = [p[2] for p in pins]; ys = [p[3] for p in pins]
        return min(xs), max(xs), min(ys), max(ys)

    def put(self, lib_id, ref, value, fp, cx, cy, unit=1, labels=None, nc=(), ds="~"):
        x0, x1, y0, y1 = self.ext(lib_id, unit)
        g = lambda v: round(v / 1.27) * 1.27
        self.place(lib_id, ref, value, fp, g(g(cx) - x0), g(g(cy) + y1), unit, labels, nc, ds)
        return x1 - x0, y1 - y0

    def C(self, val, a, b, x, y, fp=None):
        fp = fp or (FP["c04"] if float(val.rstrip("uFpn").replace("n", "") or 0) < 1 or val.endswith(("nF", "pF")) else FP["c06"])
        self.put("Device:C", self.ref("C"), val, fp, x, y, labels={"1": a, "2": b})

    def R(self, val, a, b, x, y):
        self.put("Device:R", self.ref("R"), val, FP["r04"], x, y, labels={"1": a, "2": b})

    def L(self, val, a, b, x, y):
        self.put("Device:L", self.ref("L"), val, FP["ind"], x, y, labels={"1": a, "2": b})


def caps_row(pg, specs, x, y, dx=12, per_row=12, dy=14):
    for i, (v, a, b) in enumerate(specs):
        pg.C(v, a, b, x + (i % per_row) * dx, y + (i // per_row) * dy)


dram_map = {r["lpddr4_ball"]: r for r in csv.DictReader(open(ROOT / "hardware/memory/rk3566_lpddr4_map.csv"))}

# RK3566 GPIO -> net (all verified against rr.kicad_sym)
GPIO = {
    # PMIC & system control
    "GPIO0_B1": "I2C0_SCL", "GPIO0_B2": "I2C0_SDA",
    "GPIO0_A2": "PMIC_SLEEP", "GPIO0_A3": "PMIC_INT", "GPIO0_B0": "CLK32K",
    # Debug UART2
    "GPIO0_D1": "UART2_TX", "GPIO0_D0": "UART2_RX",
    # Audio I2S1 <-> RK817-5 internal codec
    "GPIO1_A2": "I2S1_MCLK", "GPIO1_A3": "I2S1_SCLK", "GPIO1_A5": "I2S1_LRCK",
    "GPIO1_A7": "I2S1_SDO", "GPIO1_B3": "I2S1_SDI",
    # microSD
    "GPIO1_D5": "SD_D0", "GPIO1_D6": "SD_D1", "GPIO1_D7": "SD_D2", "GPIO2_A0": "SD_D3",
    "GPIO2_A1": "SD_CMD", "GPIO2_A2": "SD_CLK", "GPIO0_A4": "SD_DET",
    # MIDI UART8_M0 (31,250 baud)
    "GPIO2_C5": "MIDI_TX", "GPIO2_C6": "MIDI_RX",
    # 2.0" IPS TFT ST7789 SPI3 display
    "GPIO4_C2": "DISP_SCLK", "GPIO4_C3": "DISP_MOSI", "GPIO4_C6": "DISP_CS",
    "GPIO4_C4": "DISP_DC", "GPIO4_C5": "DISP_RST", "GPIO4_C7": "DISP_BL",
    # 8x Rotary Encoders (A, B, SW) — direct GPIOs with internal pull-ups
    "GPIO3_A1": "ENC1_A", "GPIO3_A2": "ENC1_B", "GPIO3_A3": "ENC1_SW",
    "GPIO3_A4": "ENC2_A", "GPIO3_A5": "ENC2_B", "GPIO3_A6": "ENC2_SW",
    "GPIO3_A7": "ENC3_A", "GPIO3_B0": "ENC3_B", "GPIO3_B1": "ENC3_SW",
    "GPIO3_B2": "ENC4_A", "GPIO3_B3": "ENC4_B", "GPIO3_B4": "ENC4_SW",
    "GPIO3_B5": "ENC5_A", "GPIO3_B6": "ENC5_B", "GPIO3_B7": "ENC5_SW",
    "GPIO3_C0": "ENC6_A", "GPIO3_C1": "ENC6_B", "GPIO3_C2": "ENC6_SW",
    "GPIO3_C3": "ENC7_A", "GPIO3_C4": "ENC7_B", "GPIO3_C5": "ENC7_SW",
    "GPIO3_C6": "ENC8_A", "GPIO3_C7": "ENC8_B", "GPIO3_D0": "ENC8_SW",
    # 4x6 Key Matrix (16 step sequencer trigs + 8 transport/function keys)
    "GPIO4_A0": "KEY_R0", "GPIO4_A1": "KEY_R1", "GPIO4_A2": "KEY_R2", "GPIO4_A3": "KEY_R3",
    "GPIO4_A4": "KEY_C0", "GPIO4_A5": "KEY_C1", "GPIO4_A6": "KEY_C2",
    "GPIO4_A7": "KEY_C3", "GPIO4_B0": "KEY_C4", "GPIO4_B1": "KEY_C5",
}


def rail(name):
    n = name
    if re.match(r"VDD_CPU", n): return "VDD_CPU"
    if re.match(r"VDD_(GPU|NPU|LOGIC)|PMU_VDD_LOGIC", n): return "VDD_LOGIC"
    if n.startswith("DDRPHY_VDDQ"): return "VDDQ_0V6"
    if "_3V3" in n: return "VCC_3V3"
    if "0V9" in n: return "VCCA_0V9"
    if "1V8" in n or n.startswith(("OTP_VCC18", "SARADC")): return "VCCA_1V8"
    if n.startswith(("VCCIO", "PMUIO")): return "VCC_3V3"
    raise KeyError(n)


def sheet_soc():
    pg = Page("soc", "RK3566 SoC", "A0")
    pg.text("RK3566 (FCCSP-565) - ReplicantSynth Compute Core. All connectivity via global labels.", 10, 8)
    L = RR.pinsets("RK3566")
    x = 20
    for unit in range(1, 10):
        lab, nc = {}, []
        for num, nm, *_ in L[unit]:
            if unit == 1:
                if nm.startswith("LPDDR4_") and not re.search(r"CKE1|CS1n|ODT1", nm): lab[num] = ddr_net(nm)
                elif nm == "DDR_RZQ": lab[num] = "DDR_RZQ"
                else: nc.append(num)
            elif unit in (2, 3, 4, 5, 6):
                if nm in GPIO: lab[num] = GPIO[nm]
                else: nc.append(num)
            elif unit == 7:
                m = {"XIN24M": "XIN24M", "XOUT24M": "XOUT24M", "nPOR_u": "nPOR",
                     "USB_OTG0_DM": "USB_DM", "USB_OTG0_DP": "USB_DP", "USB_OTG0_VBUSDET": "USB_VBUSDET"}
                if nm in m: lab[num] = m[nm]
                else: nc.append(num)
            elif unit == 8: lab[num] = rail(nm)
            else: lab[num] = "GND"
        pg.put("rr:RK3566", "U1", "RK3566", "rr:FCCSP-565_15.5x14.4mm_P0.4-0.65mm",
               x + 70 * ((unit - 1) % 5), 20 + 190 * ((unit - 1) // 5), unit, lab, nc,
               "https://www.rock-chips.com")
    y = 410
    pg.R("240R 1%", "DDR_RZQ", "GND", 20, y)
    pg.put("Device:Crystal", "Y1", "24 MHz", FP["xt24"], 60, y, labels={"1": "XIN24M", "2": "XOUT24M"})
    pg.C("12pF", "XIN24M", "GND", 80, y); pg.C("12pF", "XOUT24M", "GND", 92, y)
    pg.R("22k", "USB_VBUS", "USB_VBUSDET", 110, y); pg.R("33k", "USB_VBUSDET", "GND", 122, y)
    caps_row(pg, [("100nF", "VDD_CPU", "GND")] * 6 + [("4.7uF", "VDD_CPU", "GND")] * 2 +
             [("100nF", "VDD_LOGIC", "GND")] * 8 + [("4.7uF", "VDD_LOGIC", "GND")] * 3 +
             [("100nF", "VDDQ_0V6", "GND")] * 6 + [("4.7uF", "VDDQ_0V6", "GND")] * 2 +
             [("100nF", "VCCA_0V9", "GND")] * 4 + [("1uF", "VCCA_0V9", "GND")] * 2 +
             [("100nF", "VCCA_1V8", "GND")] * 6 + [("1uF", "VCCA_1V8", "GND")] * 2 +
             [("100nF", "VCC_3V3", "GND")] * 6 + [("4.7uF", "VCC_3V3", "GND")] * 2,
             20, y + 20)
    # Probe contacts over the filled UART fanout vias, no assembly parts.
    pg.dnp_next = True
    for i, signal in enumerate(("UART2_TX", "UART2_RX"), 1):
        pg.put("Connector:TestPoint", f"TP{i}", signal, "rr:UART_Probe_D0.30",
               360, 30 + 15*i, labels={"1": signal})
    pg.dnp_next = False
    return pg


def sheet_mem():
    pg = Page("memory", "LPDDR4X 2 GB (Consigned)", "A1")
    pg.text("CXMT CXDB4CBAM-MK-A (LCSC C20598565, Consigned), 2GB LPDDR4X 1-rank, JEDEC 200-ball x32", 10, 8)
    D = RR.pinsets("CXDB4CBAM-MK-A")
    for unit in (1, 2):
        lab, nc = {}, []
        for num, nm, *_ in D[unit]:
            if unit == 1:
                if num in dram_map and dram_map[num]["rk3566_signal"] not in ("-", ""):
                    lab[num] = ddr_net(dram_map[num]["rk3566_signal"])
                elif nm == "ZQ0": lab[num] = "DRAM_ZQ"
                else: nc.append(num)
            else:
                lab[num] = {"VDD1": "VCC_1V8", "VDD2": "VCC_1V1", "VDDQ": "VDDQ_0V6", "VSS": "GND"}.get(nm)
                if not lab[num]: nc.append(num)
        pg.put("rr:CXDB4CBAM-MK-A", "U2", "CXDB4CBAM-MK-A",
               "rr:TFBGA-200_10x14.5mm_Layout10x20_P0.8x0.65mm", 20 + 110 * (unit - 1), 20, unit, lab, nc,
               "https://www.lcsc.com/product-detail/C20598565.html")
    pg.R("240R 1%", "DRAM_ZQ", "VDDQ_0V6", 20, 230)
    caps_row(pg, [("1uF", "VCC_1V8", "GND")] * 3 + [("100nF", "VCC_1V8", "GND")] * 3 +
             [("1uF", "VCC_1V1", "GND")] * 4 + [("100nF", "VCC_1V1", "GND")] * 6 + [("4.7uF", "VCC_1V1", "GND")] * 2 +
             [("1uF", "VDDQ_0V6", "GND")] * 4 + [("100nF", "VDDQ_0V6", "GND")] * 6 + [("4.7uF", "VDDQ_0V6", "GND")] * 2,
             20, 250)
    return pg


def sheet_pmic():
    pg = Page("pmic", "Power & Audio: RK817-5, USB-C, LiPo, Stereo Out", "A1")
    pg.text("RK817-5 PMIC + Stereo Audio Codec. Capless HP_L/HP_R routed directly to top-side 3.5mm TRS Stereo Out J2.", 10, 8, 1.8)
    lab = {"55": "USB_VBUS", "54": "MIDU", "53": "SW5", "56": "VBAT", "57": "VBAT", "58": "VSYS", "59": "VSYS",
           "61": "BAT_TS", "62": "BAT_N", "63": "GND", "52": "PMIC_PWRON", "49": "PMIC_SLEEP", "67": "nPOR", "68": "CLK32K",
           "1": "I2C0_SCL", "2": "I2C0_SDA", "7": "PMIC_INT", "50": "RTC_XIN", "51": "RTC_XOUT", "45": "VCC_RTC",
           "46": "VREF", "47": "GND", "11": "VSYS", "12": "SW1", "13": "VDD_CPU", "10": "VSYS", "9": "SW2", "8": "VDD_LOGIC",
           "24": "VSYS", "25": "SW3", "26": "VCC_1V1", "27": "FB3", "66": "VSYS", "65": "SW4", "64": "VCC_3V3",
           "22": "VSYS", "23": "VCCA_0V9", "21": "VCCA_1V8", "20": "VDDQ_0V6", "28": "VCC_1V8", "29": "VCC_SD",
           "30": "VSYS", "31": "LDO6_OUT", "4": "VSYS", "3": "LDO7_OUT", "5": "LDO8_OUT", "6": "LDO9_OUT",
           "33": "VSYS", "35": "CPVSS", "36": "CPN", "37": "CPP", "38": "CPVDD",
           "39": "HP_L", "40": "GND", "41": "HP_R",
           "14": "I2S1_LRCK", "15": "I2S1_SCLK", "16": "I2S1_MCLK",
           "17": "I2S1_SDO", "18": "I2S1_SDI", "48": "VCC_1P8D", "44": "VCC_1P8A", "69": "GND"}
    nc = ["60", "42", "43", "19", "32", "34"]
    pg.put("rr:RK817-5", "U8", "RK817-5", "rr:QFN-68-1EP_7x7mm_P0.35mm_EP5.49x5.49mm", 20, 20, 1, lab, nc,
           "https://www.rock-chips.com")
    y = 190
    pg.L("0.47uH 5A", "SW5", "VSYS", 20, y)
    pg.L("0.47uH 4A", "SW1", "VDD_CPU", 40, y); pg.L("0.47uH 4A", "SW2", "VDD_LOGIC", 60, y)
    pg.L("0.47uH 2.5A", "SW3", "VCC_1V1", 80, y); pg.L("0.47uH 3A", "SW4", "VCC_3V3", 100, y)
    pg.R("3.74k 1%", "VCC_1V1", "FB3", 120, y); pg.R("10k 1%", "FB3", "GND", 132, y)
    caps_row(pg, [("4.7uF", "USB_VBUS", "GND"), ("22uF", "MIDU", "GND"), ("22uF", "VSYS", "GND"), ("22uF", "VSYS", "GND"),
                  ("10uF", "VBAT", "GND"), ("10uF", "VSYS", "GND"), ("10uF", "VSYS", "GND"), ("10uF", "VSYS", "GND"),
                  ("10uF", "VSYS", "GND"), ("10uF", "VSYS", "GND"), ("1uF", "VSYS", "GND"), ("1uF", "VSYS", "GND"),
                  ("1uF", "VSYS", "GND"), ("22uF", "VDD_CPU", "GND"), ("22uF", "VDD_LOGIC", "GND"), ("22uF", "VCC_1V1", "GND"),
                  ("22uF", "VCC_3V3", "GND"), ("1uF", "VCCA_0V9", "GND"), ("1uF", "VCCA_1V8", "GND"), ("1uF", "VDDQ_0V6", "GND"),
                  ("1uF", "VCC_1V8", "GND"), ("1uF", "VCC_SD", "GND"), ("1uF", "LDO6_OUT", "GND"), ("1uF", "LDO7_OUT", "GND"),
                  ("1uF", "LDO8_OUT", "GND"), ("1uF", "LDO9_OUT", "GND"), ("1uF", "VREF", "GND"), ("1uF", "VCC_RTC", "GND"),
                  ("1uF", "VCC_1P8A", "GND"), ("1uF", "VCC_1P8D", "GND"), ("1uF", "CPVDD", "GND"), ("2.2uF", "CPVSS", "GND"),
                  ("2.2uF", "CPP", "CPN"), ("10uF", "VSYS", "GND"), ("22pF", "RTC_XIN", "GND"), ("22pF", "RTC_XOUT", "GND")],
             20, 215)
    pg.put("Device:Crystal", "Y2", "32.768 kHz", FP["xt32"], 170, 190, labels={"1": "RTC_XIN", "2": "RTC_XOUT"})
    pg.R("100k", "PMIC_INT", "VCC_3V3", 190, 190); pg.R("100k", "nPOR", "VCC_3V3", 202, 190)
    pg.R("100k", "CLK32K", "VCC_3V3", 214, 190)
    pg.R("4.7k", "I2C0_SCL", "VCC_3V3", 226, 190); pg.R("4.7k", "I2C0_SDA", "VCC_3V3", 238, 190)
    pg.R("10k", "BAT_TS", "GND", 250, 190)
    pg.R("10m 1%", "BAT_N", "GND", 262, 190)
    pg.put("Switch:SW_Push", "SW1", "POWER", FP["sw"], 280, 190, labels={"1": "PMIC_PWRON", "2": "GND"})
    # Battery JST-PH header (DNP at JLCPCB to eliminate THT hand-soldering fee; user solders battery connector)
    pg.dnp_next = True
    pg.put("Connector_Generic:Conn_01x02", "J1", "JST-PH 2P (BAT +/-)", FP["jst2"], 300, 190,
           labels={"1": "VBAT", "2": "BAT_N"})
    pg.dnp_next = False
    # Stereo Audio Out (3.5mm TRS SMD — shares C4991872 feeder with MIDI IN/OUT)
    pg.put("Connector_Audio:AudioJack3", "J2", "AUDIO OUT STEREO", FP["trs"], 335, 190, 1,
           {"T": "HP_L", "R": "HP_R", "S": "GND"})
    for i, n in enumerate(("USB_VBUS", "VBAT", "VCC_RTC", "VDD_CPU", "VDD_LOGIC", "VCC_3V3", "VCC_1V1", "GND")):
        pg.put("power:PWR_FLAG", pg.ref("#FLG"), "PWR_FLAG", "", 20 + 8 * i, 300, labels={"1": n})
    # USB-C (5V power + USB Audio/MIDI Device/Host)
    pg.put("Connector:USB_C_Receptacle_USB2.0_16P", "J4", "USB-C", FP["usbc"], 200, 20,
           labels={"A1": "GND", "A4": "USB_VBUS", "A5": "CC1", "A6": "USB_DP", "A7": "USB_DM", "A9": "USB_VBUS", "A12": "GND",
                   "B1": "GND", "B4": "USB_VBUS", "B5": "CC2", "B6": "USB_DP", "B7": "USB_DM", "B9": "USB_VBUS", "B12": "GND",
                   "SH": "GND"}, nc=["A8", "B8"])
    pg.R("5.1k", "CC1", "GND", 250, 20); pg.R("5.1k", "CC2", "GND", 262, 20)
    return pg


def sheet_storage():
    pg = Page("storage", "microSD", "A3")
    pg.text("microSD (Linux OS + modular synth engines + sound packs). Supply VCC_SD (RK817 LDO5, 3.3 V).", 10, 8)
    L = STK["Connector"]
    name = "Micro_SD_Card"
    pins = L.pinsets(name)
    m = {"DAT2": "SD_D2", "DAT3/CD": "SD_D3", "CMD": "SD_CMD", "VDD": "VCC_SD", "CLK": "SD_CLK", "VSS": "GND",
         "DAT0": "SD_D0", "DAT1": "SD_D1", "DET": "SD_DET", "DET_A": "SD_DET", "DET_B": "GND", "SHIELD": "GND"}
    lab = {num: m.get(nm, "GND") for num, nm, *_ in pins.get(1, pins[min(pins)])}
    pg.put(f"Connector:{name}", "J6", "microSD", FP["sd"], 20, 20, min(pins) if 1 not in pins else 1, lab)
    for i, n in enumerate(("SD_CMD", "SD_D0", "SD_D1", "SD_D2", "SD_D3")):
        pg.R("10k", n, "VCC_SD", 80 + 12 * i, 20)
    pg.R("10k", "SD_DET", "VCC_3V3", 140, 20)
    pg.C("4.7uF", "VCC_SD", "GND", 80, 45); pg.C("100nF", "VCC_SD", "GND", 92, 45)
    return pg


def sheet_midi():
    pg = Page("midi", "MIDI IN/OUT (3.5mm TRS Type A)", "A3")
    pg.text("MIDI 1.0 over 3.5mm TRS Type A (MMA CA-033, 3.3 V) on RK3566 UART8_M0 (31,250 baud). "
            "MIDI IN is galvanically isolated via TLP2361; MIDI OUT is buffered via SN74LVC1G17.", 10, 8)
    pg.put("Connector_Audio:AudioJack3", "J7", "MIDI IN TRS-A", FP["trs"], 20, 25, 1,
           {"R": "MIDI_IN_R", "T": "MIDI_IN_T"}, ["S"])
    pg.R("330R", "MIDI_IN_R", "MIDI_IN_ANODE", 55, 25)
    pg.put("Device:D", "D1", "1N4148WS", FP["sod323"], 75, 25, 1,
           {"1": "MIDI_IN_ANODE", "2": "MIDI_IN_T"})
    pg.put("Isolator:TLP2361", "U9", "TLP2361", FP["so6"], 105, 25, 1,
           {"1": "MIDI_IN_ANODE", "3": "MIDI_IN_T", "4": "GND", "5": "MIDI_RX", "6": "VCC_3V3"})
    pg.C("100nF", "VCC_3V3", "GND", 157, 25)

    pg.put("74xGxx:74LVC1G17", "U10", "SN74LVC1G17DBV", FP["sot5"], 20, 80, 1,
           {"2": "MIDI_TX", "3": "GND", "4": "MIDI_TX_BUF", "5": "VCC_3V3"}, ["1"])
    pg.C("100nF", "VCC_3V3", "GND", 55, 80)
    pg.R("10R", "VCC_3V3", "MIDI_OUT_R", 75, 80)
    pg.R("33R", "MIDI_TX_BUF", "MIDI_OUT_T", 95, 80)
    pg.put("Connector_Audio:AudioJack3", "J8", "MIDI OUT TRS-A", FP["trs"], 120, 80, 1,
           {"R": "MIDI_OUT_R", "T": "MIDI_OUT_T", "S": "GND"})
    return pg


def sheet_ui():
    pg = Page("ui", "Syntakt-Style UI: 2.0in IPS TFT, 8 Encoders, 24-Key Matrix", "A1")
    pg.text("2.0in IPS TFT 240x320 ST7789 (8-pin SPI, DNP) + 8x EC11 Encoders (DNP) + 4x6 N-key rollover tactile matrix (SMD Basic).", 10, 8)
    # 8-pin SPI Display Header (DNP at JLCPCB; fits 2.0" ST7789 IPS TFT or 1.3"/2.42" SH1106/SSD1309 OLED)
    pg.dnp_next = True
    pg.put("Connector_Generic:Conn_01x08", "J9", "DISPLAY SPI 2.0in ST7789", FP["hdr8"], 20, 25, 1,
           {"1": "GND", "2": "VCC_3V3", "3": "DISP_SCLK", "4": "DISP_MOSI",
            "5": "DISP_RST", "6": "DISP_DC", "7": "DISP_CS", "8": "DISP_BL"})
    pg.dnp_next = False
    pg.C("100nF", "VCC_3V3", "GND", 55, 25)

    # 8x EC11 Rotary Encoders with Push Switch (DNP at JLCPCB — solder yourself to avoid THT fees)
    for i in range(1, 9):
        cx = 20 + ((i - 1) % 4) * 55
        cy = 85 + ((i - 1) // 4) * 45
        pg.dnp_next = True
        pg.put("Device:RotaryEncoder_Switch", f"ENC{i}", f"EC11_{i}", FP["enc"], cx, cy, 1,
               {"A": f"ENC{i}_A", "B": f"ENC{i}_B", "C": "GND", "S1": f"ENC{i}_SW", "S2": "GND"})
        pg.dnp_next = False

    # 4x6 Tactile Key Matrix (16 Step Sequencer Trigs K1..K16 + 8 Transport/Function Keys K17..K24)
    # Uses SMD Basic TS-1187A-B-A-B (C318884) + 1N4148WS (C2128, already in BOM) for full N-key rollover
    labels_24 = [f"STEP_{i}" for i in range(1, 17)] + [
        "PLAY", "STOP", "REC", "FUNC", "TRACK", "PAGE", "PAT", "MOD"
    ]
    for idx in range(24):
        r = idx // 6
        c = idx % 6
        kx = 20 + c * 48
        ky = 195 + r * 32
        mid = f"KM_{r}_{c}"
        pg.put("Switch:SW_Push", f"K{idx + 1}", labels_24[idx], FP["sw"], kx, ky, 1,
               {"1": f"KEY_R{r}", "2": mid})
        pg.put("Device:D", f"D{idx + 10}", "1N4148WS", FP["sod323"], kx + 20, ky, 1,
               {"1": f"KEY_C{c}", "2": mid})
    return pg


def root_sheet(pages):
    items = []
    for i, p in enumerate(pages):
        x, y = 30 + (i % 3) * 80, 40 + (i // 3) * 40
        items.append(
            f'\t(sheet\n\t\t(at {x} {y})\n\t\t(size 60 20)\n\t\t(exclude_from_sim no)\n\t\t(in_bom yes)\n\t\t(on_board yes)\n\t\t(dnp no)\n'
            f'\t\t(stroke\n\t\t\t(width 0.1524)\n\t\t\t(type solid)\n\t\t)\n\t\t(fill\n\t\t\t(color 0 0 0 0.0000)\n\t\t)\n'
            f'\t\t(uuid "{p.sheet.strip("/")}")\n'
            f'\t\t(property "Sheetname" "{p.title}"\n\t\t\t(at {x} {y - 1} 0)\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t\t(justify left bottom)\n\t\t\t)\n\t\t)\n'
            f'\t\t(property "Sheetfile" "{p.name}.kicad_sch"\n\t\t\t(at {x} {y + 21} 0)\n\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t\t(justify left top)\n\t\t\t)\n\t\t)\n'
            f'\t\t(instances\n\t\t\t(project "{PROJ}"\n\t\t\t\t(path "/{ROOT_UUID}"\n\t\t\t\t\t(page "{i + 2}")\n\t\t\t\t)\n\t\t\t)\n\t\t)\n\t)')
    txt = (f'(kicad_sch\n\t(version 20250114)\n\t(generator "rsynth_gen_sch")\n\t(generator_version "1.0")\n\t(uuid "{ROOT_UUID}")\n'
           f'\t(paper "A3")\n\t(title_block\n\t\t(title "ReplicantSynth v1.0")\n\t\t(company "DanimanX")\n\t)\n\t(lib_symbols)\n'
           + "\n".join(items) + '\n\t(sheet_instances\n\t\t(path "/"\n\t\t\t(page "1")\n\t\t)\n\t)\n\t(embedded_fonts no)\n)\n')
    (OUT / f"{PROJ}.kicad_sch").write_text(txt)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pages = [sheet_soc(), sheet_mem(), sheet_pmic(), sheet_storage(), sheet_midi(), sheet_ui()]
    for p in pages:
        p.write(OUT / f"{p.name}.kicad_sch")
    root_sheet(pages)
    if not (OUT / f"{PROJ}.kicad_pro").exists():
        (OUT / f"{PROJ}.kicad_pro").write_text(json.dumps({"meta": {"filename": f"{PROJ}.kicad_pro", "version": 3}}, indent=2))
    sd = "${KICAD10_SYMBOL_DIR}"; fd = "${KICAD10_FOOTPRINT_DIR}"
    sl = ["rr", "Device", "Connector", "Connector_Audio", "Connector_Generic", "Isolator", "74xGxx", "Switch", "power"]
    fl = ["Capacitor_SMD", "Resistor_SMD", "Inductor_SMD", "Crystal", "Diode_SMD", "Package_SO", "Package_TO_SOT_SMD",
          "Connector_USB", "Connector_Audio", "Connector_Card", "Connector_JST", "Button_Switch_SMD",
          "Connector_PinHeader_2.54mm", "Rotary_Encoder"]
    ent = lambda n, u: f'  (lib (name "{n}")(type "KiCad")(uri "{u}")(options "")(descr ""))\n'
    (OUT / "sym-lib-table").write_text("(sym_lib_table\n  (version 7)\n" + ent("rr", "${KIPRJMOD}/rr.kicad_sym") +
        "".join(ent(n, f"{sd}/{n}.kicad_sym") for n in sl[1:]) + ")\n")
    (OUT / "fp-lib-table").write_text("(fp_lib_table\n  (version 7)\n" + ent("rr", "${KIPRJMOD}/rr.pretty") +
        "".join(ent(n, f"{fd}/{n}.pretty") for n in fl) + ")\n")
    print("written", [p.name for p in pages])


if __name__ == "__main__":
    main()
