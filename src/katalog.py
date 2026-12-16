"""content/books.yaml'daki kitapları Meta ürün kataloğu feed'ine çevirir.

Site her ürün sayfasında schema.org/Product JSON-LD veriyor: isim, ISBN, fiyat,
stok, görsel. Fiyatı burada tutmuyoruz — tek kaynak site, feed her çalıştırmada
oradan okunuyor. Böylece fiyat değişince feed kendiliğinden düzeliyor.

    python -m src.katalog              # out/katalog.csv üret
    python -m src.katalog --kontrol    # üretmeden eksikleri listele

Feed'i Commerce Manager'a "zamanlanmış akış" olarak bu adresle bağla:
    https://raw.githubusercontent.com/tahacelik21/sifa-instagram/main/out/katalog.csv
"""
from __future__ import annotations

import argparse
import csv
import json
import pathlib
import re
import sys
import time

import requests
import yaml

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

ROOT = pathlib.Path(__file__).resolve().parent.parent
BOOKS = ROOT / "content" / "books.yaml"
CIKTI = ROOT / "out" / "katalog.csv"

AJANS = "Mozilla/5.0 (sifayayinevi katalog feed)"
BEKLE = 0.4          # sayfalar arası nezaket molası (saniye)
# Meta kataloğu en az 500×500 istiyor; CDN fit-in yolunu büyütmek yetiyor.
BUYUK_GORSEL = ("/fit-in/500x500/", "/fit-in/1200x1200/")

# Meta'nın beklediği sütunlar. Sıra önemsiz, başlık adları önemli.
SUTUNLAR = ["id", "title", "description", "availability", "condition", "price",
            "link", "image_link", "brand", "gtin", "item_group_id", "product_type"]


def _kitaplar() -> dict:
    return yaml.safe_load(BOOKS.read_text(encoding="utf-8"))


def _urls(data: dict) -> list[tuple[str, str, bool]]:
    """(slug, url, varyant mı) üçlüleri — ana ürünler ve varyantları."""
    ciftler = []
    for slug, k in data.items():
        if k.get("url"):
            ciftler.append((slug, k["url"], False))
        for v in k.get("variants", []):
            ciftler.append((slug, v, True))
    return ciftler


def _kendi_aciklamamiz(k: dict) -> str:
    """Sitede açıklama yoksa books.yaml'dan kur — 11 üründe sayfa boş geliyor."""
    parca = [k.get("title_tr", ""), k.get("subtitle", ""), k.get("note", "")]
    parca += [" · ".join(k.get("meta", []))]
    return ". ".join(p.strip(" .·") for p in parca if p and p.strip(" .·")) + "."


def _jsonld(html: str) -> tuple[dict, str]:
    """Sayfadaki Product bloğu ve kırıntı yolundan kategori."""
    urun, kategori = {}, ""
    for blok in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>',
                           html, re.S):
        try:
            d = json.loads(blok)
        except json.JSONDecodeError:
            continue
        if d.get("@type") == "Product":
            urun = d
        elif d.get("@type") == "BreadcrumbList":
            adlar = [e.get("name", "") for e in d.get("itemListElement", [])]
            kategori = " > ".join(a for a in adlar[1:] if a and a != "Anasayfa")
    return urun, kategori


FOTOGRAF_YOK = "gerçek ürün fotoğrafı (sitede vekil görsel var)"


def _satir(slug: str, url: str, kitap: dict, html: str) -> tuple[dict, list[str]]:
    """JSON-LD'den bir feed satırı. İkinci dönen değer eksik alanların listesi."""
    urun, kategori = _jsonld(html)
    teklif = urun.get("offers") or {}
    if isinstance(teklif, list):
        teklif = teklif[0] if teklif else {}

    stok = "in stock" if "InStock" in str(teklif.get("availability", "")) else "out of stock"
    fiyat = str(teklif.get("price", "")).strip()
    gorsel = str(urun.get("image", "")).replace(*BUYUK_GORSEL)
    # Kimlik sitenin kendi ürün numarası (JSON-LD'de productID, ürün
    # kartlarında data-prd-id). ISBN değil: ISBN liste sayfalarındaki kartlarda
    # yok, o yüzden AddToCart olayı onu gönderemiyor. Aynı anahtar her yerde
    # olsun diye bu seçildi — bkz. PIXEL-SARTNAMESI.md. ISBN gtin alanında duruyor.
    kimlik = str(urun.get("productID") or "").strip() or url.rstrip("/").rsplit("/", 1)[-1]

    aciklama = re.sub(r"\s+", " ", (urun.get("description") or "")).strip()[:4000]
    satir = {
        "id": kimlik,
        "title": (urun.get("name") or "").strip() or kitap.get("title_tr", ""),
        "description": aciklama or _kendi_aciklamamiz(kitap),
        "availability": stok,
        "condition": "new",
        "price": f"{fiyat} {teklif.get('priceCurrency', 'TRY')}" if fiyat else "",
        "link": urun.get("url") or url,
        "image_link": gorsel,
        "brand": (urun.get("brand") or {}).get("name", "Şifa Yayınevi"),
        "gtin": str(urun.get("gtin13") or "").strip(),
        # Varyantlar (karton/sert kapak) aynı grupta dursun diye ana slug.
        "item_group_id": slug,
        "product_type": kategori,
    }
    zorunlu = ["id", "title", "description", "availability", "price", "link",
               "image_link", "brand"]
    eksik = [a for a in zorunlu if not satir[a]]
    # Sitede fotoğrafı olmayan ürüne "no-image" vekili konuyor; onu feed'e
    # koymak reklamda boş kutu demek, dışarıda bıraksın da fotoğraf eklenir.
    if "no-image" in satir["image_link"]:
        eksik.append(FOTOGRAF_YOK)
    return satir, eksik


