"""Faz 1 reklam görsellerini üretir (konsept 2 ve 3).

Konsept 1 ve 4 katalog reklamı olarak çalışıyor; ürün fotoğrafını Meta
feed'den kendisi alıyor, ek kreatif gerekmiyor. 2 ve 3'ün başlığı sabit
olduğu için tek kare görsel gerekiyor — bunlar onlar.

    python -m src.reklam_gorsel            # out/reklam/ altına üret
    python -m src.reklam_gorsel --tek sira # yalnız biri

Ölçüler: 1:1 (1080×1080) her yerleşimde çalışır, 4:5 (1080×1350) akışta
daha çok yer kaplar. İkisi de üretiliyor, Ads Manager'da ikisi birden
yüklenebiliyor.

Görseldeki metin bilerek az: Meta metin ağırlıklı görsellerin yayınını
kısıyor. Başlık ve birincil metin reklamın kendi alanlarında duruyor
(bkz. REKLAM-METINLERI.md), görselde tekrarlanmıyor.
"""
from __future__ import annotations

import argparse
import pathlib
import sys

import yaml
from playwright.sync_api import sync_playwright

from .config import ASSETS, CACHE, ROOT
from .render import CHROME_ARGS

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

CIKTI = ROOT / "out" / "reklam"
OLCULER = {"1x1": (1080, 1080), "4x5": (1080, 1350)}

BRAND = yaml.safe_load((ROOT / "brand.yaml").read_text(encoding="utf-8"))
C = BRAND["colors"]

# Sarf ve nahiv basamakları. Türkçe okunuşla yazılıyor: kataloğun dışındaki
# Arapça yazımları buraya elle girmek hareke hatası riski taşıyor.
SARF = ["Emsile", "Binâ", "Maksûd", "İzzî"]
NAHIV = ["Âcurrûmiyye", "Kâfiye", "Molla Câmî"]

# Sarfın en bilinen çekim üçlüsü; her Emsile nüshasında bu kalıpla açılır.
CEKIM = "نَصَرَ · يَنْصُرُ · نَصْرًا"

ORTAK = """
<link rel="stylesheet" href="{assets}/fonts/fonts.css">
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:{W}px;height:{H}px;overflow:hidden}}
body{{
  font-family:'Inter',system-ui,sans-serif;
  background:
    radial-gradient(120% 90% at 50% -10%, {bordo} 0%, {bordo_koyu} 68%),
    {bordo_koyu};
  color:{samua};display:flex;flex-direction:column;
  -webkit-font-smoothing:antialiased;
}}
/* Şamua kâğıt dokusu — çok hafif, baskı hissi için */
body::before{{content:"";position:absolute;inset:0;pointer-events:none;
  background-image:
    radial-gradient({altin}14 1px, transparent 1.4px),
    radial-gradient({samua}0a 1px, transparent 1.2px);
  background-size:7px 7px, 11px 11px;background-position:0 0, 3px 5px;
  opacity:.5}}
.cerceve{{position:absolute;inset:{pad}px;border:2px solid {altin}3d;
  border-radius:4px;pointer-events:none}}
.marka{{position:absolute;left:0;right:0;bottom:{markaB}px;text-align:center;
  font-size:{f26}px;letter-spacing:.24em;text-transform:uppercase;
  color:{altin};opacity:.88;font-weight:500}}
.ic{{flex:1;display:flex;flex-direction:column;justify-content:center;
  align-items:center;padding:{pad2}px;position:relative;z-index:2}}
</style>
"""

