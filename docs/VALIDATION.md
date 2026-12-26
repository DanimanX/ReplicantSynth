# ReplicantSynth fabrication review (2026-12-26)

**Hold the order for DDR review.** KiCad 10.0.9 reported zero ERC and DRC errors or warnings,
zero unconnected items and zero schematic parity issues after refilling zones. The project
rule configuration is unchanged. See the [DRC report](../hardware/jlcpcb/drc_report.json)
for ignored checks, including silkscreen overlap and tuning profiles.

Run `python3 tools/check_ddr_lengths.py` on the routed KiCad 10 PCB. The command exits
with status 1 while a geometry target is exceeded. It estimates length from straight copper
segments and via spans between contacted layers. The maximum P/N difference across six
clock and strobe pairs is 0.008 mm (target 0.10 mm). The table uses maximum minus minimum
within each group, including both strobe or clock traces.

| Group | Spread (mm) | Review target (mm) | Shortest | Longest |
|---|---:|---:|---|---|
| A command/address | 18.762 | 1.25 | A0 | A3 |
| A byte 0 | 11.022 | 0.50 | DQ1 | DQS0_N |
| A byte 1 | 13.123 | 0.50 | DQ8 | DQ15 |
| B command/address | 5.691 | 1.25 | A5 | CKE0 |
| B byte 0 | 4.442 | 0.50 | DQS0_N | DQ4 |
| B byte 1 | 0.931 | 0.50 | DQ13 | DQ14 |

These screening targets come from the project's DDR router. Obtain the RK3566 board
design constraints and package delays before final tuning. Prioritize the A3 and DQ15
detours and review return paths on In1/In4. Check the dense meanders for coupling.
Verify propagation delay and impedance with the fabricator's stack-up, then test DDR
training and memory under load on a prototype. Geometric agreement alone cannot
establish timing margin.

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
