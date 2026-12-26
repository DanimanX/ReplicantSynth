# RR Card Micro HDMI · Request for fully assembled prototype quotation

**Hold production.** The revised geometry clears the simplified Pocket models. Test a physical sample, mating leads and HDMI cable access before release.

Engineering review only. Before production, confirm the 1.2 mm eight-layer stack, 100 ohm differential HDMI geometry, filled and capped vias in pad, 0201 assembly and connector orientation. Quote a fully populated board with all soldering and antenna termination completed at the factory. Flag unavailable operations before accepting the order.

## Standard assembly

Fit all 212 placements in the BOM and CPL including both bottom-side through-hole connectors. Verify pin 1 against the PCB before soldering. The position file uses the through-hole footprint origin at pin 1 for J1 and J3.

| Reference | Part | Pin order |
|---|---|---|
| J1 | JST S2B-PH-K-S(LF)(SN), C173752 | 1 VBAT, 2 BAT_N |
| J3 | HanElectricity 1271WV-4P, C7470080 | 1 HP_L, 2 HP_R, 3 HP_SNS, 4 GND |

Supply compatible preterminated mating leads. Check actual mating depth, cable bend and polarity before connecting a battery. Use the keyed battery plug. Do not solder leads to the PCB in place of either connector. J5 consists of PCB edge contacts. Leave R24 unpopulated per schematic.

J1 pin 1 is at (54.50, 40.25) mm on B.Cu, rotation 180°. Its mating opening faces increasing PCB Y, toward the edge fingers. J3 pin 1 is at (40.00, 50.70) mm on B.Cu, rotation 270°. Confirm pin numbers in the assembly viewer. The position file uses negative Y.

Dry fit the preterminated leads before installing the PCB. Route battery wires to the rear compartment without crossing the contacts or pinching the pack. Check the audio lead exit through the rear shoulder. Install the battery from the rear and trial fit the separate lid. No screws through the board or pack. Confirm retention, insulation and wire clearance with the prototype. The lid and main seam have flat bonding surfaces without locks.

## Additional factory operation required

Quote one BL-R8188EU1 ETV Wi-Fi module (seller SKU 6112304718308) and one 2.4 GHz antenna with 50 ohm microcoax per board, including sourcing and soldering. U11 has no paste apertures and is outside the automated placement files. Verify the sample against the supplied U11.pdf template printed at 100 percent, including the 20 mm calibration square. RF contact spacing is estimated. Stop for engineering review on mismatch.

Fit U11 on the rear behind microSD. Viewed from the rear with USB-C up, the top row from left to right is pad 6 ANT (coax centre), pad 5 GND (shield). The lower row is 1 VCC_3V3, 2 USB D−, 3 USB D+, 4 GND. Provide strain relief. Verify continuity, absence of shorts, USB enumeration and antenna performance in the enclosure. Confirm final cable and antenna dimensions before release.
