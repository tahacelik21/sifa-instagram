"""Tek çalıştırmalık kontrol — ağ erişimi gerektirmez.

    python test_pipeline.py

Takvimi, temaları, zaman çizelgesini, HTML üretimini ve ses sentezini doğrular.
Gerçek TTS ve video kodlaması kapsam dışı (onlar `python -m src.build` ile test edilir).
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

from src import audio, render, scenes, themes
from src.build import caption, hashtags, load_calendar
from src.config import BOOKS, BRAND

SCENE_TYPES = {"hook", "concept", "point", "list", "compare", "quote", "stat", "book", "cta"}


def test_calendar():
    cal = load_calendar()
    n = len(cal)
    assert n % 30 == 0 and n >= 30, f"takvim 30'un katı olmalı, {n} var"
    assert sorted(cal) == list(range(1, n + 1)), "gün numaraları boşluksuz 1..N olmalı"

    books_used = 0
    for day, d in cal.items():
        for slot in ("post", "story"):
            assert slot in d, f"gün {day}: {slot} eksik"
            spec = d[slot]
            assert spec.get("scenes"), f"gün {day} {slot}: sahne yok"
            for i, s in enumerate(spec["scenes"]):
                assert s["type"] in SCENE_TYPES, f"gün {day} {slot} sahne {i}: bilinmeyen tip {s['type']}"
                if s.get("book"):
                    assert s["book"] in BOOKS, f"gün {day}: katalogda yok — {s['book']}"
                if s["type"] == "compare":
                    assert s.get("left") and s.get("right"), f"gün {day} {slot} sahne {i}: compare eksik"
                if s["type"] == "list":
                    assert s.get("items"), f"gün {day} {slot} sahne {i}: list boş"
            if spec.get("kind", "video") == "video":
                assert all(s.get("vo") for s in spec["scenes"]), f"gün {day} {slot}: vo eksik sahne var"
            else:
                assert all(s.get("dur") for s in spec["scenes"]), f"gün {day} {slot}: carousel'de dur eksik"
        assert d["post"].get("caption"), f"gün {day}: açıklama metni yok"
        if any(s.get("book") for s in d["post"]["scenes"]):
            books_used += 1

    # Her 30 günde 5-12 kitap önerisi — akış kitapla boğulmasın
    oran = books_used / n * 30
    assert 5 <= oran <= 12, f"kitap önerisi dengesi bozuk: {n} günde {books_used}"
    assert all(d["post"].get("tags") for d in cal.values()), "etiketsiz gün var"
    print(f"  takvim: {n} gün, {books_used} gün kitap önerili")


def test_themes():
    posts = [themes.pick(d) for d in range(1, 31)]
    assert all(posts[i] != posts[i + 1] for i in range(29)), "ardışık gün aynı temayı aldı"
    assert all(themes.pick(d) != themes.pick(d, "story") for d in range(1, 31)), "post/story teması çakıştı"
    assert len(set(posts)) >= 6, "tema çeşitliliği düşük"

    # 61. günden sonra kompozisyon: aynı görünüm 180 günde tekrar etmemeli
    uclu = [(t["name"], t["enter"]) for d in range(61, 181)
            for t in (themes.for_day(d, "post"), themes.for_day(d, "story"))]
    assert len(set(uclu)) == len(uclu), "kompozisyon tekrar etti"
    for d in range(61, 180):
        a, b = themes.for_day(d), themes.for_day(d + 1)
        assert (a["bg"], a["enter"]) != (b["bg"], b["enter"]), f"gün {d}-{d+1} aynı"
    # her 30 günlük blok farklı zeminlerle açılmalı
    acilis = {themes.for_day(d)["bg"] for d in (61, 91, 121, 151)}
    assert len(acilis) == 4, f"ay başları aynı zemine düşüyor: {acilis}"
    # şablonda tanımsız zemin kalmasın
    tpl = (pathlib.Path("src/templates/base.html.j2")).read_text(encoding="utf-8")
    for bg in themes.BGS:
        assert f".bg--{bg}" in tpl, f"şablonda yok: .bg--{bg}"
    for m in themes.MOTIONS:
        for k in ("enter", "text", "exit"):
            assert f"@keyframes {m[k]}" in tpl, f"şablonda yok: {m[k]}"

    v1, v2 = themes.variant("a"), themes.variant("b")
    assert v1 != v2 and themes.variant("a") == v1, "varyant deterministik değil"
    print(f"  temalar: 1-60 {len(set(posts))} sabit tema · 61+ "
          f"{len(themes.PALETTES)}×{len(themes.BGS)}×{len(themes.MOTIONS)} kompozisyon")


def test_timeline_and_html():
    cal = load_calendar()
    for day, d in cal.items():
        for slot, fmt in (("post", "post"), ("story", "story")):
            spec = d[slot]
            th = themes.resolve(spec.get("theme") or themes.pick(day, slot))
            brand = dict(BRAND, _theme_sfx=th["sfx"])
            tl = scenes.build(spec, brand, with_audio=False)

            t = 0.0
            for s in tl.scenes:
                assert abs(s["t0"] - t) < 1e-6, f"gün {day} {slot}: sahne başlangıcı kaymış"
                assert s["dur"] > 0
                t += s["dur"]
            assert abs(tl.total - t) < 1e-6

            html = render.build_html(tl, th, themes.variant(f"{day}{slot}"), fmt, brand, seed=day)
            assert "{{" not in html and "{%" not in html, f"gün {day} {slot}: şablon tam işlenmemiş"
            assert "window.seek" in html
            for s in tl.scenes:
                assert f'--t0:{s["t0"]}s' in html, f"gün {day} {slot}: sahne zamanı HTML'e geçmemiş"
    print(f"  zaman çizelgesi + HTML: {len(cal)*2} çıktı üretildi")


def test_cues():
    parts = scenes._chunks("Sarf kelimenin içini çözer. Nahiv ise cümledeki yerini belirler.")
    assert parts and all(len(p[0]) <= scenes.MAX_CUE + 12 for p in parts), parts
    srt = scenes.to_srt([{"t0": 0.0, "t1": 1.5, "text": "deneme"}])
    assert "00:00:00,000 --> 00:00:01,500" in srt, srt
    print(f"  altyazı: {len(parts)} satıra bölündü")


def test_audio():
    m = audio.Mixer(3.0)
    m.add_sfx(audio.ambience(3.0), 0, 0.1)
    m.add_sfx(audio.whoosh(), 0.3, 0.5)
    m.add_sfx(audio.impact(), 0.9, 0.5)
    m.add_sfx(audio.chime(), 1.5, 0.4)
    m.add_sfx(audio.riser(1.2), 1.6, 0.4)
    m.add_vo(np.sin(np.linspace(0, 400, audio.SR)).astype(np.float32) * 0.4, 1.0)
    out = m.render()
    assert np.isfinite(out).all(), "ses tasarımında NaN/inf"
    assert np.abs(out).max() <= 1.0, "kırpma riski"
    assert len(audio.to_wav_bytes(out)) > 44
    print(f"  ses: {len(out)/audio.SR:.1f} sn, tepe {np.abs(out).max():.2f}")


def test_caption():
    cal = load_calendar()
    c = caption(1, cal[1]["post"], "https://ornek")
    assert BRAND["handle"] in c and "https://ornek" in c and "#" in c
    # Instagram gönderi başına 5 etiketle sınırlı (Aralık 2025)
    for gun in (1, 7, 22, 30):
        t = hashtags(gun, cal[gun]["post"].get("tags"))
        assert len(t.split()) == 5, f"gün {gun}: {t}"
        assert len(set(t.split())) == 5, f"gün {gun} tekrar eden etiket: {t}"
    assert caption(1, cal[2]["post"], None).count("http") == 0, "kitapsız günde link çıkmamalı"
    print(f"  açıklama: {len(c)} karakter, {len(hashtags(1).split())} etiket")


def test_publish():
    """Yayın: gün hesabı, dosya seçimi, story'de açıklama olmaması."""
    import datetime
    import os
    os.environ.setdefault("MEDIA_BASE", "https://ornek.test/out")
    from src import publish

    bas = publish._plan()["baslangic"]
    assert publish.gun_for(bas) == 1, "başlangıç günü 1 olmalı"
    assert publish.gun_for(bas + datetime.timedelta(days=29)) == 30
    assert publish.url_for("gun-01/post.mp4") == "https://ornek.test/out/gun-01/post.mp4"

    cal = publish.load_calendar()
    video = publish._files(1, "post", cal[1]["post"])
    assert video == ["gun-01/post.mp4"], video
    karusel = next(d for d in cal if cal[d]["post"].get("kind") == "carousel")
    slaytlar = publish._files(karusel, "post", cal[karusel]["post"])
    assert len(slaytlar) >= 2 and all(f.endswith(".jpg") for f in slaytlar), slaytlar
    assert 2 <= len(slaytlar) <= 10, f"karusel 2-10 arası olmalı: {len(slaytlar)}"
    print(f"  yayın: gün hesabı tamam, karusel {karusel}. günde {len(slaytlar)} slayt")


