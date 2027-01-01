"""オフラインで閲覧できる資料一覧。順序や採否は呼び出し元が決定する。"""
import re
from html import escape
from itertools import groupby
from pathlib import PurePosixPath
from urllib.parse import quote

_PENDING = ('未作成', '確認待ち', '要再確認')


def _text(value):
    return escape(str(value if value is not None else ""), quote=True)


def _card(item):
    status = item.get("status")
    if status in _PENDING:
        # 状態を優先し、以前の案のパスが渡されても出力しない。
        title = _text(item.get("title") or "資料")
        origin = _text(item.get("origin"))
        return (f'<article class="placeholder"><div class="state">{_text(status)}</div>'
                f'<div class="label">{title}<small>{origin}</small></div></article>')
    raw = item["path"]
    if (not raw or any(c in raw for c in "\\:\0") or
            any(part in ("", ".", "..") for part in raw.split("/"))):
        raise ValueError(f"資料パスを確認してください {raw!r}")
    path = PurePosixPath(raw)
    ext = path.suffix.lower()
    url = quote(raw, safe="/")
    title = _text(item.get("title") or path.stem)
    origin = _text(item.get("origin"))
    link = f'<a href="{url}" target="_blank" rel="noopener noreferrer">'
    if ext in {".png", ".jpg", ".jpeg", ".webp"}:
        media = (f'<a class="preview" href="{url}" aria-label="拡大　{title}">'
                 f'<img loading="lazy" decoding="async" src="{url}" alt="{title}"></a>')
    elif ext in {".mp4", ".webm"}:
        media = f'<video preload="metadata" playsinline controls loop muted src="{url}" aria-label="{title}"></video>'
    elif ext in {".md", ".csv", ".json", ".txt", ".pdf"}:
        media = f'<span class="type">{ext[1:].upper()}</span>'
    else:
        raise ValueError(f"一覧で扱えない形式です {raw!r}")
    return (f'<article>{media}<div class="label">{link}{title} ↗</a>'
            f'<small>{origin}</small></div></article>')


