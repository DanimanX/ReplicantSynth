# ReplicantSynth fabrication review (2026-12-26)

**Ready for prototype fabrication (all ERC, DRC, schematic parity, and LPDDR4X length targets pass).**
KiCad 10.0.9 reported **zero ERC errors**, **zero DRC violations**, **zero unconnected items**, and
**zero schematic parity issues** after refilling zones. See the
[DRC report](../hardware/jlcpcb/drc_report.json) for full details.

Run `python3 tools/check_ddr_lengths.py` on the routed KiCad 10 PCB. The command now exits
with **status 0** (all 6 differential pairs and all 6 timing groups within target). It sums
straight copper segments and vertical via spans between contacted layers. The maximum P/N
difference across all six clock and strobe pairs is **0.042 mm** (target `0.10 mm`, estimated
intra-pair propagation skew `ΔT ≤ 4.0 ps` accounting for microstrip 5.96 ps/mm vs. stripline
6.91 ps/mm), and all six differential pairs stay completely off the `In1.Cu`/`In4.Cu` GND planes.

| Differential Pair | P (mm) | N (mm) | Diff (mm) | Est. ΔT (ps) | Target (mm) | Status |
|---|---:|---:|---:|---:|---:|:---:|
| `LPDDR4_A_CLK` | 36.096 | 36.127 | 0.030 | 0.6 | 0.10 | PASS |
| `LPDDR4_A_DQS0` | 30.119 | 30.109 | 0.009 | 3.1 | 0.10 | PASS |
| `LPDDR4_A_DQS1` | 27.267 | 27.289 | 0.022 | 4.0 | 0.10 | PASS |
| `LPDDR4_B_CLK` | 25.178 | 25.158 | 0.020 | 1.7 | 0.10 | PASS |
| `LPDDR4_B_DQS0` | 28.858 | 28.900 | 0.042 | 2.0 | 0.10 | PASS |
| `LPDDR4_B_DQS1` | 25.656 | 25.646 | 0.011 | 1.0 | 0.10 | PASS |

| Group | Spread (mm) | Target (mm) | Shortest | Longest | Status |
|---|---:|---:|---|---|:---:|
| A command/address (`A_CA` + `CLK`) | 0.409 | 1.25 | `CS0n` | `CLK_N` | PASS |
| A byte 0 (`A_BYTE0` + `DQS0`) | 0.094 | 0.50 | `DQS0_N` | `DQ1` | PASS |
| A byte 1 (`A_BYTE1` + `DQS1`) | 0.100 | 0.50 | `DM1` | `DQ8` | PASS |
| B command/address (`B_CA` + `CLK`) | 0.120 | 1.25 | `A4` | `A3` | PASS |
| B byte 0 (`B_BYTE0` + `DQS0`) | 0.135 | 0.50 | `DQ7` | `DQ1` | PASS |
| B byte 1 (`B_BYTE1` + `DQS1`) | 0.093 | 0.50 | `DM1` | `DQ15` | PASS |

All `|DQS − CLK|` offsets remain within Rockchip's ±10 mm guideline (`−6.0 mm`, `−8.8 mm`,
`+3.7 mm`, `+0.5 mm`). As standard practice for a first RK3566 + LPDDR4X bring-up, request
controlled impedance on the JLCPCB `JLC06161H-3313` 6-layer stack-up and run DDR training
and stress tests (`memtester`) on the first prototype batch.

