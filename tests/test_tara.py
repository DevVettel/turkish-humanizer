"""tara.py için testler. Çalıştırmak için: python3 -m unittest discover -s tests"""
import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "turkish-humanizer" / "scripts"))

import tara  # noqa: E402


def kimlikler(metin, register="gundelik", olagan=False):
    return {b["kimlik"] for b in tara.tara(metin, register)["bulgular"] if b["olagan"] == olagan}


class Hazirlik(unittest.TestCase):
    def test_kucult_turkce_harfleri_ve_uzunlugu_korur(self):
        self.assertEqual(tara.kucult("IŞIK İÇİN"), "ışık için")
        self.assertEqual(len(tara.kucult("İİİ")), 3)

    def test_kisaltma_cumleyi_bolmez(self):
        self.assertEqual(len(tara.cumleler("Dr. Aylin Hanım geldi. Toplantı başladı.")), 2)

    def test_saat_cumleyi_bolmez(self):
        self.assertEqual(len(tara.cumleler("Kesinti 02.15'te başladı. 04.40'ta bitti.")), 2)

    def test_kod_ve_adres_taranmaz(self):
        metin = "Komut:\n\n```\necho 'a — b, ve c'\n```\n\nAyrıntı için `x — y` ve https://ornek.example/a—b adresine bakın."
        self.assertEqual(kimlikler(metin), set())


