@echo off
rem Gunun yayinini GitHub'da tetikler. Windows Gorev Zamanlayici bunu cagirir.
rem GitHub'in kendi zamanlayicisi saat tutmuyor (saatlerce geciktigi, hic
rem calismadigi oluyor); bu betik dukkandaki surekli acik bilgisayardan
rem dogru saatte tetikler. Yayin yine GitHub'da olur, kayit da orada islenir,
rem bu yuzden ayni sey iki kez yayinlanmaz (bkz. src/publish.py -> eksikler).
cd /d "%~dp0.."
echo [%date% %time%] tetikleniyor >> "%TEMP%\sifa-yayin.log"
gh workflow run yayin.yml -f deneme=false >> "%TEMP%\sifa-yayin.log" 2>&1