def _palette(colors):
    cells = []
    for label, entry in colors.items():
        if isinstance(entry, dict):
            code, finish = entry.get("hex"), entry.get("質感", "")
        else:
            code, finish = entry, ""
        code = str(code or "").strip()
        valid = bool(re.fullmatch(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?", code))
        chip = code if valid else "transparent"
        action = f'data-hex="{code}"' if valid else 'disabled'
        cells.append(f'<button class="swatch" {action}><i style="background:{chip}"></i>'
                     f'<span>{_text(label)}<code>{_text(code) if valid else "未設定"}</code>'
                     f'<small>{_text(finish)}</small></span></button>')
    return ('<section id="colors"><h2>カラーパレット</h2>'
            '<p role="status" id="message">色を選ぶとカラーコードをコピーできます。</p>'
            '<div class="grid palette">' + "".join(cells) + '</div></section>')


def render(spec, items):
    """Return standalone HTML for a page at the root of the supplied relative paths."""
    priority = _text(spec.get("原画の優先順位"))
    notice = f'<p><strong>3Dモデル制作時の原画の優先順位</strong><br>{priority}</p>' if priority else ''
    name = _text(spec.get("キャラクター") or "キャラクター")
    items = list(items)
    meta = []
    for status in _PENDING:
        count = sum(it.get('status') == status for it in items)
        if count:
            meta.append(f'<span class="pending">{_text(status)} {count}件</span>')
    for key, prefix, suffix in (("版", "版　", ""), ("基準身長_cm", "基準身長　", " cm"),
                                ("頭身目安", "頭身目安　", "")):
        value = spec.get(key)
        if value not in (None, "", "—"):
            meta.append(f'<span>{prefix}{_text(value)}{suffix}</span>')
    nav, sections = [], []
    for i, (section, group) in enumerate(groupby(items, key=lambda it: it["section"]), 1):
        label = _text(section)
        cards = [_card(it) for it in group]
        nav.append(f'<a href="#s{i}">{label}</a>')
        sections.append(
            f'<section id="s{i}"><h2>{label} <em>{len(cards)}点</em></h2>'
            '<div class="grid">' + "".join(cards) + '</div></section>')
    colors = spec.get("カラーパレット")
    if colors:
        nav.append('<a href="#colors">カラーパレット</a>')
        sections.append(_palette(colors))
    if not items:
        sections.insert(0, '<p>掲載する資料はまだありません。</p>')
    return ('<!doctype html><html lang="ja"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{name} ｜ 制作資料一覧</title><style>{_STYLE}</style></head>'
            f'<body id="top"><header>キャラクター設定資料　 /　 {len(items)}点'
            f'<h1>{name}</h1><div class="meta">{"".join(meta)}</div>{notice}</header>'
            f'<nav aria-label="目次">{"".join(nav)}</nav><main>{"".join(sections)}</main>'
            '<footer>画像を選ぶと拡大します。資料名から元のファイルを開けます。'
            '　<a href="#top">先頭に戻る ↑</a></footer>'
            '<dialog aria-label="拡大表示"><img alt=""><div class="controls">'
            '<button id="prev">← 前</button><span id="caption"></span>'
            '<button id="next">次 →</button><button id="close">閉じる</button></div>'
            f'</dialog><script>{_SCRIPT}</script></body></html>')


_STYLE = """
*{box-sizing:border-box}
body{margin:auto;max-width:1420px;padding:clamp(14px,4vw,48px);background:#f2f6f8;color:#183549;font:16px/1.65 "Yu Gothic UI",Meiryo,sans-serif;overflow-wrap:anywhere}
header{border-top:5px solid #19736c;padding:22px 0;color:#146860;font-weight:600}
h1{font-size:clamp(24px,4vw,42px);line-height:1.3;margin:.4em 0;color:#153244}
nav,.meta,.controls{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.meta span{font-weight:400;background:#e0eeed;padding:3px 10px;border-radius:6px}
.meta .pending{background:#e3e7ea;color:#424f59}
a{color:#10615d;text-underline-offset:4px}
nav{border-block:1px solid #c3d3dc;padding:14px 0}
nav a{padding:3px 8px;text-decoration:none;font-weight:600}
a:hover,button:hover:not(:disabled){color:#993b14;text-decoration:underline}
section{margin:36px 0;scroll-margin-top:14px}
h2{font-size:clamp(19px,2.5vw,24px);margin:0 0 14px}
em,small{font-weight:400;color:#526a78;font-style:normal;font-size:14px}
small{display:block}
.grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;align-items:start}
article,.swatch{background:white;border:1px solid #d2dee3;border-radius:14px;overflow:hidden}
article:only-child{grid-column:1/-1;width:100%}
.placeholder{background:#f7f8f9;border:1px dashed #909da5;color:#44525b}
.placeholder .state{display:grid;place-items:center;background:#e5e9ec;height:clamp(200px,23vw,365px);font-weight:600;letter-spacing:.08em}
.placeholder:only-child .state{height:96px}
.placeholder .label{border-color:#d3d9de}
@media(max-width:530px){.placeholder .state{height:90px}}
.preview{display:block;cursor:zoom-in}
.preview:focus-visible{outline-offset:-4px}
.preview img,video{display:block;width:100%;height:clamp(200px,23vw,365px);object-fit:contain}
article:only-child img,article:only-child video{height:auto;max-height:72vh}
video{background:#101f2d}
.label{padding:12px 15px;border-top:1px solid #e7eef0;font-weight:600}
.type{display:inline-block;color:#486877;letter-spacing:.08em;margin:12px 15px}
button{cursor:pointer;border:1px solid #ccdbdf;background:white;border-radius:9px;color:#183549;padding:7px 12px;font:inherit}
.palette{grid-template-columns:repeat(auto-fill,minmax(min(100%,224px),1fr))}
.swatch{display:flex;align-items:center;gap:12px;text-align:left;width:100%;padding:12px}
.swatch span{min-width:0}
.swatch:disabled{cursor:default}
i{border:1px solid #0002;flex:0 0 48px;height:62px;border-radius:9px}
code{display:block;font-size:14px}
dialog{background:#102636;color:white;border:0;border-radius:14px;padding:10px;width:min(96vw,1400px);max-width:98vw}
dialog::backdrop{background:#081624db}
dialog img{display:block;width:100%;height:76vh;object-fit:contain}
.controls{padding-top:10px}
#caption{flex:1;min-width:80px;text-align:center}
footer{border-top:1px solid #c3d3dc;padding-top:20px}
@media(max-width:950px){.grid:not(.palette){grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:530px){.grid:not(.palette){grid-template-columns:1fr}.preview img,video{height:auto;max-height:65vh}.controls button{font-size:14px;padding:6px}dialog img{height:64vh}}
"""

_SCRIPT = """
const byId=id=>document.getElementById(id);
const images=Array.from(document.querySelectorAll('.preview img')),box=document.querySelector('dialog');
let current=0;
function show(i){
  current=(i+images.length)%images.length;
  const original=images[current],large=box.querySelector('img');
  large.src=original.src;
  large.alt=original.alt;
  byId('caption').textContent=original.alt+'　'+(current+1)+' / '+images.length;
  if(!box.open) box.showModal();
}
if(typeof box.showModal==='function'){
  images.forEach((img,i)=>img.parentElement.addEventListener('click',e=>{
    if(e.ctrlKey||e.shiftKey||e.metaKey) return;
    e.preventDefault(); show(i);
  }));
}
byId('prev').onclick=()=>show(current-1);
byId('next').onclick=()=>show(current+1);
byId('close').onclick=()=>box.close();
box.addEventListener('keydown',e=>{
  if(e.key==='ArrowLeft') show(current-1);
  if(e.key==='ArrowRight') show(current+1);
});
box.addEventListener('click',e=>{if(e.target===box)box.close();});
document.querySelectorAll('button[data-hex]').forEach(btn=>btn.onclick=async()=>{
  const hex=btn.dataset.hex, status=byId('message');
  try{
    await navigator.clipboard.writeText(hex);
    status.textContent=hex+' をコピーしました。';
  }catch{
    status.textContent='コピーできませんでした。次の値を選択してコピーしてください。 '+hex;
  }
});
"""
