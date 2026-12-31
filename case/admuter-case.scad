part = "assembly"; // assembly, base, lid, lid_text, pod
tilt = 15;
turn_right = 0;

$fn = 48;
wall = 2;
gap = 0.5;
floor_t = 2;
lid_t = 2;

pi_w = 85;
pi_d = 56;
pi_t = 1.4;
pi_holes = [[3.5, 3.5], [61.5, 3.5], [3.5, 52.5], [61.5, 52.5]];
standoff_h = 3;

box_w = pi_w + 2 * (gap + wall);
box_d = pi_d + 2 * (gap + wall);
box_h = 25;
base_h = box_h - lid_t;
pi_x = wall + gap;
pi_y = wall + gap;
board_top = floor_t + standoff_h + pi_t;

post_d = 7;
post_out = 1.5;
posts = [for (x = [-post_out, box_w + post_out], y = [-post_out, box_d + post_out]) [x, y]];
pilot_d = 2.5;
pilot_depth = 12;
lid_screw_d = 3.4;

tab_t = 4;
tab_w = 12;
tab_reach = 14;
tab_hole_d = 4.5;
tab_head_d = 8.8;
tab_slot = 10;
tabs_x = [14, box_w - 14];

cam_w = 25;
cam_h = 24;
cam_holes_from_top = [2, 14.5];
cam_hole_inset = 2;
lens_from_top = 9.5;
window = 15;

pod_wall = 1.8;
cavity_w = cam_w + 0.6;
cavity_h = cam_h + 2;
pod_w = 31;
pod_h = cavity_h + 2 * pod_wall;
pod_d = 16;
front_min = 2;
seat = pod_d / 2 - front_min - (cavity_w / 2) * sin(abs(turn_right)) - 0.1;
cam_standoff = 1;
ribbon_w = 20;
bore_z = -1;

ear_t = 4;
ear_gap = 0.3;
ear_x = pod_w / 2 + ear_gap;
axis_h = 18;
bolt_d = 3.4;
nut_r = 3.25;
nut_depth = 2.5;
pod_center = [67, 44];
slot_y = pod_center[1] - 11;
fan_center = [pi_x + 29, pi_y + 32.5];
fan_hole_spacing = 24;
label = "WHO DEY";
label_size = 9;
label_t = 1;
label_center = [box_w / 2, 11];
orange = "#FB4F14";
black = "#1A1A1A";

module tab() {
    hole_y = tab_reach - tab_w / 2;
    sink = (tab_head_d - tab_hole_d) / 2;
    ends = [-tab_slot / 2, tab_slot / 2];
    difference() {
        hull() {
            translate([-(tab_w + tab_slot) / 2, -wall, 0]) cube([tab_w + tab_slot, wall, tab_t]);
            for (x = ends) translate([x, hole_y, 0]) cylinder(d = tab_w, h = tab_t);
        }
        hull() for (x = ends) translate([x, hole_y, -1]) cylinder(d = tab_hole_d, h = tab_t + 2);
        hull() for (x = ends) translate([x, hole_y, tab_t - sink]) cylinder(d1 = tab_hole_d, d2 = tab_head_d, h = sink + 0.01);
    }
}

module base() {
    difference() {
        union() {
            cube([box_w, box_d, base_h]);
            for (p = posts) translate(p) cylinder(d = post_d, h = base_h);
            for (x = tabs_x) translate([x, box_d, 0]) tab();
        }
        translate([wall, wall, floor_t]) cube([box_w - 2 * wall, box_d - 2 * wall, base_h]);
        translate([pi_x + 3, -1, board_top - 1]) cube([57, wall + 2, 8.5]);
        translate([box_w - wall - 1, wall, board_top - 1]) cube([wall + 2, box_d - 2 * wall, base_h]);
        translate([-1, pi_y + 20, floor_t]) cube([wall + 2, 16, standoff_h + 1]);
        for (p = posts) translate([p[0], p[1], base_h - pilot_depth]) cylinder(d = pilot_d, h = pilot_depth + 1);
    }
    for (h = pi_holes) translate([pi_x + h[0], pi_y + h[1], floor_t]) {
        cylinder(d = 6, h = standoff_h);
        cylinder(d = 2.4, h = standoff_h + pi_t + 1.5);
    }
}

