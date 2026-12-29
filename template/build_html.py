"""標準ライブラリだけで、オフライン用の設定画面にAI向け資料を埋め込む。"""
from base64 import b64encode
from pathlib import Path
import json
import sys
trial = "--test" in sys.argv

root = Path(__file__).resolve().parent
names = ["references/00_最初に読む.md", "SKILL.md", "README.md", "汎用システムプロンプト.md", "requirements.txt"]
files = {}
for name in names:
    path = root / name
    if trial and not path.exists() and name == names[0]:
        print("注意：先頭の指示書が未作成。仮ビルドです。")
        continue
    files[name] = path
for directory in ("references", "resources", "scripts"):
    for path in sorted((root / directory).rglob("*")):
        rel = path.relative_to(root)
        if path.is_file() and path.suffix not in (".pyc", ".pyo", ".bak", ".tmp") and not any(k.startswith(".") or k == "__pycache__" for k in rel.parts):
            if not path.resolve().is_relative_to(root):
                raise ValueError(rel)
            files[rel.as_posix()] = path
bundle = {k: b64encode(p.read_bytes()).decode("ascii") for k,p in files.items()}
settings = json.loads((root / "resources" / "設定ひな形.json").read_text(encoding="utf-8-sig"))
def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",",":")).replace("<", "\\u003c")
source=(root / "builder.html").read_text(encoding="utf-8")
assert source.count("@@SETTINGS@@") == source.count("@@FILES@@") == 1
order = root / 'scripts' / 'order.js'
program = ('window.projectOrder = spec => "# "+spec.キャラクター;' if trial and not order.exists() else order.read_text(encoding='utf-8-sig'))
assert '</script' not in program.lower()
source=source.replace('@@ORDER@@',program)
result = source.replace("@@SETTINGS@@", encode(settings)).replace("@@FILES@@", encode(bundle))
(root / "00_ここから開始.html").write_text(result, encoding="utf-8")
print("設定画面を更新しました。収録ファイル", len(bundle), "件 ＋ 設定.json・制作順.md")
