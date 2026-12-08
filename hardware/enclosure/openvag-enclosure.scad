// OpenVAG Rev A enclosure — parametric OpenSCAD source.
// Units: mm. The authoritative CAD is the STEP exported by generate_enclosure.py;
// this file is provided for users who prefer OpenSCAD and for quick edits.
//
// $fn controls the smoothness of circular features.
$fn = 64;

board_w = 120;
board_d = 80;
board_t = 1.6;
wall = 2.0;
inner_h = 18.0;
standoff_h = 4.0;
pcb_z = wall + standoff_h;
outer_w = board_w + 2 * wall + 4;   // 128
outer_d = board_d + 2 * wall + 4;   // 88
outer_h = inner_h + wall;           // 20
lid_h = 4.0;

mount = [[-57, -37], [57, -37], [-57, 37], [57, 37]];
usb = [60, -2];
jst = [-60, 15];
led = [44, -30];
sw1 = [-28, 15];
sw2 = [-28, 22];

module rounded_box(w, d, h, r = 1) {
    minkowski() {
        cube([w - 2*r, d - 2*r, h - 2*r], center = true);
        sphere(r = r);
    }
}

module base() {
    difference() {
        translate([0, 0, outer_h/2]) rounded_box(outer_w, outer_d, outer_h, 1.0);
        translate([0, 0, wall + (outer_h - wall)/2 + 0.01])
            cube([outer_w - 2*wall, outer_d - 2*wall, outer_h - wall + 0.02], center = true);
        // USB-C
        translate([usb[0] + 2, usb[1], pcb_z + 2]) cube([4.2, 10, 4.5], center = true);
        // JST-GH
        translate([jst[0] - 2, jst[1], pcb_z + 2]) cube([4.2, 9, 4.0], center = true);
        // Vent slots
        for (y = [-24, -12, 0, 12, 24])
            translate([0, y, 13]) cube([outer_w + 1, 1.5, 2], center = true);
        // Standoff pilot holes
        for (p = mount)
            translate([p[0], p[1], wall + standoff_h/2])
                cylinder(h = standoff_h + 0.2, d = 2.2, center = true);
    }
    // Standoffs
    for (p = mount)
        translate([p[0], p[1], wall + standoff_h/2])
            difference() {
                cylinder(h = standoff_h, d = 6, center = true);
                cylinder(h = standoff_h + 0.2, d = 2.2, center = true);
            }
    // Lid lip
    translate([0, 0, outer_h - 1])
        difference() {
            cube([outer_w - 2*wall - 0.6, outer_d - 2*wall - 0.6, 1], center = false);
            translate([0.6, 0.6, -0.1])
                cube([outer_w - 2*wall - 1.8, outer_d - 2*wall - 1.8, 1.2], center = false);
        }
}

module lid() {
    difference() {
        translate([0, 0, outer_h]) rounded_box(outer_w, outer_d, lid_h, 1.0);
        translate([0, 0, outer_h + 1])
            cube([outer_w - 2*wall, outer_d - 2*wall, 2.2], center = true);
        for (p = mount) {
            translate([p[0], p[1], outer_h]) cylinder(h = lid_h + 2, d = 2.7, center = false);
            translate([p[0], p[1], outer_h + lid_h])
                cylinder(h = 2.2, d = 5.0, center = true);
        }
        for (p = [sw1, sw2])
            translate([p[0], p[1], outer_h]) cylinder(h = lid_h + 2, d = 4.4, center = false);
        translate([led[0], led[1], outer_h + lid_h/2]) cube([10, 3, lid_h + 2], center = true);
    }
    translate([-22, -34, outer_h + lid_h])
        linear_extrude(height = 0.6) text("OpenVAG", size = 7, font = "Liberation Sans:style=Bold");
}

// Render both parts separated for printing; the STEP assembly is the assembled view.
base();
translate([0, outer_d + 12, 0]) lid();
