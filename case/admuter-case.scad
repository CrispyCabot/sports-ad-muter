part = "assembly"; // assembly, base, lid, lid_text, pod, fan_test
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
box_h = 26;
base_h = box_h - lid_t;
pi_x = wall + gap;
pi_y = wall + gap;
board_top = floor_t + standoff_h + pi_t;
port_bottom = floor_t + 0.5;

post_d = 7;
post_out = 1.5;
posts = [for (x = [-post_out, box_w + post_out], y = [-post_out, box_d + post_out]) [x, y]];
post_web = 6;
pin_d = 3;
pin_hole_d = 3.3;
clip_w = 8;
clip_t = 1.5;
clip_gap = 0.6;
clip_root = 6;
clip_hook = 1;
clips_front = [67, 77];
clips_back = [16, 46, 77];

tab_t = 3.5;
tab_w = 12;
tab_hole_d = 4.5;
tab_head_d = 8.8;
tab_slot = [9, 19];
tab_out = 7;

cam_w = 25;
cam_h = 24;
cam_holes_from_top = [2, 14.5];
cam_hole_inset = 2;
lens_from_top = 12;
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
ear_y = pod_w / 2 + ear_gap;
axis = [-18, 16];
bolt_d = 3.4;
nut_r = 3.25;
nut_depth = 2.5;
pod_y = box_d / 2;
ribbon_slot = [20, 9, 20];
fan_center = [pi_x + 29, pi_y + 32.5];
fan_hole_spacing = 24;
fan_w = 30;
fan_peg = [3.25, 5, 0.8];
gpio_pin2 = [pi_x + 32.5 - 9.5 * 2.54, pi_y + 52.5 + 1.27];
gpio_slot = [4, 4.2];
label = "WHO DEY";
label_size = 7;
label_t = 1;
label_center = [65, box_d / 2];
orange = "#FB4F14";
black = "#1A1A1A";

module tab() {
    sink = (tab_head_d - tab_hole_d) / 2;
    difference() {
        hull() {
            translate([tab_slot[0] - tab_w / 2, 0, 0]) cube([tab_slot[1] - tab_slot[0] + tab_w, wall, tab_t]);
            for (x = tab_slot) translate([x, -tab_out, 0]) cylinder(d = tab_w, h = tab_t);
        }
        hull() for (x = tab_slot) translate([x, -tab_out, -1]) cylinder(d = tab_hole_d, h = tab_t + 2);
        hull() for (x = tab_slot) translate([x, -tab_out, tab_t - sink]) cylinder(d1 = tab_hole_d, d2 = tab_head_d, h = sink + 0.01);
    }
}

module corner(p) {
    sx = p[0] < 0 ? 1 : -1;
    sy = p[1] < 0 ? 1 : -1;
    translate(p) mirror([sx < 0 ? 1 : 0, 0, 0]) mirror([0, sy < 0 ? 1 : 0, 0]) children();
}

module post_webs(h) {
    hull() {
        cylinder(d = post_d, h = h);
        translate([0, post_out, 0]) cube([post_out + post_web, wall, h]);
    }
    hull() {
        cylinder(d = post_d, h = h);
        translate([post_out, 0, 0]) cube([wall, post_out + post_web, h]);
    }
}

module clip() {
    out = -(clip_gap + clip_t);
    inner = -clip_gap;
    catch = box_h + 0.15;
    rotate([90, 0, 90]) linear_extrude(clip_w) polygon([
        [out, 0], [0, 0], [0, clip_root], [inner, clip_root], [inner, catch],
        [clip_hook, catch], [clip_hook, catch + 0.4], [inner, catch + 0.4 + clip_hook - inner], [out, catch + 0.4 + clip_hook - inner]
    ]);
}

