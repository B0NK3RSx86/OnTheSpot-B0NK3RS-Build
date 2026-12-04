import math, subprocess
CX, CY = 306, 210
def oct_pt(R, deg):
    # point on an octagon (vertices at 22.5 + 45k) at angle deg (screen coords, y down)
    mid = round((deg) / 45.0) * 45.0
    d = R * math.cos(math.radians(22.5)) / math.cos(math.radians(deg - mid))
    return CX + d * math.cos(math.radians(deg)), CY + d * math.sin(math.radians(deg))
def oct_path(R, start, end):
    # from start angle down to end angle through octagon vertices
    pts = [oct_pt(R, start)]
    v = 22.5 + 45 * math.floor((start - 22.5) / 45)
    while v > end:
        if v < start:
            pts.append((CX + R * math.cos(math.radians(v)), CY + R * math.sin(math.radians(v))))
        v -= 45
    pts.append(oct_pt(R, end))
    return "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in pts)
def poly(cx, cy, r, n, rot):
    return " ".join(f"{cx + r*math.cos(math.radians(rot + 360*i/n)):.1f},{cy + r*math.sin(math.radians(rot + 360*i/n)):.1f}" for i in range(n))

TILE = "80,0 432,0 512,80 512,432 432,512 80,512 0,432 0,80"
DEFS = '''<defs>
 <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#101a2e"/><stop offset="1" stop-color="#070b14"/></linearGradient>
 <linearGradient id="blue" gradientUnits="userSpaceOnUse" x1="330" y1="40" x2="170" y2="470"><stop offset="0" stop-color="#a5f3fc"/><stop offset="0.3" stop-color="#38bdf8"/><stop offset="0.65" stop-color="#2563eb"/><stop offset="1" stop-color="#1e3a8a"/></linearGradient>
 <linearGradient id="core" x1="0.2" y1="0" x2="0.8" y2="1"><stop offset="0" stop-color="#a5f3fc"/><stop offset="0.45" stop-color="#3b82f6"/><stop offset="1" stop-color="#1e3a8a"/></linearGradient>
 <linearGradient id="edge" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#38bdf8" stop-opacity=".9"/><stop offset="1" stop-color="#1d4ed8" stop-opacity=".5"/></linearGradient>
</defs>'''
def tile(cut=None):
    t = cut or TILE
    return f'<polygon points="{t}" fill="url(#bg)"/><polygon points="{t}" fill="none" stroke="url(#edge)" stroke-width="10" transform="translate(256 256) scale(.965) translate(-256 -256)"/>'

def variant_a():  # Hex core + octagonal rings
    rings = "".join(f'<path d="{oct_path(R, s, e)}" fill="none" stroke="url(#blue)" stroke-width="24" stroke-linejoin="miter" stroke-linecap="butt"/>'
                    for R, s, e in [(112, 222, 58), (154, 230, 52), (196, 236, 46)])
    hexa = f'<polygon points="{poly(CX, CY, 74, 6, 0)}" fill="url(#core)"/>'
    facet = f'<polygon points="{CX-74},{CY} {CX-37},{CY-64.1} {CX+37},{CY-64.1} {CX},{CY}" fill="#e0f2fe" opacity=".35"/>'
    return tile() + rings + hexa + facet

def variant_b():  # Diamond prism + segmented HUD brackets
    rings = "".join(f'<path d="{oct_path(R, s, e)}" fill="none" stroke="url(#blue)" stroke-width="{w}" stroke-dasharray="{da}" stroke-linejoin="miter"/>'
                    for R, s, e, w, da in [(114, 224, 58, 22, "none"), (156, 231, 52, 22, "52 12"), (198, 237, 46, 22, "24 11")])
    d = 84
    tri = lambda a, b, c, col, op=1: f'<polygon points="{a[0]},{a[1]} {b[0]},{b[1]} {c[0]},{c[1]}" fill="{col}" opacity="{op}"/>'
    T, R_, B, L, C = (CX, CY-d), (CX+d, CY), (CX, CY+d), (CX-d, CY), (CX, CY)
    core = (tri(T, R_, C, "#60a5fa") + tri(R_, B, C, "#2563eb") + tri(B, L, C, "#1e3a8a") + tri(L, T, C, "#bae6fd"))
    return tile() + rings + core

def variant_c():  # Octagon core with ring + circuit traces ending in nodes
    cut = "110,0 512,0 512,402 402,512 0,512 0,110"
    out = tile(cut)
    for R, s, e in [(112, 222, 62), (152, 229, 56), (192, 235, 50)]:
        out += f'<path d="{oct_path(R, s, e)}" fill="none" stroke="url(#blue)" stroke-width="20" stroke-linejoin="miter"/>'
        for ang in (s, e):
            x, y = oct_pt(R, ang)
            out += f'<rect x="{x-15:.1f}" y="{y-15:.1f}" width="30" height="30" fill="#0b1220" stroke="#67e8f9" stroke-width="7"/>'
    out += f'<polygon points="{poly(CX, CY, 78, 8, 22.5)}" fill="url(#core)"/>'
    out += f'<polygon points="{poly(CX, CY, 40, 8, 22.5)}" fill="none" stroke="#bae6fd" stroke-width="8" opacity=".75"/>'
    return out

for name, fn in [("A", variant_a), ("B", variant_b), ("C", variant_c)]:
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">{DEFS}{fn()}</svg>'
    open(f"/home/claude/logo/logo_{name}.svg", "w").write(svg)
    for s in (512, 64, 32, 16):
        subprocess.run(["rsvg-convert", "-w", str(s), "-h", str(s), f"/home/claude/logo/logo_{name}.svg", "-o", f"/home/claude/logo/logo_{name}_{s}.png"], check=True)
print("ok")
