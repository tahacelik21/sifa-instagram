# Bilgi kontrolü — 1-120. günler

3 Aralık 2026'da üretilmiş bütün içerik tarandı. Kontrol edilen başlıklar:
sayısal iddialar, âyet/hadis alıntıları, müellif-eser atıfları, Arapça
örnekler ve harekeleri, kesin hüküm bildiren tarihsel ifadeler.

**Sonuç: 6 düzeltme.** Dördü hata, ikisi dayanağı zayıf ifade.

---

## Düzeltilen hatalar

### 1. Gün 2 — Emsile-i muhtelife sayısı · YAYINDAYDI
"35 ayrı çekim" yazıyordu. **Doğrusu 24 sîga** (13 fiil, 11 isim).
35 el-Binâ'nın bâb sayısı; iki metnin sayıları karışmış.
Hem karusel slaytında hem açıklama metnindeydi.

Gönderi 2 Aralık'ta yayımlanmıştı; silinip düzeltilmiş hâli yeniden
paylaşıldı (3 Aralık).

### 2. Gün 23 — hemze yazımı
`إِسْتَفْعَلَ` ve `إِسْتَغْفَرَ` hemze-i kat' ile yazılmıştı.
İstif'âl bâbı **vasıl hemzesiyle** başlar: `اِسْتَفْعَلَ`, `اِسْتَغْفَرَ`.

### 3. Gün 72 — nasb örneği görünen fetha göstermiyordu
Örnek `لَنْ أَنْسَى` idi ve "sonu fetha oldu" deniyordu. Nâkıs fiilde
fetha **takdîrîdir**, görünmez — örnek anlatılan kaideyi göstermiyordu.
`لَنْ أَكْتُبَ` ile değiştirildi.

### 4. Gün 80 — mastar-ı mîmî vezni
`مَضْرِب` yazılmıştı. Mastar-ı mîmî **مَفْعَل** veznindedir: `مَضْرَب`.
`مَضْرِب` bu kökte ism-i mekân olur.

---

## Düzeltilen eksik/zayıf ifadeler

### 5. Gün 20 — harf-i cer sayısı
"17 harf" yazıyordu. 17 yanlış değil ama **Basra ekolünün çekirdek
listesi**; Türkçe kaynakların yaygın sayımı 20, bazı eserlerde 21.
20'ye çekildi, varyasyon sahnenin içinde belirtildi.

### 6. Gün 94 — müellif eksikti
el-Belâgatü'l-Vâdıha yalnız Ali Cârim'e atfedilmişti.
Mustafa Emîn ile **ortak eserdir**; ikinci müellif eklendi.

### Ayrıca yumuşatılanlar
- **Gün 10:** "Her dilde olduğu gibi en temel fiil" — dillerarası genelleme,
  dayanağı yok. "Anlamı en genel fiillerden biri" oldu.
- **Gün 112:** "Kadılar ona göre hüküm verdi" — "Mahkemelerde başvurulan
  ana kaynaklardan biriydi" oldu.

---

## Kontrol edilip doğru bulunanlar

**Âyetler (2/2 doğru)**
- Tâhâ 114 — `وَقُلْ رَبِّ زِدْنِي عِلْمًا`
- Yûsuf 2 — `إِنَّا أَنْزَلْنَاهُ قُرْآنًا عَرَبِيًّا`

**Müellif-eser atıfları (17/17 doğru)**
et-Tasrîfu'l-İzzî → Zencânî · Kavâidü'l-İ'râb ve Katru'n-Nedâ → İbn Hişâm
(ikincisinin şerhi de kendisinin) · Molla Câmî → Abdurrahman Câmî'nin
Kâfiye şerhi, el-Fevâidü'z-Ziyâiyye · Avâmilân → Birgivî ve Cürcânî ·
Tuhfetü's-Seniyye → Âcurrûmiyye şerhi · Muhtasarü'l-Meânî → Teftâzânî'nin
Telhîs şerhi · Nûru'l-Îzâh ve şerhi Merâkı'l-Felâh → ikisi de Şürünbülâlî ·
Halebî Sagîr ve Mültekâ → İbrâhim Halebî · el-Lübâb → Meydânî'nin Kudûrî
şerhi · Mecmau'l-Enhur → Şeyhîzâde'nin Mültekâ şerhi.

**Sayısal iddialar (13 tanesi; 11'i doğru çıktı)**
el-Binâ 35 bâb · sülâsî mezîd 12 bâb · mef'ûl 5 çeşit · sıfat 4 uyum ·
belâgat 3 dal · âmil 4 etki · mâ 5 görev · teşbih 4 unsur ·
mübalağa 5 vezin · müenneslik 3 alamet · sayı temyizinde 3 kaide.

**Arapça örnekler (349 sahne tarandı)**
İ'râb örnekleri, nevâsıh, mef'ûller, hâl-temyiz, istisnâ, izâfet, tevâbi',
nidâ, illetli fiiller, i'lâl-idgam, kalıplar, gayr-i munsarif, esmâ-i hamse,
tesniye-cemî, belâgat örnekleri. Üçü dışında hepsi doğru harekeli ve
anlatılan kaideyi doğru gösteriyor.

---

## Bundan sonra

Sayısal ve tarihsel iddialar yazılırken kaynak teyidi yapılıyor.
Yeni içerik eklendiğinde aynı tarama tekrarlanmalı:

```bash
python -m src.plan --kontrol
python test_pipeline.py
```

Bu ikisi yapıyı denetler, bilgi doğruluğunu denetlemez — onun için
içeriğin gözden geçirilmesi gerekir.
