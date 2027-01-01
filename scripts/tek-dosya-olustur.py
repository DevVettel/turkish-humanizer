#!/usr/bin/env python3
"""Sohbetler için Markdown dosyasını, skill ve eklenti ZIP'lerini üretir.

Claude eklenti dizini için `claude-eklentisi/` klasörünü de aynı kaynaktan üretir.

Kullanım: python3 scripts/tek-dosya-olustur.py
"""
import json
import re
import shutil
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


CLAUDE_PLUGIN = ROOT / "claude-eklentisi"
CLAUDE_ICON = ".claude-plugin/icon.png"
CLAUDE_PRIVACY = "https://github.com/DevVettel/turkish-humanizer/blob/main/claude-eklentisi/README.md#veri-ve-gizlilik"
CLAUDE_README = """# Turkish Humanizer

Türkçe metinleri yapay zeka izlerinden arındırıp doğal bir insan yazısına dönüştürür. Anlamı, sayıları, terimleri ve özel isimleri korur. Blog yazısı, e-posta, akademik paragraf, ürün açıklaması ve teknik doküman gibi türlerde metnin kendi üslubunu sürdürür.

## Kullanım

Metni yapıştırıp ne istediğinizi yazın:

- "Bu metni insanlaştır: ..."
- "Doğallaştır, altına kısa bir değişiklik özeti ekle: ..."
- "Bunu yeniden yazma, nerelerinde iz var göster: ..."

Kurulumdan sonra ek bir ayar gerekmez. Sonucu yayımlamadan önce sayıları ve isimleri kontrol edin.

## Veri ve gizlilik

Eklenti yalnızca Markdown talimatlarından ve örneklerden oluşur. Kod çalıştırmaz, dış bir sunucuya bağlanmaz ve veri toplamaz.

## Sınırlar

Bu bir üslup aracıdır. Metni kimin yazdığını söylemez. Yapay zeka tespit araçlarını atlatmak için tasarlanmadı.

## English

Turkish Humanizer is a skill that edits Turkish text so it reads naturally. It removes common AI-writing patterns while preserving meaning, numbers, terminology and proper nouns. Paste a Turkish text and ask "insanlaştır" or "humanize this". Ask for an audit to get a list of findings without a rewrite. The plugin contains only Markdown instructions: it runs no code, contacts no server and collects no data.

## Kaynak ve lisans

Kaynak kod, komut satırı tarayıcısı ve katkı rehberi [GitHub deposunda](https://github.com/DevVettel/turkish-humanizer). Lisans: MIT.
"""


def without_scanner(text):
    # Dizin betik kabul etmiyor. Tarayıcıyı anlatan satırları çıkar.
    edits = (
        (r"`references/`, `examples/` ve `scripts/` yollarını", "`references/` ve `examples/` yollarını"),
        (r"(?m)^Uzun metinlerde Python 3 .*`scripts/tara\.py`.*\n\n", ""),
        (r"(?m)^- Tarayıcı varsa `python3 scripts/tara\.py .*\n", ""),
    )
    for pattern, replacement in edits:
        text, count = re.subn(pattern, replacement, text)
        if count != 1:
            raise ValueError(f"SKILL.md'de tek bir eşleşme bekleniyordu, {count} bulundu: {pattern}")
    if re.search(r"tara\.py|scripts/|python", text, re.I):
        raise ValueError("SKILL.md'de tarayıcıya giden başka bir atıf kaldı, without_scanner() işlevini güncelleyin.")
    return text


def claude_plugin_files():
    source = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
    del source["skills"]  # Skill standart skills/ klasöründe, ayrıca yol gerekmiyor.
    manifest = {
        "name": source.pop("name"),
        "displayName": "Turkish Humanizer",
        **source,
        "privacyPolicyUrl": CLAUDE_PRIVACY,
        "icon": f"./{CLAUDE_ICON}",
    }
    skill = f"skills/{SKILL.name}"
    resources = sorted((SKILL / "references").glob("*.md")) + sorted((SKILL / "examples").glob("*.md"))
    return {
        ".claude-plugin/plugin.json": (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
        CLAUDE_ICON: (ROOT / "assets/logo.png").read_bytes(),
        "LICENSE": (ROOT / "LICENSE").read_bytes(),
        "README.md": CLAUDE_README.encode("utf-8"),
        f"{skill}/SKILL.md": without_scanner((SKILL / "SKILL.md").read_text(encoding="utf-8")).encode("utf-8"),
        **{f"{skill}/{path.relative_to(SKILL).as_posix()}": path.read_bytes() for path in resources},
    }


def build_claude_plugin(destination):
    files = claude_plugin_files()
    # Kaynaktan silinen dosyalar eklentide kalmasın.
    shutil.rmtree(destination, ignore_errors=True)
    for path, data in files.items():
        target = destination / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


if __name__ == "__main__":
    build(DIST)
    build_claude_plugin(CLAUDE_PLUGIN)
    print("dist/ altında tek dosya sürümü, skill paketi ve OpenAI eklentisi hazır.")
    print("claude-eklentisi/ altında Claude dizini için eklenti hazır.")
