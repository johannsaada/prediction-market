@echo off
rem Fetch the reports (data\*.html, Excel, data\reports) written by GitHub Actions. "pull.cmd db" also fetches the database.
cd /d "%~dp0"
for /f %%t in ('gh auth token -u johannsaada') do set GH_TOKEN=%%t
gh release download db -R johannsaada/prediction-market -p reports.zip -D data --clobber || exit /b 1
tar -xf data\reports.zip -C data && del data\reports.zip
if "%1"=="db" (
  gh release download db -R johannsaada/prediction-market -p markets.db.gz -D data --clobber || exit /b 1
  ".venv\Scripts\python.exe" -c "import gzip, shutil; shutil.copyfileobj(gzip.open('data/markets.db.gz'), open('data/markets.db', 'wb'))" && del data\markets.db.gz
)
echo ok
