# RR Card Micro HDMI prototype

![Exploded assembly](../../docs/media/exploded_hdmi.png)

Open [rr_card/rr_card.kicad_pro](rr_card/rr_card.kicad_pro) in KiCad 10. This is a separate, routed hardware experiment based on the Wi-Fi board. Use the KiCad files in this directory as the source of truth. The default export and Linux configuration still target the original card. See [the review report](review/README.md) for manufacturing constraints. Do not order this revision before electrical and mechanical review.

## Changes

- J9 uses the Molex 46765-0xxx Type D footprint, F.Cu, 90°, origin (55.8, 34.8) mm. The footprint edge guide is at PCB X = 57.5 mm. The four shield pads and signal shields connect to GND. CEC and utility are unused.
- J1 is a right-angle JST S2B-PH-K-S on B.Cu at (54.5, 40.25) mm, 180°. J3 keeps the headphone pinout at (40, 50.7) mm on B.Cu, 270°. J1 and J3 are populated through-hole parts. Use the [factory assembly instructions](review/ASSEMBLY.md). MIDI, microSD and USB-C remain in place.
- R40 is 1.62 kΩ 1% to GND. See the [Radxa Zero 3W RK3566 reference schematic, page 10](https://dl2.radxa.com/zero3/docs/hw/3w/radxa_zero_3w_schematic_v1.11_20250116.pdf#page=10). The card uses direct TMDS traces. R41/R42 and C140 form the HPD divider and filter. Q2/Q3 translate DDC between the 3.3 V GPIO domain and HDMI_5V. Check HPD thresholds, DDC pull-ups, sink capacitance and power sequencing against the final parts.
- U12 replaces F1. Its ON input follows USB_VBUS. HDMI requires USB power. C142 and C143 provide local input and output bypassing.
- D10–D17 protect the eight TMDS lines. D18–D21 protect HPD, SCL, 5 V and SDA. The layout uses short branches to the rear side. Include those branches in signal-integrity analysis.
- Print front, back and lid for fit trials. The pair file contains only the two main halves. The separate rear hatch allows installation of the battery. The SCAD version omits engraving. Do not use through-screws. See [Pocket fit limits](review/POCKET_FIT.md).

## Reproduce the checks

Run these commands at the repository root. Use the KiCad Python interpreter for the export. The shell generator needs NumPy and manifold3d. The optional field calculation needs NumPy and SciPy.

```sh
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 tools/gen_jlcpcb.py --hdmi
python3 tools/check_hdmi.py
python3 tools/gen_hdmi_shell.py
python3 tools/check_pocket_fit.py
python3 tools/estimate_hdmi.py
```

The checker compares total planar copper per polarity including protection branches, excluding via barrels. The 0.05 mm limit is a regression check. It does not establish electrical delay.

| Pair | P (mm) | N (mm) | Vias per side |
|---|---:|---:|---:|
| CLK | 27.9512 | 27.9504 | 2 |
| D0 | 24.3931 | 24.4157 | 1 |
| D1 | 24.8050 | 24.7944 | 2 |
| D2 | 21.7603 | 21.7604 | 1 |

Enable HDMI and DDC in the target device tree before testing HPD, EDID, video, audio and Pocket mirroring. No video mode has been tested on hardware.


## Assembly orientation and renders

The STL files place both interiors upward. Rotate the front 180° around its vertical cartridge axis (Y) when assembling it. Keep the rear frame in its supplied orientation. Looking at the engraving, the Micro HDMI opening is on the right. The separate lid covers the rear battery opening.

Run `python3 tools/render_hdmi.py` at the repository root with KiCad 10, Blender 5.3 and FFmpeg on PATH, plus NumPy and manifold3d. Set `KICAD10_3DMODEL_DIR` to the local KiCad models folder. Use `--pcb` or `--shell` to rebuild only one group. Blender uses the STL files for the housing and a KiCad GLB for the exploded PCB. Some VRML parts use simplified bodies in Blender. The standalone PCB views come directly from KiCad.
