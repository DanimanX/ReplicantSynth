# ReplicantSynth

**Standalone Modular Cyberpunk Groovebox & Synthesizer** combining the **Elektron Syntakt** hands-on workflow (8 parameter encoders + 16-step sequencer + MIDI IN/OUT + Stereo Audio Out) with an **M-VAVE FM1-inspired modular software architecture** (hot-swappable DSP synthesis "machines"), powered by **Rockchip RK3566 + 2 GB LPDDR4X + RK817-5**.

Forked from [Replicant-Recompiled-Card](https://github.com/DanimanX/Replicant-Recompiled-Card) and re-engineered from the ground up as a **6-layer 1.6 mm, Top-Side-Only PCBA** (`88.0 × 88.0 mm` — `98 × 88 mm ≤ 100 × 100 mm` even with JLCPCB PCBA edge rails!) to slash JLCPCB prototype manufacturing costs by **37.8%** (**$294.54** for 5 units / **$58.91 per synth** vs. $473.20 / $94.64 on the original 8-layer dual-sided board).

> **Author:** Daniel Rojas ([DanimanX](https://github.com/DanimanX)) · **License:** [MIT](LICENSE)
> **Support this project:** [PayPal](https://paypal.me/DanimanX?locale.x=en_US&country.x=CL)

---

## Visual Gallery

[![ReplicantSynth assembled](docs/media/synth_hero.png)](assets/ReplicantSynth.glb)

[Download the 3D assembly (.glb)](assets/ReplicantSynth.glb) · [Fabrication review](docs/VALIDATION.md)

| 360° view | Exploded assembly |
| --- | --- |
| ![Turntable](docs/media/synth_spin.gif) | ![Exploded assembly](docs/media/synth_exploded.png) |
| **Control surface** | **Rear connectors and card slot** |
| ![Controls](docs/media/synth_top.png) | ![Rear](docs/media/synth_rear.png) |
| **Display and encoder fit** | **Assembled board** |
| ![Display and shafts](docs/media/synth_open.png) | ![Populated PCB](docs/media/pcb_assembled.png) |
| **PCB front** | **PCB back** |
| ![PCB front](docs/media/pcb_top_v1.png) | ![PCB back](docs/media/pcb_bottom_v1.png) |

The visual assembly includes 213 machine placements and 10 hand-fitted parts. Blender
uses 186 KiCad component models and 37 simplified bodies for the eight EC11s, 25 switches,
three TRS sockets and USB-C. The display, keycaps, knob markings, interface and battery
are illustrative. Wiring and flex routing are omitted.

---

## Hardware Architecture

```mermaid
flowchart LR
    USB["USB-C (5V Power + USB Audio/MIDI)"] --> PMIC["RK817-5 PMIC + Stereo Audio Codec"]
    BAT["LiPo Battery (JST-PH 2P)"] <--> PMIC
    PMIC --> SOC["Rockchip RK3566 (Quad Cortex-A55)"]
    SOC <--> DDR["CXDB4CBAM-MK-A 2GB LPDDR4X (Consigned)"]
    SOC <--> SD["microSD (Linux + DSP Engines + Packs)"]
    SOC <--> TFT["2.0in IPS TFT 240x320 ST7789 (SPI 60fps)"]
    SOC <--> ENC["8x EC11 Rotary Encoders (2x4 Syntakt Grid)"]
    SOC <--> KEYS["24x Tactile Keys (4x6 N-Key Rollover Matrix)"]
    SOC <--> MIDI["MIDI IN (TLP2361) + MIDI OUT (3.5mm TRS-A)"]
    PMIC --> AUDIO["Stereo Audio Out (3.5mm TRS)"]
```

### Key Hardware Specifications
- **Compute Core:** Rockchip **RK3566** (4× ARM Cortex-A55 @ 1.8 GHz, FCCSP-565) + **2 GB LPDDR4X** (`CXDB4CBAM-MK-A`, LCSC `C20598565`, 200-ball TFBGA — uses consigned JLCPCB inventory)
- **Power & Audio Codec:** **RK817-5** (QFN-68) — all SoC/DDR rails, 3.5 A LiPo battery charger, RTC, and integrated stereo DAC + capless headphone/line driver wired directly to **Stereo Audio Out** (`J2`, 3.5 mm TRS)
- **MIDI I/O:** Galvanically isolated **MIDI IN** (`TLP2361` optocoupler) and buffered **MIDI OUT** (`SN74LVC1G17DBV`) over 3.5 mm **TRS Type A** jacks (`J7`, `J8`) on RK3566 `UART8_M0` (exact 31,250 baud)
- **Display (Validated Low-Cost Option):** **2.0" IPS TFT 240×320 (`ST7789`, 8-pin SPI)** — **$2.50–$4.80 USD** on AliExpress ($1.50–$4.00 LCSC), full Cyberpunk color palette, native Linux `tinydrm` (`st7789v`) driver at 60 fps. The same 8-pin SPI header (`J9`) also supports 1.3" (`SH1106`, ~$2–$3) or 2.42" (`SSD1309`, ~$6.50–$9.50) monochrome 128×64 OLEDs.
- **Syntakt-Style Control Surface:**
  - **8× EC11 Rotary Encoders** with push-switch (`ENC1..ENC8`, 2×4 grid, DNP for DIY soldering to eliminate JLCPCB hand-soldering fees)
  - **24× SMD Tactile Keys** (`K1..K24`: 16 step sequencer trigs + 8 transport/function keys) in a **4×6 diode-isolated N-key rollover matrix** using JLCPCB Basic parts (`TS-1187A-B-A-B` `C318884` + `1N4148WS` `C2128`)
- **PCB Verification (`KiCad 10.0.9`):**
  - **6 layers (`JLC06161H-3313`, 1.6 mm), `88.0 × 88.0 mm`** (`98 × 88 mm` with PCBA edge rails), ENIG + Epoxy Filled & Capped vias (POFV)
  - **KiCad 10.0.9 with project rules · 0 ERC/DRC errors or warnings · 0 unconnected items · 0 parity errors**
  - **100% Top-Side (`F.Cu`) SMD placement** — **34 unique BOM lines, 213 placed parts**, 0 bottom-side placements, 0 THT hand-soldering fees

---

## Verified JLCPCB Cost Comparison (5 Units, Live Quote)

| Cost Driver | Original 8L Dual-Side Quote | ReplicantSynth 6L Top-Side (Verified Live Quote) | Savings |
|---|---:|---:|---:|
| **PCB Fabrication (5 pcs)** | $141.33 (8L, 1.2 mm, Impedance ±10%) | **$49.60** (6L, 1.6 mm, `88×88 mm` Special Offer, ENIG, POFV) | **-$91.73** |
| **PCBA Setup + Stencil + Fixture** | $84.58 (Both Sides + Fixture) | **$34.02** (Top-Side Only, 1 stencil, $0 fixture) | **-$50.56** |
| **Feeders Loading Fee** | $71.30 (48 unique parts) | **$52.70** (34 unique parts, Audio shares MIDI jack) | **-$18.60** |
| **Components (with consigned `U2` RAM)** | $141.30 | **$128.80** (`U2` at $0.00 consigned, 0 shortages) | **-$12.50** |
| **X-Ray + SMT + Hand-Soldering + Pack** | $34.69 (incl. $4.17 THT) | **$29.42** ($0.00 hand-soldering) | **-$5.27** |
| **Total (5 units, excl. shipping)** | **$473.20** ($94.64 / board) | **$294.54** (**$58.91 / synth**) | **-$178.66 (-37.8%)** |

**Fabrication hold.** All six clock and strobe pairs meet the geometric matching goal. Both command/address groups and all four byte groups exceed the routing targets. See [validation results](docs/VALIDATION.md) before ordering.

Files for JLCPCB manufacturing review are in [`hardware/jlcpcb/`](hardware/jlcpcb/):
- [`ReplicantSynth_v1.0_6L_gerbers.zip`](hardware/jlcpcb/ReplicantSynth_v1.0_6L_gerbers.zip)
- [`bom_jlcpcb.csv`](hardware/jlcpcb/bom_jlcpcb.csv)
- [`cpl_jlcpcb.csv`](hardware/jlcpcb/cpl_jlcpcb.csv)
- [`drc_report.json`](hardware/jlcpcb/drc_report.json)

---

## 3D-Printable Enclosure (`hardware/shell/`)

The 94.8 × 94.8 × 24.3 mm enclosure fits the 88 × 88 mm board. The power button
is on top. The left side has a microSD slot. The rear has USB-C and three TRS ports.

**Check the panel before printing.** The portrait ST7789 model assumes a 34 × 44 × 2 mm
glass assembly with a 30.6 × 40.8 mm active area. Its underside sits 8.1 mm above
the PCB. The EC11 shaft centers come from the rotated footprint circles. The modeled
clearance is 0.65 mm from panel to shaft opening, 1.20 mm from active area to knob
and 1.60 mm above the encoder body. The knob skirt clears the panel top by 2.30 mm.
The recess leaves a 0.45 mm web beside the shaft opening. Confirm the panel outline, flex bend, retention,
actual shaft collar, battery and print tolerances with the purchased parts.

- [`replicant_synth_front.stl`](hardware/shell/replicant_synth_front.stl) — Top control panel
- [`replicant_synth_back.stl`](hardware/shell/replicant_synth_back.stl) — Bottom tray & LiPo battery bay
- [`replicant_synth_pair.stl`](hardware/shell/replicant_synth_pair.stl) — Side-by-side print plate
- [`replicant_synth_shell.scad`](hardware/shell/replicant_synth_shell.scad) — OpenSCAD geometry generated from the same operations as the STLs

**Recommended Print Settings:** PLA/PETG/ASA, 0.20 mm layer height, 3 perimeters, 20% gyroid infill, print front shell face-down for a clean matte texture.

---

## Modular Software Architecture (`synth-engine/` & `arm/`)

Inspired by the **M-VAVE FM1** and **Elektron Syntakt "Machines"**, `synth-engine/` implements a real-time, lock-free, zero-allocation **Rust DSP host** where every track dynamically loads hot-swappable synthesis engines implementing `SynthMachine`:

- **`Fm4OpMachine`** — 4-operator FM synthesizer with 4 algorithms, ratio, mod index, feedback, and envelope (M-VAVE FM1 style)
- **`Acid303Machine`** — Saw/Square oscillator + resonant ZDF lowpass filter + overdrive (Replicant303 style)
- **`DrumSynthMachine`** — Syntakt-style analog/FM kick, snare, and percussion synthesizer with pitch sweep and noise/click layers
- **`ReplicantSynthHost`** — Multi-track 16-step sequencer with per-step **parameter locks (p-locks)** and master soft-clipper

```bash
cd synth-engine
cargo test
```

Linux Device Tree for RK3566 + 2.0" `ST7789` SPI display + `RK817-5` audio codec + `UART8` MIDI is in [`arm/dts/rk3566-replicant-synth.dts`](arm/dts/rk3566-replicant-synth.dts).

---

## Reproducing Hardware & Visual Assets

```bash
# 1. Regenerate KiCad schematic & run ERC
python3 tools/gen_schematic.py
kicad-cli sch erc --severity-all --exit-code-violations hardware/synth/replicant_synth.kicad_sch

# 2. Review DDR length mismatches before releasing the manufacturing package
python3 tools/check_ddr_lengths.py

# Export 6-layer JLCPCB Gerbers, BOM & CPL for review
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 tools/gen_jlcpcb.py

# 3. Regenerate 3D-printable STLs & Cyberpunk Blender renders
python3 tools/synth_fit.py
blender --background --python tools/blender_synth_shell.py
EXPORT_GLB=1 blender --background --python tools/blender_synth_shell.py
SPIN=1 blender --background --python tools/blender_synth_shell.py  # requires ffmpeg
```

---

## License

MIT License — see [LICENSE](LICENSE).