class Kurallar(unittest.TestCase):
    def test_uzun_cizgi_cumle_icinde_yakalanir(self):
        self.assertIn("NOK-01", kimlikler("Tek bir konu konuşuldu — bütçe."))

    def test_diyalog_cizgisi_yakalanmaz(self):
        self.assertNotIn("NOK-01", kimlikler("— Geldin mi?\n— Geldim."))

    def test_veden_once_virgul(self):
        self.assertIn("NOK-02", kimlikler("Tasarım, geliştirme, ve test bitti."))
        self.assertNotIn("NOK-02", kimlikler("Tasarım, geliştirme ve test bitti."))
        self.assertNotIn("NOK-02", kimlikler("Yeni alanlar: `a`, `b` ve `c`."))

    def test_yarim_cizgi(self):
        self.assertIn("NOK-01", kimlikler("Toplantı uzadı – bütçe konuşuldu."))
        self.assertNotIn("NOK-01", kimlikler("Ankara – İstanbul seferi 10 – 12 saat sürüyor."))

    def test_karsitlik_kalibi(self):
        for metin in ("Bu sadece bir uygulama değil, bir yaşam biçimi.", "Mesele hız değil. Mesele güven.",
                      "Bu sadece bir uygulama değil. Bu bir yaşam biçimi.", "Bu bir ürün değil, bir devrim."):
            with self.subTest(metin=metin):
                self.assertIn("YAPI-06", kimlikler(metin))
        for metin in ("Bu bir hata değil, bilinçli bir tercih.", "Rapor hazır değil. Rapor yarın çıkar.",
                      "Yalnız değilim, ekip de burada."):
            with self.subTest(metin=metin):
                self.assertNotIn("YAPI-06", kimlikler(metin))

    def test_sahip_cikmak_sayilmaz(self):
        self.assertNotIn("CEV-02", kimlikler("Mahalle parkına sahip çıktı."))

    def test_baglac_de(self):
        for metin in ("Bende geliyorum.", "Sizde bilirsiniz.", "Bizde katılacağız."):
            with self.subTest(metin=metin):
                self.assertIn("YAZ-01", kimlikler(metin))
        for metin in ("Bizde gelir vergisi yüksek.", "Bende bilgi yok.", "Sizde yapılacak iş çok."):
            with self.subTest(metin=metin):
                self.assertNotIn("YAZ-01", kimlikler(metin))

    def test_bitisik_soru_eki(self):
        for metin in ("Geliyormusun?", "Raporu yetiştirebilecekmisiniz?", "Yer varmı?", "Bu doğrumu?"):
            with self.subTest(metin=metin):
                self.assertIn("YAZ-03", kimlikler(metin))
        for metin in ("Geliyor musun?", "Gelmiyormuş.", "Kendi doğrumu savundum.", "Kömürümüz bitti."):
            with self.subTest(metin=metin):
                self.assertNotIn("YAZ-03", kimlikler(metin))

    def test_eksik_kesme(self):
        self.assertIn("YAZ-04", kimlikler("Türkiyede yaşıyorum, İzmirde çalışıyorum."))
        self.assertNotIn("YAZ-04", kimlikler("Türkiye'de Ankaralı bir Avrupai mimar var."))

    def test_yuzde_bicimi(self):
        self.assertIn("NOK-03", kimlikler("Satışlar 12.5% arttı."))
        self.assertNotIn("NOK-03", kimlikler("Satışlar %12,5 arttı."))

    def test_sozluk_oruntuleri(self):
        ornekler = {
            "SOZ-01": "Uyku, başarıda önemli bir rol oynamaktadır.",
            "SOZ-03": "Bu son derece yararlı bir araç.",
            "SOZ-07": "Verilerin yedeklenmesinin sağlanması gerekmektedir.",
            "CEV-01": "Günün sonunda karar sizin.",
            "CEV-02": "Ekibimiz geniş bir deneyime sahip.",
            "CEV-05": "Dosyaları hızlı bir şekilde paylaşın.",
            "YAPI-06": "Bu sadece bir not defteri değil, aynı zamanda bir asistan.",
            "YAPI-07": "Peki bu ne anlama geliyor? Daha hızlı bir uygulama.",
            "DOL-01": "Umarım bu e-posta sizi iyi bulur.",
            "DOL-02": "Sorunuz olursa sormaktan çekinmeyin.",
            "YAZ-06": "Herşey yolunda.",
            "YAPI-10": "Yanlış anlaşılmasın, toplantılara karşı değilim.",
            "SOZ-08": "Meselenin özünde kurum kültürü yatıyor.",
            "SOZ-09": "Uzmanlara göre ekran süresi dikkati etkiliyor.",
            "DOL-03": "Bilgi kesim tarihim itibarıyla şirket hakkında bilgi yok.",
            "BIC-04": "Aşağıdaki tablo üç paketi karşılaştırmaktadır.",
        }
        for kimlik, metin in ornekler.items():
            with self.subTest(kimlik=kimlik):
                self.assertIn(kimlik, kimlikler(metin))

    def test_sahneli_giris(self):
        for metin in ("Lafı uzatmadan konuya girelim.", "İşin aslı şu: önbellek üç katmanlı.",
                      "Gelin birlikte bakalım."):
            with self.subTest(metin=metin):
                self.assertIn("DOL-01", kimlikler(metin))

    def test_kesik_parca_zinciri(self):
        self.assertIn("YAPI-08", kimlikler("Yeni sistem geldi. Ne bekleme kaldı. Ne kuyruk. Ne de evrak."))

    def test_ne_sorusu_kesik_parca_sayilmaz(self):
        self.assertNotIn("YAPI-08", kimlikler("Ne zaman geliyorsun? Ne getireceksin?"))

    def test_ayni_sozcukle_baslayan_cumleler(self):
        metin = ("Ekibimiz depoyu mart ayında açtı. Ekibimiz teslim süresini kısalttı. "
                 "Ekibimiz şimdi iade sürecini yeniliyor.")
        self.assertIn("YAPI-11", kimlikler(metin))

    def test_liste_maddeleri_ayni_baslangic_sayilmaz(self):
        metin = "- Kullanıcı giriş yapar.\n- Kullanıcı formu doldurur.\n- Kullanıcı gönderir."
        self.assertNotIn("YAPI-11", kimlikler(metin))

    def test_basligi_tekrarlayan_ilk_cumle(self):
        metin = "## Güvenlik\n\nGüvenlik, her sistemin en önemli parçasıdır. Veriler şifrelenir.\n"
        self.assertIn("BIC-03", kimlikler(metin))

    def test_baslik_sozcuguyle_baslayan_bilgi_cumlesi_sayilmaz(self):
        metin = "## ChatGPT\n\nChatGPT, skill dosyalarını doğrudan yükleyemez. Talimat kutusunu kullanın.\n"
        self.assertNotIn("BIC-03", kimlikler(metin))

    def test_kaynakli_atif_akademikte_olagan(self):
        metin = "Yapılan pek çok çalışma bu etkiyi ortaya koymuştur (Kaya, 2019)."
        self.assertIn("SOZ-09", kimlikler(metin, "akademik", olagan=True))

    def test_buyuk_harfle_baslayan_kalip_da_yakalanir(self):
        self.assertIn("SOZ-02", kimlikler("İşler yolunda. Bu Bağlamda yeni bir plan yaptık."))

    def test_temiz_metin_bulgu_uretmez(self):
        metin = ("2015'te İzmir'de kurulduk. Yazılım geliştirmede uzmanlaşmış ekibimizle müşterilerimize "
                 "uçtan uca çözümler sunuyoruz. Projelerde çevik yöntemlerle çalışıyoruz.")
        self.assertEqual(kimlikler(metin), set())

    def test_baglac_tekeli_paragraf_basina_sayilir(self):
        self.assertIn("YAPI-02", kimlikler("Hızlı ve kolay ve ucuz ve sağlam ve hafif bir ürün."))
        self.assertNotIn("YAPI-02", kimlikler("Elma ve armut ve nar aldım.\n\nÇay ve kahve ve süt içtik."))

    def test_paragraf_ve_satir_korunur(self):
        metin = "Bir.\n\nİki.\n\n- Madde\n\nŞirket büyümektedir. Gelir artmaktadır."
        self.assertEqual(len(tara.paragraflar(tara.duzyazi(metin))), 4)
        bulgu = next(b for b in tara.tara(metin)["bulgular"] if b["kimlik"] == "YAPI-03")
        self.assertEqual(bulgu["yerler"][0]["satir"], 7)
        self.assertIn("2 cümleden 2", bulgu["yerler"][0]["kesit"])

    def test_mektedir_yigilmasi(self):
        metin = "Şirket büyümektedir. Ekip genişlemektedir. Gelir artmaktadır."
        self.assertIn("YAPI-03", kimlikler(metin))

    def test_kalin_etiketli_madde(self):
        self.assertIn("BIC-02", kimlikler("- **Hız:** Sayfalar çabuk açılır.\n- **Güvenlik:** Veriler şifrelenir."))

    def test_tekduze_ritim(self):
        cumle = "Ekibimiz bu yıl boyunca yeni ürünün geliştirilmesi için çok yoğun bir çalışma yürüttü ve hedeflere ulaştı."
        self.assertIn("YAPI-01", kimlikler(" ".join([cumle] * 6)))


