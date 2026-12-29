#!/usr/bin/env python3
"""
3Dキャラクター資料 画像ピクセル揃え＆シート合成ユーティリティ
主な機能:
  1. align    : 単体立ち絵を純白背景化し 832x1248 (頭頂y=32〜足底y=1202) にピクセル揃え
  2. master   : 4面×2段マスター設定シート（水平ガイドライン付き）を合成
  3. scale    : 基準身長cmスケール目盛り付き4面×2段シートを合成
  4. strip5   : 0°/45°/90°/135°/180° の半回転5面図を合成
  5. overhead : 頭頂・斜め上45°（2アングル）画像を純白背景化＋ラベル付きPNGに整形
"""
import argparse
import os
import io
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps


def get_font(size: int):
    for p in [
        os.getenv("CHAR_FONT",""),
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc",
        r"C:\Windows\Fonts\meiryo.ttc",
        r"C:\Windows\Fonts\YuGothM.ttc",
        r"C:\Windows\Fonts\msgothic.ttc",
    ]:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def read_image(src):
    with Image.open(src) as raw:
        rgba = ImageOps.exif_transpose(raw).convert("RGBA")
        rgb = Image.new("RGB", rgba.size, "white")
        rgb.paste(rgba, mask=rgba.getchannel("A"))
    if not np.any(np.asarray(rgb) < 245):
        raise ValueError(f"前景なし {src}")
    return rgb


def save_new(image, dst):
    out = Path(dst)
    if out.suffix.lower() != ".png":
        raise ValueError("出力には新しい .png ファイル名を指定してください")
    out.parent.mkdir(parents=True, exist_ok=True)
    data = io.BytesIO()
    image.save(data, format="PNG")
    with out.open("xb") as stream:
        stream.write(data.getbuffer())


def clean_white_bg(im, threshold=246):
    arr = np.array(im.convert("RGB"))
    arr[arr.min(axis=2) > threshold] = 255
    return Image.fromarray(arr)


def bounds(im):
    # 5×5の近傍で単独の圧縮ノイズを除く。輪郭そのものを収縮させない。
    fg = np.asarray(im).min(axis=2) < 245
    padded = np.pad(fg, 2)
    counts = np.zeros(fg.shape, dtype=np.uint8)
    for y in range(5):
        for x in range(5):
            counts += padded[y:y+im.height, x:x+im.width]
    yy, xx = np.where(fg & (counts >= 5))
    if not len(yy):
        raise ValueError("前景が小さすぎます")
    return int(xx.min()), int(yy.min()), int(xx.max()), int(yy.max())


