"""
Generate a professional OpenNotebook AI application icon (.ico and .png).
NotebookLM / Document intelligence style icon.
"""
from PIL import Image, ImageDraw
from pathlib import Path

def generate_icon():
    sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
    images = []

    for w, h in sizes:
        # Create RGBA image
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Rounded rectangle background (Google Blue / Notebook Blue)
        padding = max(1, w // 16)
        r = w // 4
        # Gradient effect or solid deep blue
        bg_color = (26, 115, 232, 255) # #1a73e8
        draw.rounded_rectangle([padding, padding, w - padding, h - padding], radius=r, fill=bg_color)

        # Inner notebook pages (white)
        inner_pad_x = w // 4
        inner_pad_y = h // 5
        draw.rounded_rectangle(
            [inner_pad_x, inner_pad_y, w - inner_pad_x, h - inner_pad_y],
            radius=r // 2,
            fill=(255, 255, 255, 255)
        )

        # Notebook spine lines
        line_pad = w // 3
        line_color = (26, 115, 232, 220)
        line_w = max(1, w // 24)
        for i, y_pct in enumerate([0.38, 0.50, 0.62]):
            y = int(h * y_pct)
            x_end = int(w * (0.68 if i != 2 else 0.55))
            draw.line([(line_pad, y), (x_end, y)], fill=line_color, width=line_w)

        # AI sparkle dot (top right)
        dot_r = max(2, w // 12)
        dot_cx = int(w * 0.78)
        dot_cy = int(h * 0.22)
        draw.ellipse([dot_cx - dot_r, dot_cy - dot_r, dot_cx + dot_r, dot_cy + dot_r], fill=(251, 188, 4, 255)) # Google yellow sparkle

        images.append(img)

    # Save .ico with multi-resolution
    root = Path(r"D:\ocrllm")
    ico_dest = root / "app_icon.ico"
    images[0].save(ico_dest, format="ICO", sizes=sizes)
    print("Saved", ico_dest)

    # Save to src-tauri/icons if dir exists
    icons_dir = root / "frontend" / "src-tauri" / "icons"
    icons_dir.mkdir(parents=True, exist_ok=True)
    images[0].save(icons_dir / "icon.ico", format="ICO", sizes=sizes)
    images[0].save(icons_dir / "icon.png", format="PNG")
    print("Saved to", icons_dir)

if __name__ == "__main__":
    generate_icon()