class Okunus(unittest.TestCase):
    def kesitler(self, metin):
        return [y["kesit"] for b in tara.tara(metin)["bulgular"] if b["kimlik"] == "CEV-06" for y in b["yerler"]]

    def test_sayi_okunusu(self):
        beklenen = {0: "sıfır", 3: "üç", 40: "kırk", 100: "yüz", 1500: "yüz", 2000: "bin", 2023: "üç",
                    10_000: "bin", 2_000_000: "milyon", 90: "doksan"}
        for sayi, sozcuk in beklenen.items():
            with self.subTest(sayi=sayi):
                self.assertEqual(tara.sayi_okunusu(sayi), sozcuk)

    def test_rakama_yanlis_ek(self):
        kesitler = self.kesitler("Rapor 2023'de çıktı, %40'ü kadındı. Bakım 02.40'da başladı, 2'i aldık, 5'nin yarısı.")
        self.assertEqual(len(kesitler), 5)
        self.assertIn("2023'de → 2023'te", kesitler[0])
        self.assertIn("02.40'da → 02.40'ta", kesitler[2])

    def test_rakama_dogru_ek(self):
        metin = ("2015'te kurulduk. %8'den %3'e düştü. 1990'larda, 2000'li yıllarda. 4'üncü ve 2'nci sırada. "
                 "6'sı geldi. 14.00'te ve 09.15'te başlar. 14.03.2024'te imzalandı. 1.500'den fazla. v2.5'te düzeldi.")
        self.assertEqual(self.kesitler(metin), [])

    def test_sira_sayisi_eki(self):
        self.assertIn("6'ıncı → 6'ncı", self.kesitler("6'ıncı oldu.")[0])
        self.assertIn("4'ncü → 4'üncü", self.kesitler("4'ncü oldu.")[0])
        self.assertEqual(self.kesitler("5'inci, 6'ncı, 20'nci, 9'uncu ve 100'üncü sırada."), [])

    def test_kisaltma_ve_yabanci_sozcuk(self):
        self.assertEqual(len(self.kesitler("Sonuç TDK'ya bildirildi. cache'ı temizleyip Slack'de duyurduk.")), 3)
        self.assertEqual(self.kesitler("Sonuç TDK'ye, ABD'ye, NATO'ya bildirildi. cache'i temizleyip Slack'te, "
                                       "Windows'ta ve WhatsApp'tan duyurduk. 100 TL'ye aldık."), [])

    def test_okunusu_degisken_sozcuge_dokunulmaz(self):
        self.assertEqual(self.kesitler("SQL'e baktık, API'ye istek attık."), [])


