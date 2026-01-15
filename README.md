# Photo Copier

A Python tool to copy and organize photos from an SD card (or any source directory) into a structured folder hierarchy based on capture date.

## Features

- **Automatic organization** — Photos are sorted into `year/month/day/` folders based on EXIF capture date
- **EXIF date extraction** — Reads capture date from photo metadata, falls back to file modification date
- **Wide format support** — JPG, PNG, RAW, ARW, CR2, CR3, NEF, ORF, RW2, DNG, HEIC, HEIF, HIF, and more
- **Duplicate handling** — Skip existing files by default, or overwrite with `--overwrite`
- **Beautiful TUI** — Progress bar, spinner, and summary table powered by [Rich](https://github.com/Textualize/rich)
- **Dry-run mode** — Preview what would be copied without making changes

## Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/photo-copy.git
cd photo-copy

# Install dependencies
pip install -r requirements.txt
```

## Usage

```bash
# Basic usage — copy from SD card to Photos folder
python photo_copier.py /Volumes/SDCARD/DCIM ~/Photos

# Overwrite existing files
python photo_copier.py /Volumes/SDCARD/DCIM ~/Photos --overwrite

# Dry run — see what would be copied
python photo_copier.py /Volumes/SDCARD/DCIM ~/Photos --dry-run

# Quiet mode — minimal output
python photo_copier.py /Volumes/SDCARD/DCIM ~/Photos --quiet
```

### Options

| Flag | Description |
|------|-------------|
| `-o`, `--overwrite` | Overwrite existing files (default: skip duplicates) |
| `-n`, `--dry-run` | Preview without copying |
| `-q`, `--quiet` | Suppress progress display |

## Output Structure

Photos are organized by capture date:

```
~/Photos/
├── 2024/
│   ├── November/
│   │   ├── 15/
│   │   │   ├── DSC01234.ARW
│   │   │   └── DSC01235.ARW
│   │   └── 28/
│   │       └── DSC01300.JPG
│   └── December/
│       └── 25/
│           ├── DSC01400.ARW
│           └── DSC01401.ARW
└── 2025/
    └── January/
        └── 01/
            └── DSC01500.ARW
```

## License

MIT License — see [LICENSE](LICENSE) for details.