SIRA = """
<style>
.ustluk{{font-family:'Playfair Display',serif;font-size:{f40}px;color:{altin};
  letter-spacing:.16em;text-transform:uppercase;margin-bottom:{g44}px;opacity:.9}}
.merdiven{{display:flex;flex-direction:column;gap:{g20}px;width:100%;
  max-width:{kol}px}}
.basamak{{display:flex;align-items:center;gap:{g24}px;
  font-family:'Playfair Display',serif}}
.nokta{{width:{d}px;height:{d}px;border-radius:50%;flex:0 0 auto;
  display:flex;align-items:center;justify-content:center;
  font-family:'Inter',sans-serif;font-size:{f30}px;font-weight:600}}
/* Tamamlanan basamaklar: içi dolu, soluk */
.bitti .nokta{{background:{altin}2e;color:{altin};border:1.5px solid {altin}59}}
.bitti .ad{{font-size:{f52}px;color:{samua};opacity:.58;font-weight:500}}
/* Sıradaki basamak: vurgulu */
.sirada .nokta{{background:{altin};color:{bordo_koyu};
  box-shadow:0 0 0 {ring}px {altin}26}}
.sirada .ad{{font-size:{f76}px;color:{samua};font-weight:700}}
.sirada .etiket{{font-family:'Inter',sans-serif;font-size:{f26}px;
  letter-spacing:.2em;text-transform:uppercase;color:{altin};
  margin-top:{g8}px;font-weight:600}}
.ayrim{{display:flex;align-items:center;gap:{g18}px;margin:{g30}px 0;
  color:{altin};opacity:.75}}
.ayrim span{{font-family:'Inter',sans-serif;font-size:{f24}px;
  letter-spacing:.22em;text-transform:uppercase;white-space:nowrap}}
.ayrim i{{flex:1;height:1px;background:{altin}5c}}
.sonrasi{{display:flex;gap:{g22}px;margin-top:{g26}px;opacity:.5;
  font-family:'Playfair Display',serif;font-size:{f34}px;color:{samua}}}
.sonrasi em{{font-style:normal;color:{altin};opacity:.8}}
</style>
<div class="cerceve"></div>
<div class="ic">
  <div class="ustluk">Sarf</div>
  <div class="merdiven">{bittiler}
    <div class="ayrim"><i></i><span>Nahiv</span><i></i></div>
    <div class="basamak sirada">
      <div class="nokta">5</div>
      <div>
        <div class="ad">{sirada}</div>
        <div class="etiket">Sıradaki metin</div>
      </div>
    </div>
  </div>
  <div class="sonrasi">{sonrasi}</div>
</div>
<div class="marka">Şifa Yayınevi</div>
"""

SADAKAT = """
<style>
.cekim{{font-family:'Amiri',serif;direction:rtl;font-size:{far}px;
  line-height:1.72;color:{samua};font-weight:700;text-align:center;
  margin-bottom:{g54}px}}
/* Hareke vurgusu: altın bir taban çizgisi harekelerin okunduğu yeri gösteriyor */
.cekim-sarma{{position:relative}}
.cekim-sarma::after{{content:"";position:absolute;left:8%;right:8%;
  bottom:{g30}px;height:2px;
  background:linear-gradient(90deg,transparent,{altin}8a 18%,{altin}8a 82%,transparent)}}
.hasiye{{width:100%;max-width:{kol}px;border-left:2px solid {altin}4d;
  padding-left:{g26}px;margin-bottom:{g54}px;text-align:left}}
.hasiye-baslik{{font-size:{f24}px;letter-spacing:.2em;text-transform:uppercase;
  color:{altin};margin-bottom:{g14}px;font-weight:600}}
.hasiye-satir{{height:{hs}px;background:{samua};opacity:.17;border-radius:2px;
  margin-bottom:{g10}px}}
.hasiye-satir:nth-child(3){{width:88%}}
.hasiye-satir:nth-child(4){{width:62%}}
.nitelik{{display:flex;gap:{g40}px;align-items:center;
  font-family:'Playfair Display',serif;font-size:{f44}px;color:{samua}}}
.nitelik b{{font-weight:700}}
.nitelik i{{width:{d2}px;height:{d2}px;border-radius:50%;background:{altin};
  opacity:.85;display:inline-block}}
</style>
<div class="cerceve"></div>
<div class="ic">
  <div class="cekim-sarma"><div class="cekim">{cekim}</div></div>
  <div class="hasiye">
    <div class="hasiye-baslik">Haşiye</div>
    <div class="hasiye-satir"></div>
    <div class="hasiye-satir"></div>
    <div class="hasiye-satir"></div>
  </div>
  <div class="nitelik">
    <b>Harekeli</b><i></i><b>Haşiyeli</b><i></i><b>Dikişli</b>
  </div>
</div>
<div class="marka">Şifa Yayınevi</div>
"""


