@echo off
rem Gunun yayinini GitHub'da tetikler. Windows Gorev Zamanlayici bunu cagirir.
rem
rem GitHub'in kendi zamanlayicisi saat tutmuyor (1-11 saat geciktigi, bir gun
rem hic calismadigi goruldu). Saati dukkandaki surekli acik bilgisayar tutuyor.
rem Yayin yine GitHub'da olur, kayit da orada islenir; bu yuzden ayni sey iki
rem kez yayinlanmaz (bkz. src/publish.py -> eksikler).
rem
rem Bu dosya depodan bagimsiz calisir: nereye kopyalanirsa oradan is gorur.
rem Tek sart, o bilgisayarda gh kurulu ve 'gh auth login' yapilmis olmali.
echo [%date% %time%] tetikleniyor >> "%TEMP%\sifa-yayin.log"
gh workflow run yayin.yml -R tahacelik21/sifa-instagram -f deneme=false >> "%TEMP%\sifa-yayin.log" 2>&1
