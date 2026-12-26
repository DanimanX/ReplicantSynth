# ReplicantSynth

**Standalone Modular Cyberpunk Groovebox & Synthesizer** inspired by the **Elektron Syntakt** workflow (16-step sequencer + 8 parameter encoders + MIDI IN/OUT + Audio Out) and **M-VAVE FM1** modular software architecture (hot-swappable synth/drum/FX "machines"), powered by **Rockchip RK3566 + 2 GB LPDDR4X + RK817-5**.

Forked from [Replicant-Recompiled-Card](https://github.com/DanimanX/Replicant-Recompiled-Card) and redesigned for **low-cost 6-layer single-sided JLCPCB manufacturing** (~$40–$45/unit in a 5-piece prototype run).

> **Author:** Daniel Rojas (`DanimanX`) · **License:** MIT
> **Support:** [PayPal](https://paypal.me/DanimanX?locale.x=en_US&country.x=CL)

---

## Project Goal

1. **Syntakt-Style Hardware Workflow:** Compact standalone synthesizer/groovebox with **8 rotary encoders** (2×4 parameter matrix), **16-step sequencer trig keys** + transport/page keys, **MIDI IN & MIDI OUT** (TRS-A 3.5 mm), **Stereo Audio Out** (3.5 mm TRS via RK817-5), **USB-C** (power + USB Audio/MIDI), **microSD**, and LiPo battery support.
2. **Modular Software Architecture (M-VAVE FM1 / Elektron "Machines" style):** Real-time Rust DSP host on RK3566 Linux where each track loads swappable synthesis modules (`FM`, `Wavetable`, `Acid 303`, `Drum Machines`, `FX`) and user sound packs from microSD / USB.
3. **Validated Low-Cost Display:** **2.0" IPS TFT 240×320 (`ST7789`, SPI 8-pin, ~$2.50–$4.80 USD)** — full Cyberpunk color palette, native Linux `st7789v` driver at 60 fps, and pin-compatible with 1.3"/2.42" 128×64 OLED (`SH1106`/`SSD1309`).
4. **Low-Cost Manufacturing:** **6-layer 1.6 mm**, `≤ 100 × 100 mm`, **Top-Side Only PCBA** on JLCPCB using consigned `CXDB4CBAM-MK-A` LPDDR4X RAM — targeting **~$200–$225 for 5 units** (down from $473.20).

---

## Why This Fork Exists

The original 8-layer dual-sided Micro HDMI Analogue Pocket cartridge quoted at **$473.20 for 5 units** ($94.64/board) on JLCPCB due to:
- 8-layer 1.2 mm PCB ($90) + paid ENIG ($17.20) + paid Impedance Control ($33.08)
- Dual-sided Standard PCBA ($331.87: double setup fee, assembly fixture, double stencil, 48 unique parts)

**ReplicantSynth** keeps the exact same compute core (**RK3566 + consigned CXMT LPDDR4X `CXDB4CBAM-MK-A` + RK817-5 PMIC/Audio Codec**) and drops everything tied to Analogue Pocket and HDMI to hit a **6-layer 1.6 mm, Top-Side Only PCBA** target (**~$195–$225 for 5 units**).

---

## Hardware Architecture (Target v1.0)

```mermaid
flowchart LR
    USB["USB-C (Power + USB Audio/MIDI)"] --> PMIC["RK817-5 PMIC + Audio Codec"]
    BAT["LiPo Battery (JST-PH)"] <--> PMIC
    PMIC --> SOC["Rockchip RK3566 (Quad A55)"]
    SOC <--> DDR["CXDB4CBAM-MK-A 2GB LPDDR4X (Consigned)"]
    SOC <--> SD["microSD (Linux + DSP Engine)"]
    SOC <--> OLED["OLED Display (SPI/I2C Header)"]
    SOC <--> UI["Encoders & Step Keys (GPIO / Expander)"]
    SOC <--> MIDI["MIDI IN (TLP2361) + MIDI OUT (TRS-A 3.5mm)"]
    PMIC --> AUDIO["Stereo Headphone / Line Out (3.5mm)"]
```

### Core Specs
- **SoC:** Rockchip RK3566 (4× Cortex-A55 @ 1.8 GHz, FCCSP-565) — runs real-time Rust/Linux synth engines (`ReplicantWave`, `ReplicantPeak`, `Replicant303` DSP engines)
- **RAM:** 2 GB LPDDR4X (`CXDB4CBAM-MK-A`, LCSC `C20598565` — using consigned JLCPCB inventory)
- **PMIC & Audio:** RK817-5 (power management, LiPo charger, RTC, and integrated stereo DAC + headphone/line driver)
- **Storage:** microSD slot (Buildroot Linux + real-time audio kernel)
- **Connectivity:** USB-C (5 V power + USB-MIDI / USB-Audio), MIDI IN (TLP2361 optocoupler) & MIDI OUT (3.5 mm TRS-A), 3.5 mm Stereo Audio Out
- **Interface:** SPI/I2C OLED header (128×64 or 256×64 SSD1322), rotary encoders + tactile buttons (THT/header for DIY soldering to eliminate JLCPCB hand-soldering fees)
- **PCB Target:** **6-layer 1.6 mm**, `≤ 100 × 100 mm`, **ENIG + Epoxy Filled & Capped vias** (JLCPCB 6L Special Offer), **Top-Side Only PCBA**

---

## Repository Structure

| Path | Description |
|---|---|
| `docs/REPLICANTSYNTH_ARCHITECTURE.md` | Cost-reduction breakdown, 6-layer stackup plan, and pinout budget |
| `hardware/rr_card/` | Inherited KiCad schematic & PCB baseline (to be refactored to 6L single-sided `replicant_synth`) |
| `hardware/memory/` | RK3566 ↔ LPDDR4X ballmap and net tables (reused verbatim) |
| `hardware/rk3566/` | RK3566 FCCSP-565 ball coordinates |
| `tools/` | Python/C++ KiCad schematic, PCB, DDR router, and JLCPCB export scripts |
| `arm/` | Buildroot Linux image, RK3566 device tree (`dts`), and native launcher/DSP host |

---

## Roadmap

1. **Phase 1 — 6-Layer Single-Sided Schematic:** Strip Pocket level shifters (`U3–U7`), edge connector (`J5`), and Wi-Fi pad; add OLED header, encoder/button interface, and 3.5 mm Stereo Audio Out from RK817-5.
2. **Phase 2 — 6-Layer ≤100×100 mm PCB & DDR Routing:** Update `set_stackup.py` to `JLC06161H-3313` (1.6 mm), move all SMD components to `F.Cu` (top side only), route LPDDR4X + RK3566 cleanly, verify DRC = 0.
3. **Phase 3 — JLCPCB Quote Verification:** Re-quote 5 units on JLCPCB and confirm total ≤ $225 (excl. shipping).
4. **Phase 4 — Synth Firmware & Enclosure:** Buildroot real-time audio image + OLED UI + 3D-printable Cyberpunk desktop/pocket enclosure.
