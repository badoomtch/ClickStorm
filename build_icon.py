"""Generate an .ico file for the auto clicker app."""
from PIL import Image, ImageDraw

def make_icon():
    sizes = [16, 32, 48, 64, 128, 256]
    images = []
    for sz in sizes:
        img = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        pad = max(1, sz // 10)
        # Outer circle - Catppuccin lavender
        d.ellipse([pad, pad, sz - pad, sz - pad], fill="#b4befe", outline="#1e1e2e", width=max(1, sz // 20))
        # Mouse cursor
        cx, cy = sz // 2, sz // 2
        s = sz / 64
        pts = [
            (cx - 8*s, cy - 12*s), (cx - 8*s, cy + 6*s),
            (cx - 3*s, cy + 2*s), (cx + 1*s, cy + 10*s),
            (cx + 5*s, cy + 8*s), (cx + 1*s, cy + 0*s),
            (cx + 7*s, cy - 2*s), (cx - 8*s, cy - 12*s),
        ]
        d.polygon(pts, fill="white", outline="#1e1e2e", width=max(1, int(s)))
        # Click burst lines
        for angle_deg in [30, 70, 110, 150]:
            import math
            rad = math.radians(angle_deg)
            lx = cx + 5*s + math.cos(rad) * 8*s
            ly = cy - 8*s + math.sin(rad) * 8*s
            lx2 = cx + 5*s + math.cos(rad) * 13*s
            ly2 = cy - 8*s + math.sin(rad) * 13*s
            d.line([(lx, ly), (lx2, ly2)], fill="#f9e2af", width=max(1, int(s * 1.2)))
        images.append(img)

    images[0].save("icon.ico", format="ICO", sizes=[(s, s) for s in sizes],
                    append_images=images[1:])
    print("icon.ico created")

if __name__ == "__main__":
    make_icon()
