"""Codex, ChatGPT ve bağımsız skill paketlerini kaynakla karşılaştırır."""
import json
import re
import runpy
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
SKILL = KOK / "turkish-humanizer"
DIST = KOK / "dist"


def zip_oku(yol):
    with zipfile.ZipFile(yol) as paket:
        return {ad: paket.read(ad) for ad in paket.namelist()}


class Dagitim(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        gecici = tempfile.TemporaryDirectory()
        cls.addClassCleanup(gecici.cleanup)
        cls.dizin = Path(gecici.name)
        uretici = runpy.run_path(str(KOK / "scripts/tek-dosya-olustur.py"))
        uretici["build"](cls.dizin)
        cls.eklenti = zip_oku(cls.dizin / "turkish-humanizer-openai.zip")

    def test_codex_ayni_skill_dosyasini_gorur(self):
        yol = KOK / ".agents/skills/turkish-humanizer"
        self.assertTrue((yol / "SKILL.md").samefile(SKILL / "SKILL.md"))

    def test_dagitim_guncel(self):
        # Sıkıştırma kitaplıkları farklı olsa da açılan dosyalar aynı olmalı.
        for dosya in self.dizin.iterdir():
            with self.subTest(ad=dosya.name):
                oku = zip_oku if dosya.suffix == ".zip" else Path.read_bytes
                self.assertTrue(oku(dosya) == oku(DIST / dosya.name),
                                "Dağıtımı python3 scripts/tek-dosya-olustur.py ile güncelleyin.")

    def test_eklenti_ve_skill_ayni_kaynaklari_tasir(self):
        manifest = json.loads(self.eklenti["plugin.json"])
        kaynak = json.loads((KOK / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
        for alan in ("name", "version", "description"):
            self.assertEqual(manifest[alan], kaynak[alan])
        dosyalar = [SKILL / "SKILL.md", SKILL / "scripts/tara.py", SKILL / "agents/openai.yaml"]
        dosyalar.extend(SKILL.glob("references/*.md"))
        dosyalar.extend(SKILL.glob("examples/*.md"))
        beklenen = {d.relative_to(KOK).as_posix(): d.read_bytes() for d in dosyalar}
        self.assertEqual(zip_oku(self.dizin / "turkish-humanizer.zip"), beklenen)
        self.assertEqual(set(self.eklenti), {"plugin.json", "LICENSE", "assets/logo.svg"}
                         | {"skills/" + ad for ad in beklenen})
        for ad, veri in beklenen.items():
            self.assertEqual(self.eklenti["skills/" + ad], veri)

    def test_eklenti_logosu(self):
        manifest = json.loads(self.eklenti["plugin.json"])
        arayuz = manifest["extensions"]["com.openai"]["interface"]
        for alan in ("logo", "composerIcon"):
            self.assertEqual(arayuz[alan], "./assets/logo.svg")
        self.assertEqual(self.eklenti["assets/logo.svg"], (KOK / "assets/logo.svg").read_bytes())

    def test_sohbet_ekleri(self):
        metin = (self.dizin / "turkish-humanizer-tek-dosya.md").read_text(encoding="utf-8")
        ozgun_metin = re.sub(r"(?m)^#(?=#{1,5} )", "", metin)
        for klasor in ("references", "examples"):
            for dosya in (SKILL / klasor).glob("*.md"):
                self.assertEqual(metin.count(f"# Ek: {klasor}/{dosya.name}\n"), 1)
                govde = dosya.read_text(encoding="utf-8")
                self.assertTrue(govde in ozgun_metin, dosya.name)

    def test_eklenti_tarama(self):
        with tempfile.TemporaryDirectory() as klasor:
            with zipfile.ZipFile(self.dizin / "turkish-humanizer-openai.zip") as paket:
                paket.extractall(klasor)
            Path(klasor, "eski.md").write_text("Toplantıya 27 kişi katıldı.", encoding="utf-8")
            sonuc = subprocess.run(
                [sys.executable, "skills/turkish-humanizer/scripts/tara.py", "-",
                 "--kaynak", "eski.md", "--json"],
                cwd=klasor, input="Toplantıya 25 kişi katıldı.", encoding="utf-8",
                capture_output=True, check=True,
            )
            fark = json.loads(sonuc.stdout)["karsilastirma"]
            self.assertEqual(fark["eksik_sayilar"], ["27"])
            self.assertEqual(fark["yeni_sayilar"], ["25"])

    def test_claude_eklentisi_guncel(self):
        uretici = runpy.run_path(str(KOK / "scripts/tek-dosya-olustur.py"))
        beklenen = uretici["claude_plugin_files"]()
        klasor = KOK / "claude-eklentisi"
        mevcut = {d.relative_to(klasor).as_posix(): d.read_bytes()
                  for d in klasor.rglob("*") if d.is_file() and d.name != ".DS_Store"}
        self.assertTrue(mevcut == beklenen,
                        "Eklentiyi python3 scripts/tek-dosya-olustur.py ile güncelleyin.")

    def test_claude_eklentisi_betik_tasimaz(self):
        # Claude dizini betik içeren eklentileri kabul etmiyor.
        klasor = KOK / "claude-eklentisi"
        uzantilar = {d.suffix for d in klasor.rglob("*") if d.is_file() and d.name != ".DS_Store"}
        self.assertEqual(uzantilar, {"", ".json", ".md", ".png"})
        skill = (klasor / "skills/turkish-humanizer/SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("tara.py", skill)
        for yol in re.findall(r"`((?:references|examples)/[\w.-]+\.md)", skill):
            self.assertTrue((klasor / "skills/turkish-humanizer" / yol).is_file(), yol)

    def test_claude_eklentisi_komut_icermez(self):
        # Dizin komut, paket yöneticisi ve ayar dosyası adı geçen metinleri reddediyor.
        yasak = re.compile(
            r"\b(?:npm|npx|pnpm|yarn|pip|pipx|uvx|brew|apt|docker|curl|wget|sudo|bash|python3?)\b"
            r"|\bgit clone\b|\$\{?[A-Za-z_]\w*|\.env\b|\.mcp\.json|\b(?:CLAUDE|AGENTS)\.md")
        klasor = KOK / "claude-eklentisi"
        for dosya in sorted([*klasor.rglob("*.md"), *klasor.rglob("*.json")]):
            with self.subTest(dosya=dosya.relative_to(klasor).as_posix()):
                self.assertEqual(yasak.findall(dosya.read_text(encoding="utf-8")), [])

    def test_tarayici_atfi_degisirse_uretim_durur(self):
        uretici = runpy.run_path(str(KOK / "scripts/tek-dosya-olustur.py"))
        with self.assertRaises(ValueError):
            uretici["without_scanner"]("Tarayıcı satırları olmayan bir metin.")