def test_eksikler():
    """Güvenlik ağı: kayıtta olan tekrar çıkmıyor, kaçan yakalanıyor."""
    import datetime
    from src import publish

    bas = publish._plan()["baslangic"]
    utc = datetime.timezone.utc
    gercek = publish._yayinlananlar

    def sahne(kayit, gun, saat):
        publish._yayinlananlar = lambda: set(kayit)
        an = datetime.datetime.combine(bas + datetime.timedelta(days=gun - 1),
                                       datetime.time(saat), tzinfo=utc)
        return publish.eksikler(an)

    try:
        # 3. günün sabahı, hiçbir şey yayınlanmamış: 1-3 arası vakti geçen her şey
        assert sahne(set(), 3, 10) == [(1, "story"), (1, "post"),
                                       (2, "story"), (2, "post"), (3, "story")]
        # post'un vakti (16 UTC) gelmemişse listeye girmiyor
        assert (3, "post") not in sahne(set(), 3, 10)
        assert (3, "post") in sahne(set(), 3, 17)
        # kayıtta olan bir daha çıkmıyor
        assert sahne({"03-story"}, 3, 10) == [(1, "story"), (1, "post"),
                                              (2, "story"), (2, "post")]
        # PENCERE'den eskisi elde kalıyor — story 24 saatte düşüyor
        kacan = sahne(set(), 6, 20)
        assert min(g for g, _ in kacan) == 6 - publish.PENCERE, kacan
    finally:
        publish._yayinlananlar = gercek

    gercekten = publish.eksikler()
    print(f"  güvenlik ağı: pencere {publish.PENCERE} gün, şu an eksik {len(gercekten)}")