module ear(nut) {
    difference() {
        hull() {
            translate([0, -8, 0]) cube([ear_t, 16, 1]);
            translate([0, 0, axis_h]) rotate([0, 90, 0]) cylinder(r = 6, h = ear_t);
        }
        translate([-1, 0, axis_h]) rotate([0, 90, 0]) cylinder(d = bolt_d, h = ear_t + 2);
        if (nut) translate([ear_t - nut_depth, 0, axis_h]) rotate([0, 90, 0]) cylinder(r = nut_r, h = nut_depth + 1, $fn = 6);
    }
}

module lid() {
    difference() {
        union() {
            cube([box_w, box_d, lid_t]);
            for (p = posts) translate(p) cylinder(d = post_d, h = lid_t);
        }
        for (p = posts) translate([p[0], p[1], -1]) cylinder(d = lid_screw_d, h = lid_t + 2);
        translate([pod_center[0] - 11, slot_y - 4, -1]) cube([22, 8, lid_t + 2]);
        translate([fan_center[0], fan_center[1], -1]) {
            difference() {
                cylinder(d = 28, h = lid_t + 2);
                for (a = [0, 90]) rotate(a) cube([30, 2, lid_t * 3], center = true);
            }
            for (x = [-1, 1], y = [-1, 1]) translate([x, y, 0] * fan_hole_spacing / 2) cylinder(d = 3.2, h = lid_t + 2);
        }
    }
    translate([pod_center[0], pod_center[1], lid_t]) {
        translate([ear_x, 0, 0]) ear(true);
        mirror([1, 0, 0]) translate([ear_x, 0, 0]) ear(false);
    }
}

module lid_text() {
    translate([label_center[0], label_center[1], lid_t])
        linear_extrude(label_t) text(label, size = label_size, font = "DejaVu Sans:style=Bold", halign = "center", valign = "center");
}

// The camera looks out of the front (+z) with its ribbon edge down (-y); turn_right swings it toward -x, which is right when looking out from the wall.
module pod() {
    hole_y = [for (t = cam_holes_from_top) cam_h / 2 - t];
    hole_x = cam_w / 2 - cam_hole_inset;
    lens_y = cam_h / 2 - lens_from_top;
    difference() {
        translate([-pod_w / 2, -pod_h / 2, -pod_d / 2]) cube([pod_w, pod_h, pod_d]);
        rotate([0, -turn_right, 0]) {
            translate([-cavity_w / 2, -cavity_h / 2, -pod_d]) cube([cavity_w, cavity_h, pod_d + seat]);
            translate([-window / 2, lens_y - window / 2, seat - 1]) cube([window, window, pod_d]);
            translate([-ribbon_w / 2, -pod_h, -pod_d]) cube([ribbon_w, pod_h - cavity_h / 2 + 0.01, pod_d + seat - 2]);
        }
        translate([0, 0, bore_z]) rotate([0, 90, 0]) cylinder(d = bolt_d, h = pod_w + 2, center = true);
    }
    rotate([0, -turn_right, 0]) for (x = [-hole_x, hole_x], y = hole_y) translate([x, y, seat]) mirror([0, 0, 1]) {
        cylinder(d = 4, h = cam_standoff);
        cylinder(d = 2, h = cam_standoff + 2.5);
    }
}

module assembly() {
    color(black) base();
    translate([0, 0, base_h]) {
        color(orange) lid();
        color(black) lid_text();
    }
    color(black) translate([pod_center[0], pod_center[1], box_h + axis_h]) rotate([tilt, 0, 0]) translate([0, 0, -bore_z]) pod();
}

if (part == "base") base();
if (part == "lid") lid();
if (part == "lid_text") lid_text();
if (part == "pod") translate([0, 0, pod_d / 2]) rotate([180, 0, 0]) pod();
if (part == "assembly") rotate([90, 0, 0]) assembly();
