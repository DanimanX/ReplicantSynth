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
2. **Display Header (`J_DISP` — Validated Low-Cost Options):**
   - Standard **8-pin 2.54 mm SPI header** (`VCC_3V3, GND, SCLK, MOSI, CS, DC, RST, BL`, **DNP at JLCPCB**, solder yourself) connected to RK3566 hardware SPI.
   - **Recommended Display — 2.0" IPS TFT 240×320 (`ST7789`, SPI):** **$2.50–$4.80 USD** (AliExpress) / **$1.50–$4.00** (LCSC). Cheaper than large monochrome OLEDs, full Cyberpunk color UI (`#00F5FF` / `#FF1080` / `#FFAE24` on `#05020B`), and supported natively by Linux `tinydrm` (`st7789v`) at 60 fps.
   - **Alternative — 1.3" (`SH1106`, ~$2–$3) or 2.42" (`SSD1309`, ~$6.50–$9.50) 128×64 Monochrome OLED:** Classic Elektron Syntakt look; works on the exact same SPI header (`BL` unused).
3. **Syntakt-Style Controls (`UI` — 8 Encoders + 16-Step Sequencer + Function Keys):**
   - **8× Rotary Encoders (`EC11` with push switch)** arranged in a 2×4 Syntakt parameter grid (THT footprints, **DNP at JLCPCB** to avoid hand-soldering fees).
   - **16× Step Sequencer Keys + 8× Function/Transport Keys** (24 keys total): scanned via **3× `74HC165` shift registers** (JLCPCB Basic SMD `C70291` / `C5947`, ~$0.07 each, 1 feeder) + 3 SPI/GPIO pins, or a 6×4 matrix — freeing RK3566 GPIOs for all 8 encoders cleanly!
   - Optional **16× Step LEDs** via `WS2812B-2020` / `SK6812MINI` single-wire chain (1 GPIO pin, 1 feeder, full RGB per-step/track color coding like Syntakt!).
4. **Modular Software Architecture (M-VAVE FM1 / Elektron "Machines" Concept):**
   - **Real-Time Audio Host (Rust, ALSA/JACK lock-free audio thread on RK3566):**
     - Multi-track groovebox engine (e.g., 8–12 tracks) with per-track parameter locks (p-locks), probability, and micro-timing.
     - **Modular Engine / "Machine" API:** Each track dynamically loads a DSP module implementing a common `SynthMachine` trait (`note_on`, `note_off`, `set_param(0..7)`, `process_block`) — supporting FM (4-op/6-op like M-VAVE FM1), Wavetable (`ReplicantWave`), Acid VA (`Replicant303`), Drum Synthesis (Kick/Snare/Hat/Perc), and Master/Send FX (`ReplicantFX`).
     - **Modular Patch & Module Loader:** Load new synth machines, wavetables, and preset packs from microSD or USB-C Mass Storage / WebMIDI.
5. **Board Size & 6-Layer Stackup:**
   - Target outline: **`98 × 72 mm`** (or **`100 × 80 mm`**, strictly `≤ 100 × 100 mm` to qualify for JLCPCB's **$2–$5 6-layer 1.6 mm ENIG + Epoxy Filled Via promo**!).
   - Stackup: **`JLC06161H-3313`** (6 layers, 1.6 mm: `F.Cu` / `In1.GND` / `In2.Sig` / `In3.Pwr` / `In4.GND` / `B.Cu`).
   - **100% of SMD components on `F.Cu` (Top Side)**; `B.Cu` used only for routing and ground pour (0 bottom-side placements).
