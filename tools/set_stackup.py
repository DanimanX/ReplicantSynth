#!/usr/bin/env python3
"""Write the JLCPCB 6-layer 1.6 mm ENIG + POFV stack-up (JLC06161H-3313:
F.Cu / In1.Cu GND / In2.Cu Sig / In3.Cu Sig / In4.Cu GND / B.Cu)
into hardware/synth/replicant_synth.kicad_pcb and ensure LPDDR4X net classes exist."""
import json, re
from pathlib import Path

HW = Path(__file__).resolve().parent.parent / "hardware" / "synth"
pcb = HW / "replicant_synth.kicad_pcb"
t = pcb.read_text()

def cu(n, th):
    return f'\t\t\t(layer "{n}"\n\t\t\t\t(type "copper")\n\t\t\t\t(thickness {th})\n\t\t\t)\n'

def di(i, typ, th, er):
    return (f'\t\t\t(layer "dielectric {i}"\n\t\t\t\t(type "{typ}")\n\t\t\t\t(thickness {th})\n\t\t\t\t(material "FR4")\n'
            f'\t\t\t\t(epsilon_r {er})\n\t\t\t\t(loss_tangent 0.02)\n\t\t\t)\n')

# JLCPCB JLC06161H-3313 (6-layer 1.6 mm, 1 oz outer / 0.5 oz inner, ENIG)
stack = (
    '\t\t(stackup\n'
    '\t\t\t(layer "F.SilkS"\n\t\t\t\t(type "Top Silk Screen")\n\t\t\t)\n'
    '\t\t\t(layer "F.Paste"\n\t\t\t\t(type "Top Solder Paste")\n\t\t\t)\n'
    '\t\t\t(layer "F.Mask"\n\t\t\t\t(type "Top Solder Mask")\n\t\t\t\t(thickness 0.01)\n\t\t\t\t(material "Solder Mask")\n\t\t\t\t(epsilon_r 3.8)\n\t\t\t\t(loss_tangent 0.02)\n\t\t\t)\n'
    + cu("F.Cu", 0.035)
    + di(1, "prepreg", 0.0994, 4.05) + cu("In1.Cu", 0.0152)
    + di(2, "core", 0.55, 4.6) + cu("In2.Cu", 0.0152)
    + di(3, "prepreg", 0.1266, 4.05) + cu("In3.Cu", 0.0152)
    + di(4, "core", 0.55, 4.6) + cu("In4.Cu", 0.0152)
    + di(5, "prepreg", 0.0994, 4.05) + cu("B.Cu", 0.035)
    + '\t\t\t(layer "B.Mask"\n\t\t\t\t(type "Bottom Solder Mask")\n\t\t\t\t(thickness 0.01)\n\t\t\t\t(material "Solder Mask")\n\t\t\t\t(epsilon_r 3.8)\n\t\t\t\t(loss_tangent 0.02)\n\t\t\t)\n'
    '\t\t\t(layer "B.Paste"\n\t\t\t\t(type "Bottom Solder Paste")\n\t\t\t)\n'
    '\t\t\t(layer "B.SilkS"\n\t\t\t\t(type "Bottom Silk Screen")\n\t\t\t)\n'
    '\t\t\t(copper_finish "ENIG")\n'
    '\t\t\t(dielectric_constraints no)\n'
    '\t\t)\n'
)

t = re.sub(r"\t\t\(stackup.*?\n\t\t\)\n", "", t, flags=re.S)
t = t.replace("\t(setup\n", "\t(setup\n" + stack, 1)
pcb.write_text(t)

pro = HW / "replicant_synth.kicad_pro"
d = json.loads(pro.read_text())
base = d.setdefault("net_settings", {}).setdefault("classes", [{
    "name": "Default", "track_width": 0.1, "clearance": 0.09, "via_diameter": 0.3, "via_drill": 0.15,
    "microvia_diameter": 0.3, "microvia_drill": 0.1, "diff_pair_width": 0.12, "diff_pair_gap": 0.1
}])[0]

def cls(name, w, gap=None):
    c = dict(base); c["name"] = name; c["track_width"] = w; c["clearance"] = 0.09
    if gap: c["diff_pair_width"] = w; c["diff_pair_gap"] = gap
    return c

d["net_settings"]["classes"] = [base, cls("DDR_SE", 0.095), cls("DDR_DIFF", 0.095, 0.10), cls("Power", 0.15)]
pats = [("DDR_DIFF", "LPDDR4_*_CLK_*"), ("DDR_DIFF", "LPDDR4_*_DQS*"), ("DDR_SE", "LPDDR4_*_DQ*"), ("DDR_SE", "LPDDR4_*_DM*"),
        ("DDR_SE", "LPDDR4_*_A*"), ("DDR_SE", "LPDDR4_*_CKE*"), ("DDR_SE", "LPDDR4_*_CS*"), ("DDR_SE", "LPDDR4_*_ODT*")] + \
       [("Power", n) for n in ("VCC_3V3", "VCC_1V1", "VCC_1V8", "VDDQ_0V6", "VCCA_0V9", "VCCA_1V8", "VSYS", "VBAT", "VDD_CPU", "VDD_LOGIC", "USB_VBUS", "VCC_SD")]
d["net_settings"]["netclass_patterns"] = [{"netclass": c, "pattern": q} for c, q in pats]
# JLCPCB 6-layer POFV design rules (exact match to JLCPCB 6L capabilities)
ds_cfg = d.setdefault("board", {}).setdefault("design_settings", {})
ds_cfg["rules"] = {
    "max_error": 0.005,
    "min_clearance": 0.09,
    "min_connection": 0.0,
    "min_copper_edge_clearance": 0.2,
    "min_groove_width": 0.0,
    "min_hole_clearance": 0.13,
    "min_hole_to_hole": 0.2,
    "min_microvia_diameter": 0.2,
    "min_microvia_drill": 0.1,
    "min_resolved_spokes": 1,
    "min_silk_clearance": 0.0,
    "min_text_height": 0.8,
    "min_text_thickness": 0.08,
    "min_through_hole_diameter": 0.15,
    "min_track_width": 0.09,
    "min_via_annular_width": 0.05,
    "min_via_diameter": 0.25,
    "solder_mask_to_copper_clearance": 0.0,
    "use_height_for_length_calcs": True,
}
ds_cfg["rule_severities"] = {
    "hole_to_hole": "warning",
    "holes_co_located": "warning",
    "isolated_copper": "warning",
    "silk_edge_clearance": "ignore",
    "silk_over_copper": "ignore",
    "silk_overlap": "ignore",
    "track_not_centered_on_via": "ignore",
    "missing_courtyard": "ignore",
    "footprint_filters_mismatch": "ignore",
    "footprint_type_mismatch": "ignore",
}
pro.write_text(json.dumps(d, indent=2))
print("6-layer JLC06161H-3313 stack-up + DDR net classes written")