def topla(kontrol: bool = False) -> tuple[list[dict], list[str], list[str]]:
    """Üçüncü dönen değer uyarılar: ürünü feed dışında bırakan ama feed'i
    geçersiz kılmayan durumlar."""
    oturum = requests.Session()
    oturum.headers["User-Agent"] = AJANS
    satirlar, sorunlar, uyarilar = [], [], []

    data = _kitaplar()
    hedefler = _urls(data)
    for i, (slug, url, varyant) in enumerate(hedefler, 1):
        try:
            r = oturum.get(url, timeout=30)
        except requests.RequestException as e:
            sorunlar.append(f"{slug} · {url} · istek hatası: {type(e).__name__}")
            continue
        if not r.ok:
            sorunlar.append(f"{slug} · {url} · HTTP {r.status_code}")
            continue
        r.encoding = r.encoding or "utf-8"
        satir, eksik = _satir(slug, url, data[slug], r.text)
        if eksik:
            # Tek eksiği fotoğraf olan ürün feed dışında kalır ama feed'i
            # durdurmaz: bu sitedeki bir içerik boşluğu, veri hatası değil.
            # Kalan 70 ürünün fiyatı bir eksik fotoğraf yüzünden eskimesin.
            nereye = uyarilar if eksik == [FOTOGRAF_YOK] else sorunlar
            nereye.append(f"{slug} · {url} · eksik alan: {', '.join(eksik)}")
            continue
        satirlar.append(satir)
        print(f"  [{i}/{len(hedefler)}] {satir['id']} · {satir['price']} · {satir['availability']}")
        time.sleep(BEKLE)

    # item_group_id yalnız gerçek varyantlar için: aynı kitabın karton/sert kapağı,
    # yani slug'dan tam 2 satır çıkmışsa. Tek slug altındaki 6 ayrı kartela birbirinin
    # varyantı değil, onları gruplamak Meta'da tek ürün gibi gösterir.
    sayi: dict[str, int] = {}
    for s in satirlar:
        sayi[s["item_group_id"]] = sayi.get(s["item_group_id"], 0) + 1
    for s in satirlar:
        if sayi[s["item_group_id"]] != 2:
            s["item_group_id"] = ""

    # Aynı kimlik iki kez geçerse Meta feed'i reddediyor.
    gorulen = {}
    for s in satirlar:
        gorulen.setdefault(s["id"], []).append(s["link"])
    for kimlik, baglantilar in gorulen.items():
        if len(baglantilar) > 1:
            sorunlar.append(f"aynı id {kimlik} birden fazla üründe: {', '.join(baglantilar)}")

    if not kontrol and satirlar:
        CIKTI.parent.mkdir(parents=True, exist_ok=True)
        with CIKTI.open("w", encoding="utf-8", newline="") as f:
            y = csv.DictWriter(f, fieldnames=SUTUNLAR)
            y.writeheader()
            y.writerows(satirlar)
    return satirlar, sorunlar, uyarilar


def main(argv=None):
    ap = argparse.ArgumentParser(description="Meta ürün kataloğu feed'i üretir")
    ap.add_argument("--kontrol", action="store_true", help="dosya yazma, sadece denetle")
    a = ap.parse_args(argv)

    satirlar, sorunlar, uyarilar = topla(kontrol=a.kontrol)
    print(f"\n{len(satirlar)} ürün" + ("" if a.kontrol else f" → {CIKTI.relative_to(ROOT)}"))
    stoksuz = [s["id"] for s in satirlar if s["availability"] == "out of stock"]
    if stoksuz:
        print(f"stokta olmayan {len(stoksuz)}: {', '.join(stoksuz)}")
    if uyarilar:
        print(f"\n{len(uyarilar)} uyarı (ürün feed dışında, feed geçerli):")
        for u in uyarilar:
            print(f"  {u}")
    if sorunlar:
        print(f"\n{len(sorunlar)} sorun:")
        for s in sorunlar:
            print(f"  {s}")
        raise SystemExit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