module base() {
    difference() {
        union() {
            cube([box_w, box_d, base_h]);
            for (p = posts) corner(p) post_webs(base_h);
            tab();
            translate([0, box_d, 0]) mirror([0, 1, 0]) tab();
            translate([0, pod_y + ear_y, 0]) ear(true);
            translate([0, pod_y - ear_y, 0]) mirror([0, 1, 0]) ear(false);
            for (x = clips_front) translate([x - clip_w / 2, 0, 0]) clip();
            for (x = clips_back) translate([x - clip_w / 2, box_d, 0]) mirror([0, 1, 0]) clip();
        }
        translate([wall, wall, floor_t]) cube([box_w - 2 * wall, box_d - 2 * wall, base_h]);
        translate([pi_x + 3, -post_d, port_bottom]) cube([57, post_d + wall + 1, board_top + 8.5 - port_bottom]);
        translate([box_w - wall - 1, wall, port_bottom]) cube([wall + 2, box_d - 2 * wall, base_h]);
        translate([-1, pi_y + 20, floor_t]) cube([wall + 2, 16, standoff_h + 1]);
        translate([-1, pod_y - ribbon_slot[0] / 2, ribbon_slot[1]]) cube([wall + 2, ribbon_slot[0], ribbon_slot[2] - ribbon_slot[1]]);
    }
    for (p = posts) translate([p[0], p[1], base_h]) cylinder(d = pin_d, h = lid_t - 0.2);
    for (h = pi_holes) translate([pi_x + h[0], pi_y + h[1], floor_t]) {
        cylinder(d = 6, h = standoff_h);
        cylinder(d = 2.4, h = standoff_h + pi_t + 1.5);
    }
}

module ear(nut) {
    difference() {
        rotate([-90, 0, 0]) linear_extrude(ear_t) hull() {
            translate([0, -axis[1] - 6]) square([wall, axis[1] + 6]);
            translate([axis[0], -axis[1]]) circle(r = 6);
        }
        translate([axis[0], -1, axis[1]]) rotate([-90, 0, 0]) cylinder(d = bolt_d, h = ear_t + 2);
        if (nut) translate([axis[0], ear_t - nut_depth, axis[1]]) rotate([-90, 0, 0]) rotate(30) cylinder(r = nut_r, h = nut_depth + 1, $fn = 6);
    }
}

module lid() {
    difference() {
        union() {
            cube([box_w, box_d, lid_t]);
            for (p = posts) corner(p) hull() {
                cylinder(d = post_d, h = lid_t);
                translate([post_out, post_out, 0]) cube([post_web, post_web, lid_t]);
            }
        }
        for (p = posts) translate([p[0], p[1], -1]) cylinder(d = pin_hole_d, h = lid_t + 2);
        translate([fan_center[0], fan_center[1], -1]) {
            difference() {
                cylinder(d = 28, h = lid_t + 2);
                for (a = [0, 90]) rotate(a) cube([30, 2, lid_t * 3], center = true);
            }
        }
        translate([gpio_pin2[0] - 1.9, gpio_pin2[1] - gpio_slot[1] / 2, -1]) cube([(gpio_slot[0] - 1) * 2.54 + 3.8, gpio_slot[1], lid_t + 2]);
    }
    translate([fan_center[0], fan_center[1], lid_t]) fan_pegs();
}

module fan_pegs() {
    for (x = [-1, 1], y = [-1, 1]) translate([x, y, 0] * fan_hole_spacing / 2) {
        cylinder(d = fan_peg[0], h = fan_peg[1] - fan_peg[2]);
        translate([0, 0, fan_peg[1] - fan_peg[2]]) cylinder(d1 = fan_peg[0], d2 = fan_peg[0] - 2 * fan_peg[2], h = fan_peg[2]);
    }
}

module fan_test() {
    translate([0, 0, lid_t / 2]) cube([fan_w + 4, fan_w + 4, lid_t], center = true);
    translate([0, 0, lid_t]) fan_pegs();
}

module lid_text() {
    translate([label_center[0], label_center[1], lid_t]) rotate(90)
        linear_extrude(label_t) text(label, size = label_size, font = "DejaVu Sans:style=Bold", halign = "center", valign = "center");
}

// The camera looks out of the front (+z) with its ribbon edge toward -y; turn_right swings it toward -x, which is right when looking out from the wall.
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
    color(black) translate([axis[0], pod_y, axis[1]]) rotate([0, tilt, 0]) rotate(90) translate([0, 0, -bore_z]) pod();
}

if (part == "base") base();
if (part == "lid") lid();
if (part == "lid_text") lid_text();
if (part == "fan_test") fan_test();
if (part == "pod") translate([0, 0, pod_d / 2]) rotate([180, 0, 0]) pod();
if (part == "assembly") multmatrix([[0, 1, 0, 0], [0, 0, -1, 0], [-1, 0, 0, 0]]) assembly();
