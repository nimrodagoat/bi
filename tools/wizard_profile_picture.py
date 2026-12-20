"""The channel profile picture (800x800, YouTube crops it to a circle): the wizard
with his glowing staff in front of circus-tent stripes. python tools/wizard_profile_picture.py"""
import sys, math, cairo
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent.parent))
from shorts.stick.whiteboard import draw_wizard, _star, CRIMSON, CREAM, ROYAL, GOLD
from shorts.stick.gfx import set_color, glow
S = 800
pose, s, gy, out = (sys.argv[1:] + ['cast', '1.7', '1060', 'assets/branding/wizard-profile.png'][len(sys.argv) - 1:])[:4]
s, gy = float(s), float(gy)
surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, S, S)
c = cairo.Context(surf)
cx, cy = S / 2, S / 2
n = 24  # sunburst of tent stripes
for k in range(n):
    a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
    c.move_to(cx, cy); c.arc(cx, cy, S, a0, a1); c.close_path()
    set_color(c, CRIMSON if k % 2 == 0 else CREAM); c.fill()
g = cairo.RadialGradient(cx, cy, 60, cx, cy, S * 0.62)
g.add_color_stop_rgba(0, 1, 0.85, 0.5, 0.55); g.add_color_stop_rgba(0.5, 1, 0.85, 0.5, 0.0)
g.add_color_stop_rgba(1, 0.15, 0.02, 0.02, 0.55)
c.rectangle(0, 0, S, S); c.set_source(g); c.fill()
for k in range(14):  # stars around
    a = 2 * math.pi * k / 14 + 0.2
    _star(c, cx + math.cos(a) * 330, cy + math.sin(a) * 330, 14, GOLD)
draw_wizard(c, cx + 10, gy, s, pose, 0.0, 1, 0.0, spell=(pose == 'cast'), point=0.6)
# blue-and-gold ring at the edge (YouTube crops to a circle)
c.arc(cx, cy, S / 2 - 22, 0, 2 * math.pi); set_color(c, ROYAL); c.set_line_width(44); c.stroke()
c.arc(cx, cy, S / 2 - 46, 0, 2 * math.pi); set_color(c, GOLD); c.set_line_width(8); c.stroke()
for k in range(24):
    a = 2 * math.pi * k / 24
    _star(c, cx + math.cos(a) * (S / 2 - 22), cy + math.sin(a) * (S / 2 - 22), 9, GOLD)
# outside the circle: plain royal blue (hidden by YouTube anyway)
c.rectangle(0, 0, S, S); c.arc_negative(cx, cy, S / 2, 0, -2 * math.pi); c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
set_color(c, ROYAL); c.fill()
surf.write_to_png(out)
