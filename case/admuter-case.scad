
part = "assembly"; // assembly, base, lid, lid_text, pod
tilt = 15;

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
pi_x = wall + gap;
pi_y = wall + gap;
board_top = floor_t + standoff_h + pi_t;

cam_w = 25;
cam_h = 24;
cam_holes_from_top = [2, 14.5];
cam_hole_inset = 2;
lens_from_top = 9.5;
window = 15;

pod_wall = 1.8;
pod_inner_w = cam_w + 0.6;
pod_inner_h = cam_h + 2;
pod_w = pod_inner_w + 2 * pod_wall;
pod_h = pod_inner_h + 2 * pod_wall;
pod_d = 12;
front_t = 2;
cam_standoff = 1;

ear_t = 4;
ear_gap = 0.3;
axis_h = 18;
bolt_d = 3.4;
nut_r = 3.25;
nut_depth = 2.5;
pod_center = [65, box_d / 2 + 16];
fan_center = [pi_x + 29, pi_y + 32.5];
fan_hole_spacing = 24;
label = "WHO DEY";
label_size = 9;
label_t = 1;
label_center = [box_w / 2, 11];
orange = "#FB4F14";
black = "#1A1A1A";

module base() {
    difference() {
        cube([box_w, box_d, box_h - lid_t]);
        translate([wall, wall, floor_t]) cube([box_w - 2 * wall, box_d - 2 * wall, box_h]);
        translate([pi_x + 3, -1, board_top - 1]) cube([57, wall + 2, 8.5]);
        translate([box_w - wall - 1, wall, board_top - 1]) cube([wall + 2, box_d - 2 * wall, box_h]);
        translate([-1, pi_y + 20, floor_t]) cube([wall + 2, 16, standoff_h + 1]);
        for (x = [14 : 7 : 78]) translate([x, 14, -1]) cube([2.5, 33, floor_t + 2]);
    }
    difference() {
        translate([0, 0, box_h - lid_t]) cube([box_w, box_d, lid_t]);
        translate([1, 1, box_h - lid_t - 1]) cube([box_w - 2, box_d - 2, lid_t + 2]);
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
    lid_w = box_w - 2.3;
    lid_d = box_d - 2.3;
    ear_x = pod_w / 2 + ear_gap;
    difference() {
        translate([1.15, 1.15, 0]) cube([lid_w, lid_d, lid_t]);
        translate([pod_center[0] - 11, pod_center[1] - 4, -1]) cube([22, 8, lid_t + 2]);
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

module pod() {
    hole_z = [for (t = cam_holes_from_top) cam_h / 2 - t];
    hole_x = cam_w / 2 - cam_hole_inset;
    lens_z = cam_h / 2 - lens_from_top;
    front_y = pod_d / 2;
    difference() {
        translate([-pod_w / 2, -pod_d / 2, -pod_h / 2]) cube([pod_w, pod_d, pod_h]);
        translate([-pod_inner_w / 2, -pod_d / 2 - 1, -pod_inner_h / 2]) cube([pod_inner_w, pod_d + 1 - front_t, pod_inner_h]);
        translate([-window / 2, front_y - front_t - 1, lens_z - window / 2]) cube([window, front_t + 2, window]);
        translate([-10, -pod_d / 2 - 1, -pod_h / 2 - 1]) cube([20, pod_d + 1 - front_t, pod_wall + 2]);
        rotate([0, 90, 0]) cylinder(d = bolt_d, h = pod_w + 2, center = true);
    }
    for (x = [-hole_x, hole_x], z = hole_z) translate([x, front_y - front_t, z]) rotate([90, 0, 0]) {
        cylinder(d = 4, h = cam_standoff);
        cylinder(d = 2, h = cam_standoff + 2.5);
    }
}

if (part == "base") base();
if (part == "lid") lid();
if (part == "lid_text") lid_text();
if (part == "pod") rotate([-90, 0, 0]) translate([0, -pod_d / 2, 0]) pod();
if (part == "assembly") {
    color(black) base();
    translate([0, 0, box_h - lid_t]) {
        color(orange) lid();
        color(black) lid_text();
    }
    color(black) translate([pod_center[0], pod_center[1], box_h + axis_h]) rotate([tilt, 0, 0]) pod();
}
