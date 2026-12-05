"""O günün post + story içeriğini Instagram'a yayınlar.

Instagram medyayı kendi sunucusuyla indiriyor — dosyaların herkese açık bir
HTTPS adresinde durması gerekiyor (MEDIA_BASE). Doğrudan dosya yükleme yalnız
Facebook Login for Business kuran uygulamalara açık, bu yüzden kullanmıyoruz.

    python -m src.publish                         # vakti gelmiş, yayınlanmamış ne varsa
    python -m src.publish --slot post --deneme    # hiçbir şey yayınlamaz, kontrol eder
    python -m src.publish --slot post
    python -m src.publish --slot story --gun 3
    python -m src.publish --eksikler              # neyin kaçtığını listele

GitHub Actions zamanlanmış işleri saatinde çalıştırmayı garanti etmiyor; saatlerce
gecikiyor, bazen hiç çalışmıyor. Bu yüzden her yayın content/yayinlandi.txt'ye
kaydediliyor, iş günde dört kez tetikleniyor ve her çalıştırma kaydı okuyup eksik
kalanı tamamlıyor. Kayıt aynı şeyin iki kez yayınlanmasını da engelliyor.

Gerekli ortam değişkenleri (.env ya da GitHub Secrets):
    IG_USER_ID    Instagram profesyonel hesabının kimliği
    IG_TOKEN      sistem kullanıcı token'ı (SUAT) — süresi dolmaz
    MEDIA_BASE    out/ klasörünün herkese açık kök adresi, sonunda / olmadan
"""
from __future__ import annotations

import argparse
import os
import pathlib
import sys
import time
from datetime import date, datetime, timezone

import requests
import yaml

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

# Not: bilerek src'nin geri kalanını import etmiyoruz — yayın makinesinde
# yalnız requests + pyyaml kurulu olsun yeter, playwright/ffmpeg gerekmiyor.
ROOT = pathlib.Path(__file__).resolve().parent.parent
CONTENT, OUT = ROOT / "content", ROOT / "out"


# Yayın kaydı: "04-story 18021820808953113 2026-12-04T17:47Z" satırları.
# Ekleme yapılan bir dosya — iki çalıştırma aynı anda yazsa bile git çakışmıyor.
KAYIT = CONTENT / "yayinlandi.txt"
PENCERE = 2                            # en çok kaç gün geriye telafi edilir
SAAT = {"story": 9, "post": 16}        # slotun vakti (UTC) — cron saatleriyle aynı


def load_calendar() -> dict[int, dict]:
    data = yaml.safe_load((CONTENT / "calendar.yaml").read_text(encoding="utf-8"))
    return {int(d["day"]): d for d in data["days"]}

# Unified login kurulumunda istekler graph.facebook.com'a gider; Instagram login
# kurulumunda graph.instagram.com'a. IG_API ile değiştirilebilir.
API = os.environ.get("IG_API", "https://graph.facebook.com/v27.0")
TIMEOUT = 60


# ------------------------------------------------------------------ yardımcılar
def _dotenv() -> None:
    """Yerelde .env'i oku. GitHub Actions'ta dosya yok, değişkenler ortamdan gelir."""
    f = ROOT / ".env"
    if not f.exists():
        return
    for line in f.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, _, v = line.partition("=")
            os.environ.setdefault(k.strip(), v.strip().strip("'\""))


def _env(name: str) -> str:
    _dotenv()
    v = os.environ.get(name, "").strip()
    if not v:
        raise SystemExit(f"{name} tanımlı değil — .env dosyasına ya da GitHub Secrets'a ekle.")
    return v


def _call(method: str, path: str, **params) -> dict:
    params["access_token"] = _env("IG_TOKEN")
    r = requests.request(method, f"{API}/{path}", params=params, timeout=TIMEOUT)
    try:
        data = r.json()
    except ValueError:
        raise SystemExit(f"Instagram beklenmedik cevap verdi ({r.status_code}): {r.text[:300]}")
    if "error" in data:
        e = data["error"]
        raise SystemExit(f"Instagram hatası: {e.get('message')} "
                         f"(kod {e.get('code')}, {e.get('error_user_msg', '')})".strip())
    return data


