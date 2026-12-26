// ReplicantSynth 88 mm board. Dimensions in mm. Regenerate with blender_synth_shell.py.
module front_shell() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
translate([0,0,0]) cube([94.8,94.8,11.8]);
translate([3,3,-0.5]) cube([88.8,88.8,10.1]);
}
translate([3.65,41,9]) cube([30.6,40.8,4]);
}
translate([1.75,39.2,7.9]) cube([34.4,44.4,2.4]);
}
translate([40.4,59.4,9]) cylinder(r=3.8,h=4,$fn=64);
}
translate([54.7,59.4,9]) cylinder(r=3.8,h=4,$fn=64);
}
translate([69,59.4,9]) cylinder(r=3.8,h=4,$fn=64);
}
translate([83.3,59.4,9]) cylinder(r=3.8,h=4,$fn=64);
}
translate([40.4,41.8,9]) cylinder(r=3.8,h=4,$fn=64);
}
translate([54.7,41.8,9]) cylinder(r=3.8,h=4,$fn=64);
}
translate([69,41.8,9]) cylinder(r=3.8,h=4,$fn=64);
}
translate([83.3,41.8,9]) cylinder(r=3.8,h=4,$fn=64);
}
translate([6.4,12.2,9]) cube([7,7,4]);
}
translate([17,12.2,9]) cube([7,7,4]);
}
translate([27.6,12.2,9]) cube([7,7,4]);
}
translate([38.2,12.2,9]) cube([7,7,4]);
}
translate([48.8,12.2,9]) cube([7,7,4]);
}
translate([59.4,12.2,9]) cube([7,7,4]);
}
translate([70,12.2,9]) cube([7,7,4]);
}
translate([80.6,12.2,9]) cube([7,7,4]);
}
translate([6.4,4,9]) cube([7,7,4]);
}
translate([17,4,9]) cube([7,7,4]);
}
translate([27.6,4,9]) cube([7,7,4]);
}
translate([38.2,4,9]) cube([7,7,4]);
}
translate([48.8,4,9]) cube([7,7,4]);
}
translate([59.4,4,9]) cube([7,7,4]);
}
translate([70,4,9]) cube([7,7,4]);
}
translate([80.6,4,9]) cube([7,7,4]);
}
translate([6.4,20.4,9]) cube([7,7,4]);
}
translate([17,20.4,9]) cube([7,7,4]);
}
translate([27.6,20.4,9]) cube([7,7,4]);
}
translate([38.2,20.4,9]) cube([7,7,4]);
}
translate([48.8,20.4,9]) cube([7,7,4]);
}
translate([59.4,20.4,9]) cube([7,7,4]);
}
translate([70,20.4,9]) cube([7,7,4]);
}
translate([80.6,20.4,9]) cube([7,7,4]);
}
translate([83.4,85.9,9]) cylinder(r=2.8,h=4,$fn=32);
}
translate([28.15,91.3,-0.5]) cube([11.5,4.2,5.7]);
}
translate([43.7,91.3,-0.5]) cube([7.4,4.2,6.7]);
}
translate([55.7,91.3,-0.5]) cube([7.4,4.2,6.7]);
}
translate([67.7,91.3,-0.5]) cube([7.4,4.2,6.7]);
}
translate([-0.5,66.9,-0.5]) cube([4.2,16,4.5]);
}
}
module back_shell() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
difference() {
union() {
difference() {
union() {
difference() {
union() {
difference() {
union() {
difference() {
translate([0,0,0]) cube([94.8,94.8,12.5]);
translate([3,3,2.2]) cube([88.8,88.8,11.3]);
}
translate([5.5,5.5,2]) cylinder(r=2.8,h=8.9,$fn=32);
}
translate([5.5,5.5,-0.5]) cylinder(r=1.35,h=14,$fn=32);
}
translate([89.3,5.5,2]) cylinder(r=2.8,h=8.9,$fn=32);
}
translate([89.3,5.5,-0.5]) cylinder(r=1.35,h=14,$fn=32);
}
translate([5.5,89.3,2]) cylinder(r=2.8,h=8.9,$fn=32);
}
translate([5.5,89.3,-0.5]) cylinder(r=1.35,h=14,$fn=32);
}
translate([89.3,89.3,2]) cylinder(r=2.8,h=8.9,$fn=32);
}
translate([89.3,89.3,-0.5]) cylinder(r=1.35,h=14,$fn=32);
}
translate([17.4,69.4,-0.5]) cube([28,1.4,3.7]);
}
translate([17.4,65.4,-0.5]) cube([28,1.4,3.7]);
}
translate([17.4,61.4,-0.5]) cube([28,1.4,3.7]);
}
translate([17.4,57.4,-0.5]) cube([28,1.4,3.7]);
}
translate([17.4,53.4,-0.5]) cube([28,1.4,3.7]);
}
translate([17.4,49.4,-0.5]) cube([28,1.4,3.7]);
}
translate([28.15,91.3,10.1]) cube([11.5,4.2,3]);
}
translate([43.7,91.3,10.1]) cube([7.4,4.2,3]);
}
translate([55.7,91.3,10.1]) cube([7.4,4.2,3]);
}
translate([67.7,91.3,10.1]) cube([7.4,4.2,3]);
}
}
front_shell(); translate([104.8,0,0]) back_shell();
