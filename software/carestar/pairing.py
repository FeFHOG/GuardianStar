"""设备端家属绑定码工具：向云端申请一次性绑定码并生成二维码（GS1:<code>）。

设备屏幕入口：首页左上角时间/天气区域长按 3 秒。
命令行用法（在 /maixapp/apps/carestar 下，需已配置 run/alerts.json）：
    python3 pairing.py --png run/pairing.png
    python3 pairing.py --svg run/pairing.svg
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


# ---- 最小 QR Code 编码器：固定 Version 4 / ECC M / Byte 模式（52 字节绑定串） ----
_GF_EXP = [0] * 512
_GF_LOG = [0] * 256


def _gf_init():
    x = 1
    for i in range(255):
        _GF_EXP[i] = x
        _GF_LOG[x] = i
        x <<= 1
        if x & 0x100:
            x ^= 0x11D
    for i in range(255, 512):
        _GF_EXP[i] = _GF_EXP[i - 255]


_gf_init()


def _gf_mul(a, b):
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator(degree):
    g = [1]
    for i in range(degree):
        ng = [0] * (len(g) + 1)
        root = _GF_EXP[i]
        for j, c in enumerate(g):
            ng[j] ^= c
            ng[j + 1] ^= _gf_mul(c, root)
        g = ng
    return g


def _rs_encode(data, degree):
    gen = _rs_generator(degree)
    rem = [0] * degree
    for byte in data:
        factor = byte ^ rem[0]
        rem = rem[1:] + [0]
        for j in range(degree):
            rem[j] ^= _gf_mul(gen[j + 1], factor)
    return rem


def qr_matrix(text):
    """返回 33x33 的布尔矩阵（True=黑），用于 Version 4-M 的 ASCII 文本。"""
    raw = text.encode("ascii")
    if len(raw) > 62:
        raise ValueError("绑定串过长，无法放入 Version 4 二维码")
    # Byte 模式：0100 + 8 位长度 + 数据
    bits = []

    def push(value, width):
        for shift in range(width - 1, -1, -1):
            bits.append((value >> shift) & 1)

    push(0b0100, 4)
    push(len(raw), 8)
    for byte in raw:
        push(byte, 8)
    # 结束符与字节对齐
    push(0, min(4, 64 * 8 - len(bits)))
    while len(bits) % 8:
        bits.append(0)
    codewords = [int("".join(str(b) for b in bits[i:i + 8]), 2) for i in range(0, len(bits), 8)]
    pads = [0xEC, 0x11]
    while len(codewords) < 64:
        codewords.append(pads[(len(codewords) - len(bits) // 8) % 2])
    blocks = [codewords[:32], codewords[32:64]]
    ecc = [_rs_encode(block, 18) for block in blocks]
    stream = []
    for i in range(32):
        stream.extend((blocks[0][i], blocks[1][i]))
    for i in range(18):
        stream.extend((ecc[0][i], ecc[1][i]))

    size = 33
    modules = [[False] * size for _ in range(size)]
    function = [[False] * size for _ in range(size)]

    def set_func(x, y, dark):
        if 0 <= x < size and 0 <= y < size:
            modules[y][x] = bool(dark)
            function[y][x] = True

    def finder(cx, cy):
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                x, y = cx + dx, cy + dy
                if not (0 <= x < size and 0 <= y < size):
                    continue
                dist = max(abs(dx), abs(dy))
                set_func(x, y, dist != 2 and dist != 4)

    finder(3, 3)
    finder(size - 4, 3)
    finder(3, size - 4)
    for i in range(size):
        if not function[6][i]:
            set_func(i, 6, i % 2 == 0)
        if not function[i][6]:
            set_func(6, i, i % 2 == 0)
    # 对齐图形中心 (26, 26)
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            set_func(26 + dx, 26 + dy, max(abs(dx), abs(dy)) != 1)
    # 预留格式信息区
    for i in range(9):
        if i != 6:
            set_func(8, i, False)
            set_func(i, 8, False)
    for i in range(8):
        set_func(size - 1 - i, 8, False)
    for i in range(7):
        set_func(8, size - 1 - i, False)
    set_func(8, size - 8, True)

    # 数据按两列一组蛇形放置
    bit_index = 0
    total_bits = len(stream) * 8
    right = size - 1
    upward = True
    while right >= 1:
        if right == 6:
            right = 5
        rows = range(size - 1, -1, -1) if upward else range(size)
        for y in rows:
            for dx in (0, 1):
                x = right - dx
                if function[y][x] or bit_index >= total_bits:
                    continue
                dark = bool((stream[bit_index >> 3] >> (7 - (bit_index & 7))) & 1)
                # 掩码 0：(行 + 列) % 2 == 0
                modules[y][x] = dark ^ ((x + y) % 2 == 0)
                bit_index += 1
        right -= 2
        upward = not upward

    # 格式信息：ECC M (00) + 掩码 0，BCH(15,5) 后异或 0x5412
    data = 0
    rem = data
    for _ in range(10):
        rem = (rem << 1) ^ ((rem >> 9) * 0x537)
    format_bits = ((data << 10) | rem) ^ 0x5412
    for i in range(15):
        dark = bool((format_bits >> i) & 1)
        if i <= 5:
            modules[i][8] = dark
        elif i == 6:
            modules[7][8] = dark
        elif i == 7:
            modules[8][8] = dark
        elif i == 8:
            modules[8][7] = dark
        else:
            modules[8][14 - i] = dark
        if i < 8:
            modules[8][size - 1 - i] = dark
        else:
            modules[size - 15 + i][8] = dark
    modules[size - 8][8] = True
    return modules


def qr_svg(matrix, border=4):
    size = len(matrix)
    dim = size + border * 2
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" shape-rendering="crispEdges">' % (dim, dim),
             '<rect width="%d" height="%d" fill="#fff"/>' % (dim, dim),
             '<path fill="#000" d="']
    for y, row in enumerate(matrix):
        x = 0
        while x < size:
            if not row[x]:
                x += 1
                continue
            start = x
            while x < size and row[x]:
                x += 1
            parts.append("M%d %dh%dv1h-%dz" % (start + border, y + border, x - start, x - start))
    parts.append('"/></svg>')
    return "".join(parts)


def qr_png(matrix, path, scale=8, border=4):
    from PIL import Image
    size = len(matrix)
    dim = (size + border * 2) * scale
    img = Image.new("1", (dim, dim), 1)
    px = img.load()
    for y, row in enumerate(matrix):
        for x, dark in enumerate(row):
            if dark:
                for dy in range(scale):
                    for dx in range(scale):
                        px[(x + border) * scale + dx, (y + border) * scale + dy] = 0
    img.save(path)


def request_code(config_path):
    config_path = Path(config_path)
    config = json.loads(config_path.read_text(encoding="utf-8-sig"))
    if __package__:
        from .alerts import Alerts
    else:
        from alerts import Alerts
    service = Alerts(config_path.parent, config, lambda _text: None, lambda: None)
    return service.pairing_code()


def main(argv=None):
    parser = argparse.ArgumentParser(description="申请家属端绑定二维码")
    parser.add_argument("--config", default=str(HERE / "run" / "alerts.json"))
    parser.add_argument("--png")
    parser.add_argument("--svg")
    args = parser.parse_args(argv)
    code = request_code(args.config)
    print(code)
    matrix = qr_matrix(code)
    if args.png:
        qr_png(matrix, args.png)
        print("PNG ->", args.png)
    if args.svg:
        Path(args.svg).write_text(qr_svg(matrix), encoding="utf-8")
        print("SVG ->", args.svg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