class YeniKurallar(unittest.TestCase):
    def test_baslikta_buyuk_baglac(self):
        self.assertIn("YAZ-05", kimlikler("## Yapay Zekâ Ve Gelecek\n\nMetin.\n"))
        self.assertNotIn("YAZ-05", kimlikler("## Yapay Zekâ ve Gelecek\n\nMetin.\n"))
        self.assertNotIn("YAZ-05", kimlikler("## YAPAY ZEKÂ VE GELECEK\n\nMetin.\n"))

    def test_ayni_ekle_biten_cumleler(self):
        metin = "Bina şehrin en büyük kütüphanesidir. Salon 400 kişiliktir. Salon geç saate kadar açıktır."
        self.assertIn("YAPI-12", kimlikler(metin))
        self.assertIn("YAPI-12", kimlikler(metin, "akademik", olagan=True))
        self.assertNotIn("YAPI-12", kimlikler("Bina büyüktür. Salon 400 kişilik. Salon geç saate kadar açıktır."))

    def test_sure_bildiren_dir_sayilmaz(self):
        metin = "Bu evde yıllardır oturuyoruz. Kedi aylardır. Bahçe haftalardır."
        self.assertNotIn("YAPI-12", kimlikler(metin))

    def test_grup_cekimi(self):
        self.assertIn("YAPI-12", kimlikler("Kurulum hızlıdır ve kolaydır."))
        self.assertNotIn("YAPI-12", kimlikler("Kurulum hızlı ve kolaydır."))

    def test_arayuz_cevirisi(self):
        for metin in ("Yeni panelle tanışın: Yeni panel ile tanışın!", "Başlamaya hazır mısınız?", "Mutlu cumalar!",
                      "Sürüm 3.2 ile gelen yenilikler.", "Bağlantıyı LinkedIn üzerinde paylaşın."):
            with self.subTest(metin=metin):
                self.assertIn("CEV-07", kimlikler(metin))
        self.assertNotIn("CEV-07", kimlikler("## Sürüm 3.2\n\n3.2 sürümüyle raporlar hızlandı.\n"))


class Register(unittest.TestCase):
    METIN = "Söz konusu sözleşme incelenmiştir. Bu bağlamda ek süre verilmiştir."

    def test_gundelikte_iz(self):
        self.assertIn("SOZ-02", kimlikler(self.METIN))

    def test_akademikte_olagan(self):
        self.assertNotIn("SOZ-02", kimlikler(self.METIN, "akademik"))
        self.assertIn("SOZ-02", kimlikler(self.METIN, "akademik", olagan=True))

    def test_gunumuzde_akademikte_de_izdir(self):
        self.assertIn("SOZ-02", kimlikler("Günümüzde hava kirliliği artmaktadır.", "akademik"))

    def test_akademikte_yigilma_yine_izdir(self):
        metin = "Kirlilik artmaktadır. Veriler bunu göstermektedir (p<0,05). Önlemler yetersiz kalmaktadır."
        self.assertIn("YAPI-03", kimlikler(metin, "akademik"))