def _plan() -> dict:
    return yaml.safe_load((CONTENT / "yayin.yaml").read_text(encoding="utf-8"))


def gun_for(today: date) -> int:
    """Takvimin kaçıncı günündeyiz — yayin.yaml'daki başlangıç tarihine göre."""
    return (today - _plan()["baslangic"]).days + 1


def url_for(rel: str) -> str:
    """out/ altındaki bir dosyanın herkese açık adresi."""
    return f"{_env('MEDIA_BASE').rstrip('/')}/{rel.replace(os.sep, '/')}"


def _files(day: int, slot: str, spec: dict) -> list[str]:
    """Yayınlanacak dosyaların out/ köküne göre yolları."""
    d = f"gun-{day:02d}"
    if spec.get("kind", "video") == "carousel":
        slides = sorted((OUT / d / slot).glob("*.jpg"))
        if not slides:
            raise SystemExit(f"{d}/{slot}/ içinde jpg yok — önce içeriği üret.")
        return [f"{d}/{slot}/{p.name}" for p in slides]
    return [f"{d}/{slot}.mp4"]


def _caption(day: int) -> str:
    p = OUT / f"gun-{day:02d}" / "aciklama.txt"
    return p.read_text(encoding="utf-8").strip() if p.exists() else ""


# ------------------------------------------------------------------ yayın akışı
def _container(**params) -> str:
    return _call("POST", f"{_env('IG_USER_ID')}/media", **params)["id"]


def _bekle(cid: str, label: str = "") -> None:
    """Konteyner hazır olana kadar bekle. Doküman: dakikada bir, en fazla 5 dakika."""
    for _ in range(30):
        st = _call("GET", cid, fields="status_code,status").get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            detay = _call("GET", cid, fields="status").get("status", "")
            raise SystemExit(f"Konteyner {label} {st}: {detay}")
        time.sleep(10)
    raise SystemExit(f"Konteyner {label} 5 dakikada hazır olmadı.")


def _yayinla(cid: str) -> str:
    return _call("POST", f"{_env('IG_USER_ID')}/media_publish", creation_id=cid)["id"]


def _yayinlananlar() -> set[str]:
    if not KAYIT.exists():
        return set()
    satir = KAYIT.read_text(encoding="utf-8").splitlines()
    return {s.split()[0] for s in satir if s.strip() and not s.startswith("#")}


def _kaydet(day: int, slot: str, mid: str) -> None:
    with KAYIT.open("a", encoding="utf-8") as f:
        damga = f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%MZ}"
        print(f"{day:02d}-{slot} {mid} {damga}", file=f)


def eksikler(now: datetime | None = None) -> list[tuple[int, str]]:
    """Vakti geçmiş ama yayınlanmamış slotlar, en eskisi başta.

    PENCERE günden eskisine bakılmıyor: story 24 saatte düşüyor, bir haftalık
    gecikmeyle yayınlamanın anlamı yok. Onlar elle yayınlanır."""
    now = now or datetime.now(timezone.utc)
    var, cal, bugun = _yayinlananlar(), load_calendar(), gun_for(now.date())
    kacan = []
    for gun in range(max(1, bugun - PENCERE), bugun + 1):
        if gun not in cal:
            continue
        for slot in ("story", "post"):
            if f"{gun:02d}-{slot}" in var:
                continue
            if gun == bugun and now.hour < SAAT[slot]:
                continue                       # vakti henüz gelmemiş
            kacan.append((gun, slot))
    return kacan


