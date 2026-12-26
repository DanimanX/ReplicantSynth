// ReplicantSynth v1.0 — Parametric 3D-Printable Enclosure (OpenSCAD)
// 99.5 x 92.0 mm 6-layer PCB + 2.0" IPS TFT (ST7789) + 8x EC11 + 24x Keys + LiPo bay
PCB_W = 99.5; PCB_H = 97.0; PCB_T = 1.6;
WALL = 3.0; CLR = 0.4; OX = 3.4; OY = 3.4;
OUT_W = 106.3; OUT_H = 103.8;
FRONT_Z = 10.5; BACK_Z = 12.5;

module front_shell() {
  difference() {
    cube([OUT_W, OUT_H, FRONT_Z]);
    translate([WALL, WALL, -0.5]) cube([OUT_W - 2*WALL, OUT_H - 2*WALL, FRONT_Z - 2.2 + 0.5]);
    // 2.0" IPS TFT 240x320 ST7789 window (40.8 x 30.6 mm)
    translate([OX + 5.0, OUT_H - (OY + 29.5) - 15.3, FRONT_Z - 2.2 - 0.5]) cube([40.8, 30.6, 4.0]);
    // 8x EC11 rotary encoders (2x4 Syntakt grid)
    for (r = [0:1], c = [0:3])
      translate([OX + 52.5 + c*13.0, OUT_H - (OY + 26.5 + r*17.0), FRONT_Z - 2.2 - 0.5]) cylinder(d=7.6, h=4.0, $fn=32);
    // 24x Syntakt step/function keys (3x8)
    for (r = [0:2], c = [0:7])
      translate([OX + 9.0 + c*11.6 - 3.6, OUT_H - (OY + 62.5 + r*11.0) - 3.6, FRONT_Z - 2.2 - 0.5]) cube([7.2, 7.2, 4.0]);
  }
}

module back_shell() {
  difference() {
    cube([OUT_W, OUT_H, BACK_Z]);
    translate([WALL, WALL, 2.2]) cube([OUT_W - 2*WALL, OUT_H - 2*WALL, BACK_Z]);
    for (i = [0:5]) translate([OX + 14.0, OUT_H - (OY + 22.0 + i*4.0), -0.5]) cube([28.0, 1.4, 4.0]);
  }
}

front_shell();
translate([OUT_W + 10, 0, 0]) back_shell();
