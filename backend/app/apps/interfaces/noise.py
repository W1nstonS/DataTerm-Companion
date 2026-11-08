import io
import random

from PIL import Image, ImageFilter, ImageDraw


def add_noise(data: bytes, mime_type: str | None, deficit: int) -> bytes:
    """
    Добавляет шум в зависимости от дефицита (difficulty - roll).
    Чем больше deficit, тем сильнее порча.
    """
    if mime_type and mime_type.startswith("text/"):
        return _noise_text(data, deficit)
    if mime_type and mime_type.startswith("image/"):
        return _noise_image(data, deficit)
    return data


def _noise_text(data: bytes, deficit: int) -> bytes:
    text = data.decode("utf-8", errors="ignore")
    if not text:
        return data

    import re

    raw_s = min(deficit / 15.0, 1.0)
    strength = raw_s ** 0.75

    noise_chars = "!@#$%^&*()_+{}[]|\\:;\"'<>,.?/~`"

    ZALGO_UP = [
        "\u0300", "\u0301", "\u0302", "\u0303", "\u0304", "\u0305",
        "\u0306", "\u0307", "\u0308", "\u0309", "\u030A", "\u030B",
        "\u030C", "\u030D", "\u030E", "\u030F", "\u0310", "\u0311",
        "\u0312", "\u0313", "\u0314", "\u0315", "\u031A", "\u031B",
        "\u033D", "\u0342", "\u0343", "\u0344", "\u0346", "\u034A",
    ]
    ZALGO_DOWN = [
        "\u0316", "\u0317", "\u0318", "\u0319", "\u031C", "\u031D",
        "\u031E", "\u031F", "\u0320", "\u0321", "\u0322", "\u0323",
        "\u0324", "\u0325", "\u0326", "\u0327", "\u0328", "\u0329",
        "\u032A", "\u032B", "\u032C", "\u032D", "\u032E", "\u032F",
        "\u0330", "\u0331", "\u0332", "\u0333", "\u0339", "\u033A",
    ]
    ZALGO_MID = [
        "\u0334", "\u0335", "\u0336", "\u0337", "\u0338",
    ]

    def zalgo_word(word: str, level: int) -> str:
        """Накладывает level комбинирующих знаков на каждую букву."""
        if level <= 0:
            return word
        out = []
        for ch in word:
            out.append(ch)
            if level <= 1:
                n_up = 1 if random.random() < 0.6 else 0
                n_down = 1 if random.random() < 0.4 else 0
                n_mid = 0
            else:
                n_up = random.randint(0, level)
                n_down = random.randint(0, level)
                n_mid = random.randint(0, max(0, level // 2))
            for _ in range(n_up):
                out.append(random.choice(ZALGO_UP))
            for _ in range(n_down):
                out.append(random.choice(ZALGO_DOWN))
            for _ in range(n_mid):
                out.append(random.choice(ZALGO_MID))
        return "".join(out)

    tokens = re.split(r"(\s+)", text)

    word_ratio = min(0.02 + 0.45 * (strength ** 0.7), 0.50)

    if strength <= 0.05:
        zalgo_level = 0
    elif strength < 0.25:
        zalgo_level = 1 if random.random() < 0.5 else 0
    else:
        zalgo_level = max(1, int(1 + 3 * strength))

    out = []
    for i, tok in enumerate(tokens):
        if i % 2 == 1 or not tok:
            out.append(tok)
            continue
        if zalgo_level > 0 and random.random() < word_ratio:
            out.append(zalgo_word(tok, zalgo_level))
            continue

        if random.random() >= word_ratio:
            out.append(tok)
            continue
        chars = list(tok)
        keep_edges = random.random() < 0.25
        per_char = min(0.55 + 0.45 * strength, 1.0)

        for j in range(len(chars)):
            if keep_edges and (j == 0 or j == len(chars) - 1):
                continue
            if random.random() < per_char:
                chars[j] = random.choice(noise_chars)

        if strength > 0.4 and random.random() < 0.5 * strength:
            extra = "".join(
                random.choice(noise_chars)
                for _ in range(random.randint(2, 6))
            )
            chars.append(extra)

        if strength > 0.6 and len(chars) <= 5 and random.random() < 0.3 * strength:
            chars = [random.choice(noise_chars) for _ in range(len(chars))]

        out.append("".join(chars))

    return "".join(out).encode("utf-8")

def _noise_image(data: bytes, deficit: int) -> bytes:
    img = Image.open(io.BytesIO(data)).convert("RGB")
    w, h = img.size
    raw = max(0.0, min(deficit / 15.0, 1.0))
    t_full = raw ** 0.55
    hi_damp = 1.0
    if deficit > 10:
        hi_damp = 1.0 - 0.5 * (deficit - 10) / 5.0

    t = t_full * hi_damp

    if raw == 0.0:
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()

    ca_frac = 0.015 + 0.015 * t
    shift = max(2, int(w * ca_frac))
    r, g, b = img.split()
    r = _shift_channel(r, shift, 0)
    b = _shift_channel(b, -shift, 0)
    img = Image.merge("RGB", (r, g, b))

    if t_full > 0.03:
        img = _line_glitch(img, t_full)

    if t > 0.08:
        block = 8
        ratio = 0.02 + (t - 0.08) * 0.58
        px = img.load()
        for by in range(0, h, block):
            for bx in range(0, w, block):
                if random.random() >= ratio:
                    continue
                n = 0
                sr = sg = sb = 0
                for y in range(by, min(by + block, h)):
                    for x in range(bx, min(bx + block, w)):
                        pr, pg, pb = px[x, y]
                        sr += pr; sg += pg; sb += pb; n += 1
                if n == 0:
                    continue
                cr, cg, cb = sr // n, sg // n, sb // n
                for y in range(by, min(by + block, h)):
                    for x in range(bx, min(bx + block, w)):
                        px[x, y] = (cr, cg, cb)

    if t_full > 0.03:
        ratio = 0.001 + 0.03 * t_full
        px = img.load()
        for _ in range(int(w * h * ratio)):
            x = random.randrange(w)
            y = random.randrange(h)
            px[x, y] = (255, 255, 255) if random.random() < 0.5 else (0, 0, 0)

    if t_full > 0.2:
        amount = int(60 * (t_full - 0.2) / 0.8)
        img = _hue_shift(img, amount)

    img = img.filter(ImageFilter.GaussianBlur(radius=0.8 + 1.2 * t_full))
    
    if t_full > 0.03:
        grain = int(18 * t_full)
        ratio = 0.15 + 0.55 * t_full
        px = img.load()
        for _ in range(int(w * h * ratio)):
            x = random.randrange(w)
            y = random.randrange(h)
            r, g, b = px[x, y]
            d = random.randint(-grain, grain)
            px[x, y] = (
                max(0, min(255, r + d)),
                max(0, min(255, g + d)),
                max(0, min(255, b + d)),
            )
    if t_full > 0.03:
        shadow_strength = 0.55 * t_full
        threshold = 170
        px = img.load()
        for y in range(h):
            for x in range(w):
                r, g, b = px[x, y]
                lum = (r * 299 + g * 587 + b * 114) // 1000
                if lum < threshold:
                    k = lum / threshold
                    factor = 1.0 - shadow_strength * (1.0 - k)
                    if factor < 0.0:
                        factor = 0.0
                    px[x, y] = (
                        int(r * factor),
                        int(g * factor),
                        int(b * factor),
                    )
    if 0 < deficit <= 15:
        px = img.load()
        local = deficit / 8.0
        n_defects = int((2500 + 27500 * local) * hi_damp)
        stuck_colors = [
            (255, 0, 0), (0, 255, 0), (0, 0, 255),
            (255, 255, 255), (255, 255, 0),
            (0, 255, 255), (255, 0, 255),
        ]
        for _ in range(n_defects):
            cx = random.randrange(w)
            cy = random.randrange(h)
            color = random.choice(stuck_colors)
            cluster_size = random.choice([1, 1, 2, 2, 3, 4])
            placed = set()
            for _ in range(cluster_size):
                x = min(w - 1, max(0, cx + random.randint(-1, 1)))
                y = min(h - 1, max(0, cy + random.randint(-1, 1)))
                if (x, y) in placed:
                    continue
                placed.add((x, y))
                px[x, y] = color

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _line_glitch(img: Image.Image, t: float) -> Image.Image:
    """
    Сдвиг горизонтальных полос.
    t=0..1 -> количество полос ~ от 3 до ~25, ширина от 1px до ~8% высоты,
    сдвиг от ~1% до ~12% ширины.
    """
    w, h = img.size
    out = img.copy()

    n_strips = int(3 + 22 * t)
    max_dx = int(w * (0.01 + 0.11 * t))
    if max_dx < 1:
        return out

    for _ in range(n_strips):
        strip_h = max(1, int(random.triangular(1, max(2, int(h * 0.08 * t + 2)), 3)))
        y0 = random.randrange(0, max(1, h - strip_h))

        dx = random.randint(-max_dx, max_dx)
        if dx == 0:
            dx = random.choice([-1, 1]) * random.randint(1, max_dx)

        strip = img.crop((0, y0, w, y0 + strip_h))
        strip = _shift_channel_rgb(strip, dx)
        out.paste(strip, (0, y0))

    n_clusters = int(1 + 4 * t)
    for _ in range(n_clusters):
        cy = random.randrange(0, h)
        cluster_h = max(2, int(h * (0.005 + 0.03 * t)))
        dx = random.randint(-max_dx, max_dx)
        y0 = max(0, cy - cluster_h // 2)
        y1 = min(h, y0 + cluster_h)
        if y1 <= y0:
            continue
        strip = img.crop((0, y0, w, y1))
        strip = _shift_channel_rgb(strip, dx)
        out.paste(strip, (0, y0))

    return out


def _shift_channel_rgb(img: Image.Image, dx: int) -> Image.Image:
    """Сдвиг RGB-изображения по X с заворотом (wrap), чтобы без чёрных полос."""
    w, h = img.size
    if dx == 0:
        return img
    out = Image.new("RGB", (w, h))
    dx = dx % w
    out.paste(img.crop((w - dx, 0, w, h)), (0, 0))
    out.paste(img.crop((0, 0, w - dx, h)), (dx, 0))
    return out


def _shift_channel(channel: Image.Image, dx: int, fill: int = 0) -> Image.Image:
    """Сдвигает одноканальное изображение по X на dx пикселей."""
    w, h = channel.size
    out = Image.new("L", (w, h), fill)
    out.paste(channel, (dx, 0))
    return out


def _hue_shift(img: Image.Image, degrees: int) -> Image.Image:
    """Сдвиг оттенка через HSV."""
    import colorsys
    px = img.load()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            hh, ss, vv = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            hh = (hh + degrees / 360.0) % 1.0
            r, g, b = colorsys.hsv_to_rgb(hh, ss, vv)
            px[x, y] = (int(r * 255), int(g * 255), int(b * 255))
    return img