def test_katalog():
    """Meta feed'i: zorunlu sütunlar, tekrarlayan id yok, fiyat biçimi."""
    import collections
    import csv as _csv
    import re as _re
    from src import katalog

    yol = katalog.CIKTI
    assert yol.exists(), "out/katalog.csv yok — python -m src.katalog"
    satir = list(_csv.DictReader(yol.open(encoding="utf-8")))
    assert len(satir) >= 60, f"feed fazla kısa: {len(satir)}"
    assert list(satir[0]) == katalog.SUTUNLAR, list(satir[0])

    for alan in ("id", "title", "description", "availability", "price", "link",
                 "image_link", "brand"):
        bos = [s["id"] for s in satir if not s[alan]]
        assert not bos, f"{alan} boş: {bos[:3]}"

    tekrar = [k for k, v in collections.Counter(s["id"] for s in satir).items() if v > 1]
    assert not tekrar, f"tekrarlayan id: {tekrar}"

    for s in satir:
        assert _re.fullmatch(r"\d+\.\d{2} [A-Z]{3}", s["price"]), s["price"]
        assert s["availability"] in ("in stock", "out of stock"), s["availability"]
        assert s["link"].startswith("https://"), s["link"]
        assert "no-image" not in s["image_link"], f"vekil görsel: {s['id']}"

    # item_group_id yalnız gerçek varyant çiftlerinde dolu olmalı
    grup = collections.Counter(s["item_group_id"] for s in satir if s["item_group_id"])
    kotu = {g: n for g, n in grup.items() if n != 2}
    assert not kotu, f"varyant grubu 2 olmalı: {kotu}"

    stoksuz = sum(1 for s in satir if s["availability"] == "out of stock")
    print(f"  katalog: {len(satir)} ürün, {len(grup)} varyant çifti, {stoksuz} stokta değil")


if __name__ == "__main__":
    for fn in (test_calendar, test_themes, test_timeline_and_html, test_cues, test_audio, test_caption, test_publish, test_eksikler, test_katalog):
        print(f"{fn.__name__} …")
        fn()
    print("\nhepsi geçti.")
