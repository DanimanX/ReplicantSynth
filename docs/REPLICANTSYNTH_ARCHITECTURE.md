# ReplicantSynth — Hardware Architecture & Cost-Optimization Plan

## 1. Cost Reduction Breakdown (5 Units on JLCPCB)

Baseline from live JLCPCB quote on `Replicant-Recompiled-Card` (Micro HDMI, 8-layer, 1.2 mm, Both Sides PCBA, consigned `U2`): **$473.20** (~$94.64 / board).

| Cost Driver | Old 8L Dual-Side Quote | ReplicantSynth 6L Top-Side Target | Target (5 uds) |
|---|---:|---|---:|
| **PCB Fabrication** | $90.00 (8L 1.2 mm) | **6-layer 1.6 mm, ≤100×100 mm** (JLCPCB Special Offer) | **$2.00 – $5.00** |
| **Surface Finish (ENIG)** | $17.20 | Included free on 6L 1.6 mm ≤100×100 mm promo | **$0.00** |
| **Via Covering (Epoxy Filled & Capped)** | $0.00 | Included free on 6L promo (required for RK3566 0.4 mm BGA) | **$0.00** |
| **Impedance Control (±10%)** | $33.08 | **Disabled** (no HDMI; 6L `JLC06161H-3313` geometry naturally hits LPDDR4X targets) | **$0.00** |
| **Confirm Production File** | $1.05 | Optional | $0.00 – $1.05 |
| **PCBA Setup Fee** | $51.50 (Both Sides) | **Top Side Only** | **~$25.00** |
| **Stencil** | $16.54 (2 stencils) | **1 stencil** (Top Side Only) | **~$8.27** |
| **Assembly Fixture** | $16.54 (Both Sides) | **None** (Top Side Only) | **$0.00** |
| **X-Ray Inspection** | $16.50 | Required for RK3566 + LPDDR4X BGA | **$16.50** |
| **Feeders Loading Fee** | $71.30 (48 parts) | ~26–30 unique parts (cut Pocket + HDMI + Wi-Fi + duplicates) | **~$42.00** |
| **Components Cost** | $141.30 | Remove `U3–U7`, `J9`, `U12`, `D10–D21`; keep `U2` consigned ($0) | **~$100 – $115** |
| **Hand-Soldering / THT** | $4.17 | **$0.00** (all SMD on `F.Cu`; OLED/encoders/JST on unpopulated THT pads or SMD) | **$0.00** |
| **SMT Assembly + Packaging** | $14.02 | Fewer joints (~150 vs 212 components) | **~$10.00** |
| **ESTIMATED TOTAL (excl. shipping)** | **$473.20** | **~55% cost reduction** | **~$204 – $222** (~$41–$44 / unit) |

---

## 2. What We Keep vs. What We Remove

### Reused Verbatim from `Replicant-Recompiled-Card`
- **SoC:** `U1` — Rockchip `RK3566` (`C2943786`, FCCSP-565)
- **RAM:** `U2` — CXMT `CXDB4CBAM-MK-A` (`C20598565`, 2 GB LPDDR4X, **consigned in JLCPCB My Parts**)
- **PMIC + Audio Codec:** `U8` — `RK817-5` (`C5179490`, QFN-68) — provides all SoC/DDR rails, LiPo charger, RTC, and **built-in stereo DAC + HP_L/HP_R headphone/line amplifier**
- **Crystals:** `Y1` (24 MHz, `C5210646`), `Y2` (32.768 kHz — consider swapping `C32346` to a standard 3215 crystal without JLCPCB's "difficult processing" warning!)
- **Storage & Power:** `J4` USB-C (`C165948`), `J6` microSD (`C114218`), `SW1` Power button (`C79167`), `J1` JST-PH battery header (optional THT unpopulated or SMD `S2B-PH-SM4-TB`)
- **MIDI:** `U9` `TLP2361` (`C107626`) MIDI IN optocoupler + `J7`/`J8` 3.5 mm TRS-A jacks (`C4991872`) + `U10` (`SN74LVC1G17DBVR`) MIDI OUT buffer

### Removed (Pocket / HDMI / Extra Cost)
- `J5` Analogue Pocket 32-pin edge fingers
- `U3, U4, U5, U6` (`SN74LVC8T245PWR`) and `U7` (`SN74LVC1T45DBVR`) level shifters
- `J9` Micro HDMI, `U12` (`TPS22948`), `D10–D21` (12× 0201 ESD diodes), `C142–C143`, `R40–R46`
- `U11` rear Wi-Fi module pads and microcoax antenna
- `J3` rear 1.27 mm headphone header (replaced by a standard top-side **3.5 mm TRS SMD Stereo Audio Out jack**, same footprint `SJ-3523-SMT-TR` `C4991872` as MIDI IN/OUT — **0 extra feeders!**)

---

## 3. New Standalone Synthesizer Blocks (Top-Side SMD + DIY THT)

1. **Stereo Audio Output (`J_AUDIO`):**
   - Uses `SJ-3523-SMT-TR` (`C4991872`) — **already in the BOM for MIDI IN/OUT**, so zero extra feeder fee!
   - Driven directly by `RK817-5` `HP_L` / `HP_R` / `HP_SNS` / `GND` (AC-coupled or capless per RK817-5 datasheet).
2. **OLED Display Header (`J_OLED`):**
   - Standard 7-pin or 8-pin 2.54 mm THT header (**DNP at JLCPCB**, solder yourself) connected to RK3566 **SPI** (`SCLK`, `MOSI`, `CS`, `DC`, `RST`, `3V3`, `GND`) + I2C fallback.
   - Supports both cheap **0.96" / 1.3" 128×64 SSD1306/SH1106** and **3.12" 256×64 SSD1322** Cyberpunk OLED modules.
3. **Rotary Encoders & Buttons (`UI`):**
   - RK3566 has **>25 free GPIOs** now that BT.1120 (17 pins) and Pocket control pins are freed!
   - No external GPIO expander IC needed for a compact pocket synth:
     - **4× Rotary Encoders with Push-Switch** (12 GPIOs: A/B/SW × 4, using internal pull-ups + simple RC/software debounce)
     - **8× Tactile Step / Transport Buttons** (direct GPIO or 4×2 matrix = 6 GPIOs)
   - Encoders (`EC11`) placed as THT footprints (**DNP at JLCPCB** to avoid hand-soldering fees); tactile buttons can be cheap **JLCPCB Basic SMD switches** (`TS-1187A-B-A-B`, `C318884`) placed automatically on top side!
4. **Board Size & 6-Layer Stackup:**
   - Target outline: **`98 × 72 mm`** (or **`100 × 80 mm`**, strictly `≤ 100 × 100 mm` to qualify for JLCPCB's **$2–$5 6-layer 1.6 mm ENIG + Epoxy Filled Via promo**!).
   - Stackup: **`JLC06161H-3313`** (6 layers, 1.6 mm: `F.Cu` / `In1.GND` / `In2.Sig` / `In3.Pwr` / `In4.GND` / `B.Cu`).
   - **100% of SMD components on `F.Cu` (Top Side)**; `B.Cu` used only for routing and ground pour (0 bottom-side placements).
