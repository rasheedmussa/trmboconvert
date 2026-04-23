# TemboConvert

TemboConver ni desktop app ya Windows kwa batch video compression. Inachagua folder lenye video, inaonyesha taarifa za kila file, kisha inatumia FFmpeg ku-convert video zote kwenda MP4 zikiwa na majina `1.mp4`, `2.mp4`, `3.mp4` na kuendelea.

## Folder Structure

```text
trmboconvert/
  main.py
  requirements.txt
  README.md
  temboconver/
    __init__.py
    app.py
    converter.py
    formatting.py
    models.py
    video_tools.py
```

## Requirements

- Windows 10/11
- Python 3.10 au mpya zaidi
- FFmpeg na FFprobe zikiwa kwenye `PATH`

## Install Python Dependencies

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Install FFmpeg On Windows

Njia rahisi:

1. Fungua https://www.gyan.dev/ffmpeg/builds/
2. Download `ffmpeg-release-essentials.zip`
3. Extract ZIP, kwa mfano kwenye `C:\ffmpeg`
4. Ongeza folder hii kwenye Windows `PATH`:

```text
C:\ffmpeg\bin
```

5. Funga na fungua upya PowerShell, kisha hakiki:

```powershell
ffmpeg -version
ffprobe -version
```

Kama commands zote zinaonyesha version, TemboConver iko tayari kutumia FFmpeg.

## Run App

```powershell
python main.py
```

Ndani ya app:

1. Bonyeza `Select Input Folder`
2. Chagua folder lenye video
3. Bonyeza `Select Output Folder`
4. Chagua compression mode:
   - `High Quality`: file size hupungua kwa kiasi, quality inabaki juu zaidi
   - `Balanced`: chaguo la kawaida kwa size na quality
   - `Small Size`: size ndogo zaidi, quality inaweza kupungua zaidi
5. Bonyeza `Start Conversion`

Output itahifadhiwa kama `1.mp4`, `2.mp4`, `3.mp4` ndani ya output folder.

## Build Windows .exe

Kwanza hakikisha virtual environment imewashwa na dependencies zimewekwa:

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Kisha tengeneza `.exe`:

```powershell
pyinstaller --noconfirm --onefile --windowed --name TemboConver main.py
```

File la mwisho litakuwa:

```text
dist\TemboConver.exe
```

Muhimu: `.exe` bado linahitaji `ffmpeg.exe` na `ffprobe.exe` zipatikane kwenye `PATH`. Kama unataka app ibebe FFmpeg ndani yake, unaweza kuweka `ffmpeg.exe` na `ffprobe.exe` karibu na `TemboConver.exe`, kisha kuongeza support ya bundled binaries kwenye code.

App pia inaweza kusoma `ffmpeg.exe` na `ffprobe.exe` kama ziko kwenye folder ileile na `TemboConver.exe`, au ndani ya subfolder `bin`.

Mfano wa ku-build `.exe` ikiwa umeweka binaries kwenye `bin\ffmpeg.exe` na `bin\ffprobe.exe`:

```powershell
pyinstaller --noconfirm --onefile --windowed --name TemboConver --add-binary "bin\ffmpeg.exe;." --add-binary "bin\ffprobe.exe;." main.py
```

## Notes

- App inaendelea na video inayofuata hata kama video moja imeshindwa.
- Compression inatumia H.264 (`libx264`) kwa compatibility nzuri kwenye Windows na simu nyingi.
- Audio inabadilishwa kwenda AAC ili MP4 icheze vizuri kwenye vifaa vingi.