def publish(day: int, slot: str, deneme: bool = False, kap: bool = False) -> str | None:
    cal = load_calendar()
    if day not in cal:
        raise SystemExit(f"Takvimde {day}. gün yok — takvim 1-{max(cal)} arası.")
    spec = cal[day][slot]
    rels = _files(day, slot, spec)
    caption = "" if slot == "story" else _caption(day)   # story'de açıklama desteklenmiyor

    print(f"gün {day:02d} · {slot} · {spec.get('kind', 'video')} · {len(rels)} dosya")
    for rel in rels:
        print("   ", url_for(rel))

    if deneme:
        for rel in rels:
            r = requests.head(url_for(rel), timeout=TIMEOUT, allow_redirects=True)
            boyut = int(r.headers.get("content-length", 0)) / 1e6
            durum = "açık" if r.ok else f"ERİŞİLEMEDİ ({r.status_code})"
            print(f"    {durum}  {boyut:.1f} MB  {r.headers.get('content-type', '?')}")
        if caption:
            print(f"    açıklama: {len(caption)} karakter, {caption.count('#')} etiket")
        return None

    if slot == "story":
        cid = _container(media_type="STORIES", video_url=url_for(rels[0]))
    elif len(rels) > 1:  # karusel
        kids = []
        for rel in rels:
            k = _container(image_url=url_for(rel), is_carousel_item="true")
            _bekle(k, rel)
            kids.append(k)
        cid = _container(media_type="CAROUSEL", children=",".join(kids), caption=caption)
    else:
        cid = _container(media_type="REELS", video_url=url_for(rels[0]), caption=caption)

    _bekle(cid, slot)
    if kap:
        # Konteyner hazır ama yayınlanmıyor; 24 saat sonra kendiliğinden siliniyor.
        print(f"  Meta medyayı indirdi ve kabul etti (konteyner {cid}) — yayınlanmadı")
        return None
    mid = _yayinla(cid)
    _kaydet(day, slot, mid)
    # Kısa kodu Instagram veriyor, medya kimliğinden türetilemiyor — sorup yazıyoruz.
    link = _call("GET", mid, fields="permalink").get("permalink", "")
    print(f"  yayınlandı → {link or f'media id {mid}'}")
    return mid




def main(argv=None):
    ap = argparse.ArgumentParser(description="Günün içeriğini Instagram'a yayınlar")
    ap.add_argument("--slot", choices=["post", "story"])
    ap.add_argument("--gun", type=int, help="belirtilmezse yayin.yaml'daki tarihten hesaplanır")
    ap.add_argument("--deneme", action="store_true", help="yayınlama, sadece dosyaları kontrol et")
    ap.add_argument("--kap", action="store_true",
                    help="konteyner oluştur ama yayınlama — medya kabul ediliyor mu diye bak")
    ap.add_argument("--hesap", action="store_true",
                    help="token ve hesap kimliği doğru mu, tek istekle kontrol et")
    ap.add_argument("--eksikler", action="store_true",
                    help="vakti geçmiş ama yayınlanmamış ne varsa listele, yayınlama")
    a = ap.parse_args(argv)

    if a.eksikler:
        kacan = eksikler()
        for g, s in kacan:
            print(f"{g:02d}-{s}")
        if not kacan:
            print("eksik yok")
        return
    if a.hesap:
        d = _call("GET", _env("IG_USER_ID"), fields="username,name,followers_count")
        print(f"bağlantı tamam → @{d.get('username')} ({d.get('name', '')}), "
              f"{d.get('followers_count', '?')} takipçi")
        return
    gun = a.gun or gun_for(date.today())
    if gun < 1:
        print(f"Yayın {_plan()['baslangic']} tarihinde başlıyor, henüz erken.")
        return
    if gun > max(load_calendar()):
        print(f"Takvim {max(load_calendar())}. günde bitti — content/calendar.yaml'a yeni gün ekle.")
        return

    if a.slot:                                  # elle: tam olarak isteneni yayınla
        publish(gun, a.slot, deneme=a.deneme, kap=a.kap)
        return

    # Otomatik: kaydı oku, vakti geçmiş ama çıkmamış ne varsa sırayla yayınla.
    kacan = eksikler()
    if not kacan:
        print(f"gün {gun:02d} · yayınlanacak yeni bir şey yok")
        return
    for g, s in kacan:
        publish(g, s, deneme=a.deneme, kap=a.kap)


if __name__ == "__main__":
    main(sys.argv[1:])