class Karsilastirma(unittest.TestCase):
    KAYNAK = ("Satışlar 2024'te 12.5% artabilir. Rapor için Lodos Lojistik ekibine "
              "destek@ornek.example adresinden ulaşın.")

    def test_bicim_degisikligi_fark_sayilmaz(self):
        yeni = "Satışlar 2024'te %12,5 artabilir. Rapor için Lodos Lojistik ekibine destek@ornek.example adresinden ulaşın."
        self.assertTrue(tara.karsilastir(self.KAYNAK, yeni)["temiz"])

    def test_degisen_sayi_yakalanir(self):
        yeni = self.KAYNAK.replace("12.5%", "%15")
        sonuc = tara.karsilastir(self.KAYNAK, yeni)
        self.assertEqual(sonuc["eksik_sayilar"], ["12.5"])
        self.assertEqual(sonuc["yeni_sayilar"], ["15"])

    def test_dusen_ad_ve_adres_yakalanir(self):
        sonuc = tara.karsilastir(self.KAYNAK, "Satışlar 2024'te %12,5 artabilir.")
        self.assertIn("Lodos", sonuc["eksik_adlar"])
        self.assertEqual(sonuc["eksik_adresler"], ["destek@ornek.example"])

    def test_ek_degisse_de_ad_bulunur(self):
        sonuc = tara.karsilastir("Başvuru Ankara Üniversitesi'ne yapılacak.", "Başvuru Ankara Üniversitesine yapılacak.")
        self.assertEqual(sonuc["eksik_adlar"], [])

    def test_guclenen_iddia_yakalanir(self):
        sonuc = tara.karsilastir(self.KAYNAK, self.KAYNAK.replace("artabilir", "artacak"))
        self.assertFalse(sonuc["temiz"])
        self.assertLess(sonuc["temkin"]["yeni"], sonuc["temkin"]["kaynak"])


    def fark(self, kaynak, yeni):
        sonuc = tara.karsilastir(kaynak, yeni)
        return {k for k, v in sonuc.items() if v and k not in ("temkin", "atif", "temiz")}, sonuc

    def test_ondalik_ayrac_kaybolunca_yakalanir(self):
        _, sonuc = self.fark("Satışlar 3,5 milyon oldu.", "Satışlar 35 milyon oldu.")
        self.assertEqual(sonuc["eksik_sayilar"], ["3,5 milyon"])
        self.assertEqual(sonuc["yeni_sayilar"], ["35 milyon"])
        self.assertFalse(self.fark("1.500 kişi geldi.", "1,5 kişi geldi.")[1]["temiz"])

    def test_ayni_degerin_yazimlari_eslesir(self):
        for kaynak, yeni in (("1.500 kişi", "1500 kişi"), ("14:30'da", "14.30'da"), ("3 milyon lira", "3.000.000 lira"),
                             ("1,500.25 lira", "1.500,25 lira"), ("üç buçuk saat", "3,5 saat"), ("iki bin yirmi üç", "2023"),
                             ("altı kişi", "6 kişi"), ("ikinci çeyrek", "2. çeyrek"), ("yüz elli bin", "150.000")):
            with self.subTest(kaynak=kaynak):
                self.assertTrue(tara.karsilastir(kaynak, yeni)["temiz"])

    def test_yaziyla_sayi(self):
        self.assertFalse(tara.karsilastir("Üç kişi katıldı.", "Beş kişi katıldı.")["temiz"])
        self.assertFalse(tara.karsilastir("İkinci çeyrekte düştü.", "Üçüncü çeyrekte düştü.")["temiz"])

    def test_cok_anlamli_sozcuk_sayi_sayilmaz(self):
        kaynak = "Su altı çekimi bitti, ekip yemek yedi. Bir de asık yüz vardı."
        self.assertTrue(tara.karsilastir(kaynak, "Çekim bitti, ekip doydu.")["temiz"])

    def test_dusen_tekrar_bildirilir(self):
        alanlar, _ = self.fark("Ocakta 12 kişi geldi. Şubatta da 12 kişi geldi.", "Ocakta 12 kişi geldi. Şubatta da gelen oldu.")
        self.assertEqual(alanlar, {"azalan_sayilar"})

    def test_liste_numarasi_sayi_sayilmaz(self):
        self.assertTrue(tara.karsilastir("1. Kapıyı aç\n2. Işığı yak", "Kapıyı aç, ışığı yak.")["temiz"])
        self.assertFalse(tara.karsilastir("3. çeyrek iyi geçti.", "4. çeyrek iyi geçti.")["temiz"])

    def test_eklenen_ad_yakalanir(self):
        _, sonuc = self.fark("Rapor dün yayımlandı.", "Rapor dün Ankara'da Lodos tarafından yayımlandı.")
        self.assertEqual(sonuc["yeni_adlar"], ["Ankara", "Lodos"])

    def test_cumle_basindaki_kesmeli_ad(self):
        _, sonuc = self.fark("Rapor çıktı. Lodos'un payı arttı.", "Rapor çıktı. Firmanın payı arttı.")
        self.assertEqual(sonuc["eksik_adlar"], ["Lodos"])

    def test_kesmesi_kalkan_ek_yeni_ad_sayilmaz(self):
        self.assertTrue(tara.karsilastir("Veriler İzleme Ağı'na gidiyor.", "Veriler İzleme Ağına gidiyor.")["temiz"])

    def test_kod_ve_alinti(self):
        self.assertEqual(self.fark("Şunu çalıştırın: `rm a`", "Şunu çalıştırın: `rm b`")[0], {"eksik_kod"})
        self.assertEqual(self.fark("Ayşe \"yarın geliriz\" dedi.", "Ayşe \"belki geliriz\" dedi.")[0], {"eksik_alintilar"})
        self.assertTrue(tara.karsilastir("Ayşe \"yarın geliriz.\" dedi.", "Ayşe “yarın geliriz” dedi.")["temiz"])

    def test_silinen_atif_yakalanir(self):
        self.assertFalse(tara.karsilastir("Uzmanlara göre risk artıyor.", "Risk artıyor.")["temiz"])
        self.assertTrue(tara.karsilastir("Araştırmalar gösteriyor ki risk artıyor.", "Araştırmalara göre risk artıyor.")["temiz"])