def _olcek(W: int, H: int) -> dict:
    """Ölçüye göre piksel değerleri. 1080 genişlik taban."""
    k = W / 1080
    dikey = H / 1080                      # 4:5'te dikeyde daha çok yer var
    px = lambda v: round(v * k)
    return dict(
        W=W, H=H, pad=px(40), pad2=px(96), markaB=px(74), kol=px(760),
        d=px(54), d2=px(10), ring=px(9), hs=px(9),
        f24=px(24), f26=px(26), f30=px(30), f34=px(34), f40=px(40),
        f44=px(44), f52=px(52), f76=px(76), far=px(96 if dikey > 1.1 else 84),
        g8=px(8), g10=px(10), g14=px(14), g18=px(18), g20=px(20), g22=px(22),
        g24=px(24), g26=px(26), g30=px(30), g40=px(40), g44=px(44), g54=px(54),
        bordo=C["bordo"], bordo_koyu=C["bordo_koyu"], altin=C["altin"],
        samua=C["samua"], assets=ASSETS.as_uri(),
    )


def _html(konsept: str, W: int, H: int) -> str:
    o = _olcek(W, H)
    govde = ORTAK.format(**o)
    if konsept == "sira":
        bittiler = "".join(
            f'<div class="basamak bitti"><div class="nokta">{i+1}</div>'
            f'<div class="ad">{ad}</div></div>'
            for i, ad in enumerate(SARF))
        sonrasi = "".join(
            f'<span>{ad}</span>' + ('<em>·</em>' if i < len(NAHIV[1:]) - 1 else '')
            for i, ad in enumerate(NAHIV[1:]))
        govde += SIRA.format(bittiler=bittiler, sirada=NAHIV[0],
                             sonrasi=sonrasi, **o)
    else:
        govde += SADAKAT.format(cekim=CEKIM, **o)
    # lang="tr" şart: CSS text-transform:uppercase Türkçe kuralını ancak
    # dil belirtilince uyguluyor. Yoksa "Şifa" → "ŞIFA" oluyor, "ŞİFA" değil.
    return f"<!doctype html><html lang='tr'><meta charset='utf-8'>{govde}"


def uret(konseptler: list[str]) -> list[pathlib.Path]:
    CIKTI.mkdir(parents=True, exist_ok=True)
    yollar = []
    with sync_playwright() as pw:
        tarayici = pw.chromium.launch(args=CHROME_ARGS)
        for k in konseptler:
            for ad, (W, H) in OLCULER.items():
                hp = CACHE / "reklam" / f"{k}-{ad}.html"
                hp.parent.mkdir(parents=True, exist_ok=True)
                hp.write_text(_html(k, W, H), encoding="utf-8")
                sayfa = tarayici.new_page(viewport={"width": W, "height": H},
                                          device_scale_factor=1)
                sayfa.goto(hp.as_uri())
                sayfa.wait_for_timeout(600)          # font yüklenmesi
                p = CIKTI / f"{k}-{ad}.jpg"
                sayfa.screenshot(path=str(p), type="jpeg", quality=94)
                sayfa.close()
                yollar.append(p)
                print(f"  {p.relative_to(ROOT)}  {W}×{H}  "
                      f"{p.stat().st_size/1024:.0f} KB")
        tarayici.close()
    return yollar


def main(argv=None):
    ap = argparse.ArgumentParser(description="Faz 1 reklam görsellerini üretir")
    ap.add_argument("--tek", choices=["sira", "sadakat"], help="yalnız bir konsept")
    a = ap.parse_args(argv)
    uret([a.tek] if a.tek else ["sira", "sadakat"])


if __name__ == "__main__":
    main(sys.argv[1:])