def align_single(src, dst, canvas_w=832, canvas_h=1248, y_top=32, y_bottom=1202,
                 src_top=None, src_bottom=None):
    im = read_image(src)
    x0, top, x1, bottom = bounds(im)
    if (src_top is None) != (src_bottom is None):
        raise ValueError("--src-top と --src-bottom は両方指定してください")
    if src_top is None:
        src_top, src_bottom = top, bottom
    if not (0 <= src_top < src_bottom < im.height and 0 <= y_top < y_bottom < canvas_h):
        raise ValueError("上下の座標または間隔が不正です")
    ratio = (y_bottom - y_top) / (src_bottom - src_top)
    py = round(y_top + (top - src_top) * ratio)
    end = round(y_top + (bottom - src_top) * ratio)
    width = max(1, round((x1 - x0 + 1) * ratio))
    if width > canvas_w or py < 0 or end >= canvas_h:
        raise ValueError(f"切れを防ぐため停止。必要幅 {width}px、配置 y={py}〜{end}。全方向共通で --y-top と --y-bottom を調整してください")
    crop = clean_white_bg(im.crop((x0, top, x1 + 1, bottom + 1)))
    canvas = Image.new("RGB", (canvas_w, canvas_h), "white")
    canvas.paste(crop.resize((width, end - py + 1), Image.Resampling.LANCZOS),
                 ((canvas_w - width) // 2, py))
    save_new(canvas, dst)
    print(f"[OK] {dst} 基準 {src_top}..{src_bottom} → {y_top}..{y_bottom} / 倍率 {ratio:.5f}")
    return ratio


def compose_master(dir1: str, dir2: str, out_path: str, title: str, row1_label: str, row2_label: str, with_scale_cm: int = 0, y_top=32, y_bottom=1202):
    names = ["正面.png", "右側面.png", "左側面.png", "背面.png"]
    col_labels = ["正面 (Front)", "右側面 (Right)", "左側面 (Left)", "背面 (Back)"]
    w, h = 832, 1248
    gap_x = 32
    left_m = 120 if with_scale_cm > 0 else 64
    right_m = 120 if with_scale_cm > 0 else 64
    top_m = 176
    mid_gap = 120
    bot_m = 60

    sw = left_m + 4 * w + 3 * gap_x + right_m
    if not 0 <= y_top < y_bottom < h:
        raise ValueError("ガイド座標が不正です")
    sh = top_m + h + (mid_gap + h if dir2 else 0) + bot_m
    canvas = Image.new("RGB", (sw, sh), (255, 255, 255))
    draw = ImageDraw.Draw(canvas)
    f_title = get_font(38)
    f_sub = get_font(26)
    f_sm = get_font(20)

    draw.text((left_m, 26), title, fill=(32, 42, 60), font=f_title)

    rows = [
        (dir1, row1_label, top_m),
        (dir2, row2_label, top_m + h + mid_gap),
    ]
    if not dir2:
        rows.pop()
    missing = [str(Path(d)/n) for d, _, _ in rows for n in names if not (Path(d)/n).is_file()]
    if missing:
        raise FileNotFoundError("必須画像不足 " + ", ".join(missing))
    for d, r_lbl, ry in rows:
        draw.text((left_m, ry - 48), r_lbl, fill=(45, 85, 115), font=f_sub)
        for ci, (fn, cl) in enumerate(zip(names, col_labels)):
            p = Path(d) / fn
            im = read_image(p)
            if im.size != (w,h):
                raise ValueError(f"{p} は {im.size}。先に832×1248に整列してください")
            x = left_m + ci * (w + gap_x)
            canvas.paste(im, (x, ry))
            if ry == top_m:
                bb = draw.textbbox((0, 0), cl, font=f_sm)
                draw.text((x + (w - (bb[2] - bb[0])) // 2, ry - 82), cl, fill=(90, 105, 125), font=f_sm)

        # 水平ガイドライン（頭頂 y=32・足底 y=1202・等分ライン）
        y_head = ry + y_top
        y_foot = ry + y_bottom
        if with_scale_cm > 0:
            for cm in [*range(0, with_scale_cm, 10), with_scale_cm]:
                ratio = 1.0 - (cm / with_scale_cm)
                yy = int(round(y_head + ratio * (y_foot - y_head)))
                color = (180, 215, 228) if cm % 50 == 0 else (232, 238, 245)
                draw.line([(left_m - 12, yy), (sw - right_m + 12, yy)], fill=color, width=2 if cm % 50 == 0 else 1)
                if cm == with_scale_cm or (cm % 20 == 0 and (cm == 0 or yy - y_head > 27)):
                    lbl = f"{cm}cm"
                    draw.text((22, yy - 12), lbl, fill=(70, 95, 115), font=f_sm)
                    draw.text((sw - right_m + 18, yy - 12), lbl, fill=(70, 95, 115), font=f_sm)
        else:
            for gy in [y_head, ry + 320, ry + 615, y_foot]:
                draw.line([(left_m, gy), (sw - right_m, gy)], fill=(220, 232, 242), width=1)

    save_new(canvas, out_path)
    print(f"[OK] composed -> {out_path} ({canvas.size[0]}x{canvas.size[1]})")


def compose_strip5(images: list[str], out_path: str, title: str, crop_center=False):
    if len(images) != 5:
        raise ValueError("strip5 には5枚の画像（0°, 45°, 90°, 135°, 180°）を指定してください")
    labels = ["0° 正面", "45° 左前斜め（左腕なし）", "90° 左側面（左腕なし）", "135° 左後斜め（左腕なし）", "180° 背面"]
    pw, ph = 716, 1020
    gap, margin, header = 18, 26, 96
    sw = margin * 2 + 5 * pw + 4 * gap
    sh = header + ph + 22
    strip = Image.new("RGB", (sw, sh), (255, 255, 255))
    draw = ImageDraw.Draw(strip)
    draw.text((margin, 14), title, fill=(45, 55, 72), font=get_font(32))
    f_lbl = get_font(22)
    for i, (lbl, path) in enumerate(zip(labels, images)):
        im = read_image(path)
        cx = im.width // 2
        if crop_center:
            if im.width < pw or im.height < 210 + ph:
                raise ValueError("中央切り出しには716×1230以上が必要です")
            crop = im.crop((cx-pw//2, 210, cx+pw//2, 210+ph))
        else:
            crop = ImageOps.contain(im,(pw,ph),Image.Resampling.LANCZOS)
        x = margin + i * (pw + gap)
        strip.paste(crop, (x+(pw-crop.width)//2, header+(ph-crop.height)//2))
        bb = draw.textbbox((0, 0), lbl, font=f_lbl)
        draw.text((x + (pw - (bb[2] - bb[0])) // 2, 60), lbl, fill=(75, 95, 115), font=f_lbl)
    save_new(strip, out_path)
    print(f"[OK] strip5 -> {out_path} ({strip.size[0]}x{strip.size[1]})")


def format_overhead(src: str, dst: str, title: str):
    im = clean_white_bg(read_image(src))
    w, h = im.size
    header = 88
    canvas = Image.new("RGB", (w, h + header), (255, 255, 255))
    canvas.paste(im, (0, header))
    draw = ImageDraw.Draw(canvas)
    draw.text((28, 12), title, fill=(45, 55, 72), font=get_font(28))
    f_lbl = get_font(22)
    l_lbl, r_lbl = "真上 90°（トップダウン）", "斜め上 45°（ハイアングル）"
    bb1 = draw.textbbox((0, 0), l_lbl, font=f_lbl)
    bb2 = draw.textbbox((0, 0), r_lbl, font=f_lbl)
    draw.text((int(w * 0.27) - (bb1[2] - bb1[0]) // 2, 54), l_lbl, fill=(75, 95, 115), font=f_lbl)
    draw.text((int(w * 0.72) - (bb2[2] - bb2[0]) // 2, 54), r_lbl, fill=(75, 95, 115), font=f_lbl)
    save_new(canvas, dst)
    print(f"[OK] overhead -> {dst} ({canvas.size[0]}x{canvas.size[1]})")


def main():
    parser = argparse.ArgumentParser(description="3Dキャラクター資料 画像ピクセル揃え＆合成ツール")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_align = sub.add_parser("align", help="単体立ち絵を832x1248にピクセル揃え")
    p_align.add_argument("--src", required=True)
    p_align.add_argument("--dst", required=True)
    p_align.add_argument("--y-top", type=int, default=32)
    p_align.add_argument("--y-bottom", type=int, default=1202)

    p_align.add_argument("--src-top", type=int)
    p_align.add_argument("--src-bottom", type=int)
    p_master = sub.add_parser("master", help="4面×2段マスター設定シート合成")
    p_master.add_argument("--dir1", required=True)
    p_master.add_argument("--dir2", help="外装を省略するときは指定しない")
    p_master.add_argument("--out", required=True)
    p_master.add_argument("--title", default="キャラクター 4面×2段 マスター設定シート")
    p_master.add_argument("--row1", default="上段：ベース衣装")
    p_master.add_argument("--row2", default="下段：外装着用")

    p_scale = sub.add_parser("scale", help="基準身長スケール図（4面×2段）合成")
    p_scale.add_argument("--dir1", required=True)
    p_scale.add_argument("--dir2", help="外装を省略するときは指定しない")
    p_scale.add_argument("--out", required=True)
    p_scale.add_argument("--height", type=int, default=160)
    p_scale.add_argument("--title", default="キャラクター 基準身長スケール図")
    p_scale.add_argument("--row1", default="上段：ベース衣装")
    p_scale.add_argument("--row2", default="下段：外装着用")

    p_s5 = sub.add_parser("strip5", help="0/45/90/135/180° 半回転5面図合成")
    p_s5.add_argument("--images", nargs=5, required=True)
    p_s5.add_argument("--out", required=True)
    p_s5.add_argument("--title", default="脇〜太もも横 構造確認（45°刻み半回転・左腕なし・首なし）")

    p_ov = sub.add_parser("overhead", help="頭頂・斜め上45° 2アングルシート整形")
    p_ov.add_argument("--src", required=True)
    p_ov.add_argument("--dst", required=True)
    p_ov.add_argument("--title", required=True)

    p_s5.add_argument("--crop-center", action="store_true", help="旧版と同じ中央切り出しを明示指定")
    for subparser in (p_master, p_scale):
        subparser.add_argument("--y-top",type=int,default=32)
        subparser.add_argument("--y-bottom",type=int,default=1202)
    args = parser.parse_args()
    if args.cmd=="scale" and args.height <= 0:
        parser.error("身長は正の数を指定してください")
    if args.cmd == "align":
        align_single(args.src, args.dst, y_top=args.y_top, y_bottom=args.y_bottom, src_top=args.src_top, src_bottom=args.src_bottom)
    elif args.cmd == "master":
        compose_master(args.dir1, args.dir2, args.out, args.title, args.row1, args.row2, y_top=args.y_top, y_bottom=args.y_bottom, with_scale_cm=0)
    elif args.cmd == "scale":
        compose_master(args.dir1, args.dir2, args.out, args.title, args.row1, args.row2, y_top=args.y_top, y_bottom=args.y_bottom, with_scale_cm=args.height)
    elif args.cmd == "strip5":
        compose_strip5(args.images, args.out, args.title, args.crop_center)
    elif args.cmd == "overhead":
        format_overhead(args.src, args.dst, args.title)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        raise SystemExit(f"処理中止 {error}")
