// ============================================================
//  Heart-framed single-name cake topper - reusable template
//  Easiest: ask Claude, or run  python3 tools/make_topper.py "Name"
//  which auto-sizes the name, joins loose i/j dots and checks it.
//  By hand: change NAME and export STL (F6 then Export > STL).
//  Prints PUBLIC FACE DOWN: geometry is mirrored on purpose,
//  so lettering reads backwards in the slicer top view.
//  Do NOT mirror/flip it again in Flashforge.
// ============================================================

NAME       = "Nana";
FONT       = "Lobster";   // clear capital letters; must be installed on your PC

K          = 4.6;    // heart scale: overall heart ~ 32*K wide x 29*K tall (147 x 133 mm)
RIM        = 4.0;    // mm, thickness of the big heart outline
THICK      = 3.2;    // mm, plate thickness

NAME_W     = 106;    // mm, name scaled to this width (shorten for long names)
BASELINE   = -9;     // mm, name baseline height (0 = heart centre line)
BAR_H      = 3.5;    // mm, underline bar joining name to both sides of the heart

SMALL_HEART = 22;    // mm, solid heart sitting in the bottom point (0 = none)

STAKE_X    = 29;     // mm either side of centre
STAKE_W    = 4.0;    // mm
STAKE_BELOW = 55;    // mm, how far stake tips go below the heart's point
POINT_LEN  = 8;      // mm, taper at stake tip
STAKE_TOP  = -34;    // mm, stakes start here inside the heart (fixed, NOT tied to the name)

$fn = 48;

// ---- used by tools/make_topper.py; leave alone when editing by hand ----
BRIDGES    = [];     // [[x, y_bottom, y_top, width], ...] joins loose dots to their letter
PART       = "topper"; // "topper" = finished part, "name" = name only (for measuring)
MIRROR     = true;   // false only for measuring

// ---- heart curve (classic parametric heart), point down ----
function hx(t) = 16 * pow(sin(t), 3);
function hy(t) = 13 * cos(t) - 5 * cos(2 * t) - 2 * cos(3 * t) - cos(4 * t);
module heart_shape(k) {
    polygon([for (t = [0 : 1 : 359]) [k * hx(t), k * hy(t)]]);
}

HEART_BOTTOM = -17 * K;

module name2d() {
    translate([0, BASELINE])
        if (NAME_W > 0)
            resize([NAME_W, 0], auto = true)
                text(NAME, font = FONT, size = 30, halign = "center", valign = "baseline");
        else
            text(NAME, font = FONT, size = 30, halign = "center", valign = "baseline");
}

module bridges2d() {
    for (b = BRIDGES)
        translate([b[0] - b[3] / 2, b[1]]) square([b[3], b[2] - b[1]]);
}

module bar2d() {
    intersection() {
        heart_shape(K);
        translate([-200, BASELINE - BAR_H + 0.8]) square([400, BAR_H]);
    }
}

module small_heart2d() {
    // tip sits into the inner V of the big heart so it is fused to the rim
    s = SMALL_HEART / 32;
    translate([0, HEART_BOTTOM + RIM * 1.6 + 17 * s + 6]) heart_shape(s);
}

module stake2d(x) {
    top = STAKE_TOP;                    // starts inside the heart, gets clipped/fused
    tip = HEART_BOTTOM - STAKE_BELOW;
    translate([x, 0]) {
        translate([-STAKE_W / 2, tip + POINT_LEN]) square([STAKE_W, top - tip - POINT_LEN]);
        polygon([[-STAKE_W / 2, tip + POINT_LEN], [STAKE_W / 2, tip + POINT_LEN], [0, tip]]);
    }
}

module stakes_outside_heart() {
    difference() {
        union() { stake2d(STAKE_X); stake2d(-STAKE_X); }
        offset(r = -RIM / 2) heart_shape(K);   // stakes end halfway into the rim
    }
}

module topper2d() {
    union() {
        difference() { heart_shape(K); offset(r = -RIM) heart_shape(K); }  // big heart outline
        name2d();
        bar2d();
        if (SMALL_HEART > 0) small_heart2d();
        stakes_outside_heart();
        bridges2d();
    }
}

// mirrored for public-face-down printing
if (PART == "name")
    linear_extrude(THICK) name2d();
else if (MIRROR)
    mirror([1, 0, 0]) linear_extrude(THICK) topper2d();
else
    linear_extrude(THICK) topper2d();
