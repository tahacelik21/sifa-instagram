@echo off
rem Gunun yayinini GitHub'da tetikler. Windows Gorev Zamanlayici bunu cagirir.
rem
rem GitHub'in kendi zamanlayicisi saat tutmuyor (1-11 saat geciktigi, bir gun
rem hic calismadigi goruldu). Saati bu bilgisayar tutuyor. Yayin yine GitHub'da
rem olur, kayit da orada islenir; bu yuzden ayni sey iki kez yayinlanmaz
rem (bkz. src/publish.py -> eksikler).
rem
rem 13 Aralik 2026: gorev calisti ama gh "error connecting to api.github.com"
rem dedi ve o gun hicbir sey yayinlanmadi. Bir saniyelik ag kesintisi butun
rem gunu goturuyordu. Bu yuzden 5 kez, birer dakika arayla deneniyor.
rem Fazladan deneme zararsiz: yayinlanmis olan tekrar yayinlanmaz.
rem
rem Bu dosya depodan bagimsiz calisir: nereye kopyalanirsa oradan is gorur.
rem Tek sart, o bilgisayarda gh kurulu ve 'gh auth login' yapilmis olmali.

setlocal
set DENEME=0

:yeniden
set /a DENEME+=1
echo [%date% %time%] tetikleniyor (deneme %DENEME%) >> "%TEMP%\sifa-yayin.log"
gh workflow run yayin.yml -R tahacelik21/sifa-instagram -f deneme=false >> "%TEMP%\sifa-yayin.log" 2>&1
if not errorlevel 1 goto bitti
if %DENEME% GEQ 5 goto pes

rem timeout komutu gorev zamanlayicinin altinda stdin yonlendirmesi yuzunden
rem patliyor; ping her kosulda calisiyor.
ping -n 61 127.0.0.1 >nul
goto yeniden

:pes
echo [%date% %time%] 5 denemenin hepsi basarisiz, bugun yayin yok >> "%TEMP%\sifa-yayin.log"
exit /b 1

:bitti
echo [%date% %time%] tamam >> "%TEMP%\sifa-yayin.log"
exit /b 0