class KomutSatiri(unittest.TestCase):
    def test_json_ciktisi(self):
        ornek = KOK / "turkish-humanizer" / "examples" / "02-eposta.md"
        tampon = io.StringIO()
        with redirect_stdout(tampon):
            kod = tara.main([str(ornek), "--json", "--register", "is"])
        self.assertEqual(kod, 0)
        veri = json.loads(tampon.getvalue())
        self.assertEqual(veri["register"], "is")
        self.assertTrue(veri["bulgular"])

    def test_olmayan_dosya(self):
        self.assertEqual(tara.main(["yok-boyle-bir-dosya.md"]), 2)


class Katalog(unittest.TestCase):
    def test_kural_kimlikleri_katalogda_var(self):
        katalog = (KOK / "turkish-humanizer" / "references" / "ai-oruntuleri.md").read_text(encoding="utf-8")
        kullanilan = {k[0] for k in tara.SOZLUK_KURALLARI} | {k[0] for k in tara.BICIM_KURALLARI}
        kullanilan |= {"YAPI-01", "YAPI-02", "YAPI-03", "YAPI-05", "YAPI-11", "SOZ-05", "CEV-03", "NOK-04", "BIC-03"}
        for kimlik in sorted(kullanilan):
            with self.subTest(kimlik=kimlik):
                self.assertIn(f"### {kimlik} ·", katalog)

    def test_her_blok_dizinde(self):
        import re
        katalog = (KOK / "turkish-humanizer" / "references" / "ai-oruntuleri.md").read_text(encoding="utf-8")
        for kimlik in re.findall(r"^### ([A-Z]+-\d\d) ·", katalog, re.M):
            with self.subTest(kimlik=kimlik):
                self.assertIn(f"- [{kimlik} ", katalog)
                self.assertIn(f'<a id="{kimlik.lower()}"></a>', katalog)


    def test_sonra_ornekleri_temiz(self):
        # Katalogdaki düzeltilmiş örnekler, tarayıcının yakaladığı hiçbir izi taşımamalı.
        import re
        katalog = (KOK / "turkish-humanizer" / "references" / "ai-oruntuleri.md").read_text(encoding="utf-8")
        for blok in re.split(r"(?m)^(?=<a id=)", katalog):
            baslik = re.search(r"^### ([A-Z]+-\d\d)", blok, re.M)
            if not baslik:
                continue
            for alan, metin in re.findall(r"^- \*\*(Sonra[^:]*|Yerinde düzeltme):\*\* \*(.+?)\*", blok, re.M):
                with self.subTest(kimlik=baslik.group(1), alan=alan):
                    # YAPI-01 tek cümlelik örneklerde anlamsızdır.
                    self.assertEqual(kimlikler(metin) - {"YAPI-01"}, set())


if __name__ == "__main__":
    unittest.main()
