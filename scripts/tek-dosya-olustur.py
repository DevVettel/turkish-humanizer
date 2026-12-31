#!/usr/bin/env python3
"""Sohbetler için Markdown dosyasını, skill ve eklenti ZIP'lerini üretir.

Kullanım: python3 scripts/tek-dosya-olustur.py
"""
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "turkish-humanizer"
DIST = ROOT / "dist"
PLUGIN_LOGO = "assets/logo.svg"
HEADER = """# Turkish Humanizer

> Bu kılavuz Türkçe metinleri doğallaştırmak ve üslup denetimi yapmak içindir.
> Kuralları kullanıcının verdiği metne uygula. `references/` ve `examples/`
> dosyalarını aşağıdaki eklerde bulabilirsin. Bu sürümde Python tarayıcısı
> yok. Sayıları ve diğer bilgileri kaynakla kendin karşılaştır.
>
> Bu dosyayı `scripts/tek-dosya-olustur.py` üretir. Elle düzenlemeyin.

"""


def demote(text: str) -> str:
    return re.sub(r"^(#{1,5}) ", r"#\1 ", text, flags=re.M)


def single_file(resources):
    source = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    body = re.sub(r"\A---\n.*?\n---\n", "", source, flags=re.S).lstrip()
    body = re.sub(r"\A# Turkish Humanizer\n+", "", body)
    parts = [HEADER, body]
    for path in resources:
        text = path.read_text(encoding="utf-8")
        parts.append(f"\n\n---\n\n# Ek: {path.relative_to(SKILL).as_posix()}\n\n" + demote(text))
    return "".join(parts)


def plugin_manifest():
    # Ortak alanları al. Her eklenti biçimi skill yollarını ayrı tanımlar.
    source = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
    fields = ("name", "version", "description", "author", "homepage", "repository", "license", "keywords")
    manifest = {key: source[key] for key in fields}
    manifest["$schema"] = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
    interface = {
        "displayName": "Turkish Humanizer",
        "shortDescription": "Türkçe metinleri doğallaştırır veya üslubunu denetler",
        "developerName": source["author"]["name"],
        "category": "Productivity",
        "logo": f"./{PLUGIN_LOGO}",
        "composerIcon": f"./{PLUGIN_LOGO}",
        "defaultPrompt": [
            "Bu metni anlamını ve üslubunu koruyarak doğallaştır.",
            "Metni yeniden yazmadan üslubunu denetle.",
            "Ekteki metni düzelt ve değişiklikleri kısaca açıkla."
        ]
    }
    manifest["extensions"] = {"com.openai": {"interface": interface}}
    return (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def archive(destination, files):
    with zipfile.ZipFile(destination, "w") as output:
        for path, data in sorted(files.items()):
            # Dosya tarihleri değiştiğinde aynı içerikten aynı ZIP'i üret.
            info = zipfile.ZipInfo(path)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            output.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED)


def build(dist):
    dist.mkdir(exist_ok=True)
    resources = sorted((SKILL / "references").glob("*.md")) + sorted((SKILL / "examples").glob("*.md"))
    (dist / "turkish-humanizer-tek-dosya.md").write_text(single_file(resources), encoding="utf-8")

    files = [SKILL / "SKILL.md", SKILL / "agents/openai.yaml", SKILL / "scripts/tara.py", *resources]
    skill = {path.relative_to(ROOT).as_posix(): path.read_bytes() for path in files}
    archive(dist / "turkish-humanizer.zip", skill)
    archive(dist / "turkish-humanizer-openai.zip", {
        "plugin.json": plugin_manifest(),
        PLUGIN_LOGO: (ROOT / PLUGIN_LOGO).read_bytes(),
        "LICENSE": (ROOT / "LICENSE").read_bytes(),
        **{f"skills/{path}": data for path, data in skill.items()},
    })


if __name__ == "__main__":
    build(DIST)
    print("dist/ altında tek dosya sürümü, skill paketi ve OpenAI eklentisi hazır.")