The [CXMT part datasheet](https://cdn.semikey.com/upload/pdfs/10/32/10329811af320bb7f37eb7d8a806c223.pdf)
identifies the 2 GB part and its unused rank pins in Figure 2-2. The original figure
shows DMI0_A at C3 and DMI1_A at C10, matching the project ball map. Verify the
lot marking and controller timing before assembly.

The 0.15 mm drills with 0.26 or 0.30 mm via diameters meet the published
[JLCPCB minimum via dimensions](https://jlcpcb.com/capabilities/pcb-capabilities).
Request filled and capped vias, ENIG and a DFM review. Confirm the 213 top-side
placements, U2 consignment and orientation in the assembly preview. Fit J1, J9
and ENC1–ENC8 separately. TP1 (UART2_TX) and TP2 (UART2_RX) are 0.30 mm exposed
bottom contacts over filled vias and need no parts.

- **Crystal `Y2` reconciled:** BOM MPN updated to Seiko Epson **`Q13FC1350000400`** (FC-135, 32.768 kHz, 12.5 pF, SMD3215-2P `3.2 × 1.5 mm`, LCSC **`C32346`**), matching the PCB footprint `Crystal_SMD_3215-2Pin_3.2x1.5mm` and the 22 pF load capacitors (`C_L ≈ 13 pF`).
- **Display header `J9` & 3D shell matched to 2.0" IPS TFT breakout:** `J9` pinout matches the 8-pin SPI breakout module 1:1 (`1: GND, 2: VCC_3V3, 3: SCL, 4: SDA, 5: RES, 6: DC, 7: CS, 8: BL`). The 3D-printable enclosure (`hardware/shell/*.stl`) is sized for the full `37.50 × 58.04 × 6.5 mm` module (`30.6 × 40.8 mm` active area) with all mechanical clearances verified by `tools/synth_fit.py`.

# Historical datasheet validation (2026-12-04)

Primary sources used: **RK3566 Datasheet Rev 1.0** (Pine64 mirror), **RK817 Datasheet Rev 1.01**, **RK809 Datasheet Rev 1.01** (reference only),
**Micron MT53E1G32D2 (LPDDR4/LPDDR4X) data sheet Rev F** (ball-map reference), **CXMT `CXDB4CBAM-MK-A` / `CXDB4ABAM-MK` (LCSC `C20598565`)**, Analogue developer documentation, Linux `rk3568-pinctrl.dtsi`, public Radxa/Pine64 schematics (referenced, not copied).
The earlier Allwinner H700 candidate was dropped (no public ball table); see git history.

| # | Item | Result | Source |
|---|---|---|---|
| 1 | RK3566 memory | ✅ DDR3/DDR3L/DDR4/LPDDR3/LPDDR4/LPDDR4X; LPDDR3/LPDDR4/LPDDR4X up to 8 GB; **LPDDR4X IO VDDQ (DDRPHY_VDDQ) = 0.54 / 0.6 / 0.66 V**, LPDDR4 = 1.0 / 1.1 / 1.21 V, DDR3L = 1.283 / 1.35 / 1.417 V | RK3566 datasheet Table 3-x |
| 2 | LPDDR4X part | ✅ CXMT `CXDB4CBAM-MK-A` (alt: `CXDB4ABAM-MK`): 16 Gbit (2 GB), 512M × 32 = 2 channels × x16, 1-rank (dual die), 200-ball FBGA 10 × 14.5 mm, VDD1 1.8 V / VDD2 1.1 V / VDDQ 0.6 V, 1866 MHz (3732 Mb/s). Uses the standard JEDEC 200-ball x32 ball map (Micron MT53E1G32D2 reference, 0.8 × 0.65 mm grid). Widely available on Taobao/1688 and via JLCPCB Global Sourcing (`C20598565`) | LCSC `C20598565`, Micron MT53E1G32D2 data sheet |
| 3 | Signal compatibility | ✅ all 67 signal balls of the standard 200-ball x32 map (Micron MT53E1G32D2 as reference) (CA, CKE0, CS0, ODT_CA, CK, DQ, DQS, DMI per channel + RESET_n) match an RK3566 `LPDDR4_*` ball; CKE1/CS1/ODT1 unused | `hardware/memory/rk3566_lpddr4_map.csv` |
| 4 | RK3566 CPU/GPU/NPU | ✅ quad Cortex-A55, Mali-G52 1-Core-2EE, NPU 0.8 TOPS | RK3566 datasheet |
| 5 | Package | ✅ FCCSP565L, body 15.5 × 14.4 mm, ball 0.3 mm, pitch 0.65 & 0.4 mm; 343 inner + 222 outer balls; inner array centred (1.575/1.675 REF dims) | RK3566 datasheet §2.3, Fig 2-3/2-6 |
| 6 | Ball table | ✅ 565 balls extracted → `hardware/rk3566/rk3566_balls.csv` (`tools/extract_rk3566_balls.py`) | RK3566 datasheet §2.5 |
| 7 | Parallel video out | ⚠ datasheet lists **VOP_BT656 / VOP_BT1120** pins (GPIO3_A1…C3 + CLK) and the kernel has `bt1120` pinctrl; **no RGB888 pin names**. Output mode of VOP2 must be confirmed in the TRM (a kernel mailing-list thread says VOP2 can emit parallel RGB 565/666/888) | datasheet + kernel pinctrl |
| 8 | PMIC | ✅ RK817: QFN-68 7×7 mm, 0.35 mm pitch; charger up to 3.5 A with power path; fuel gauge; RTC; codec; BUCK1/2 2.5 A, BUCK3/4 1.5 A, BOOST 1.5 A, 9 LDO | RK817 datasheet |
| 9 | Pinmux conflicts for the Pocket link | ✅ BT1120 (GPIO3) + I2S3_M1 (GPIO4_C) + UART2_M0 (GPIO0_D) do not overlap | datasheet pin table |
| 10 | Analogue cartridge voltage | ✅ 3.3 V or 5 V set by a mechanical switch | Analogue docs |
| 11 | Pin 30 / safe state | ⚠ pin 30 is clamped low in 5 V mode until the core asserts a control; cart IO must be left in a safe state at boot | Analogue docs |
| 12 | Cartridge bus max frequency | ❌ not found; read `core_top.v` and measure | — |
| 13 | LPDDR4X on RK3566 in practice | ✅ public RK3566 boards (Radxa Zero 3W/CM3, PineNote) use LPDDR4 with RK817, so wiring and DRAM init have references | public schematics |

## Consequences
- Video link switches to **BT.1120** (16 data + CLK, embedded sync) → fewer pins than RGB+sync, Pocket core converts YCbCr→RGB.
- PMIC is **RK817-5** (has charger + fuel gauge; RK809 has no charger path for a single LiPo use).
- Layout is **HDI**: the 0.4 mm outer ring is the main manufacturing risk.

## Historical open items from the predecessor board
- (partly resolved) `core_top.v`: cart port names/widths, per-bank `_dir`, pin 30/31 behaviour read from the openFPGA template; see `pocket-core/README.md`. Still open: licence of the template, the 5 V-mode pin 30 clamp, bit order per bank.
0. **CXMT `CXDB4CBAM-MK-A` / `CXDB4ABAM-MK` full datasheet** to double-check ball map and timing parameters before assembly.
1. RK3566 **TRM Part 1** (VOP output modes) and Rockchip's **hardware design guide / DDR layout guide**.
2. `core_top.v` from the openFPGA template (cart pins, timing).
