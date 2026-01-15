#!/usr/bin/env python3
"""
Photo Copier - Organizes photos from SD card by year and month.

Copies photos from a source directory to a target directory, organizing them
into year/month folders based on EXIF capture date.
"""

from __future__ import annotations

import argparse
import io
import shutil
import sys
from contextlib import redirect_stderr
from datetime import datetime
from pathlib import Path

import exifread
from rich.console import Console
from rich.panel import Panel
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
    TimeElapsedColumn,
    TimeRemainingColumn,
)
from rich.table import Table
from rich.theme import Theme

# Custom theme for consistent styling
custom_theme = Theme({
    "info": "cyan",
    "success": "green",
    "warning": "yellow",
    "error": "red bold",
    "skip": "dim yellow",
    "path": "blue",
})

console = Console(theme=custom_theme)

# Supported photo extensions (case-insensitive)
PHOTO_EXTENSIONS = {
    '.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.tif',
    '.raw', '.arw', '.cr2', '.cr3', '.nef', '.orf', '.rw2', '.dng',
    '.heic', '.heif', '.hif', '.webp'
}

MONTH_NAMES = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December'
]


def get_exif_date(file_path: Path) -> datetime | None:
    """Extract the capture date from a photo's EXIF data."""
    try:
        with open(file_path, 'rb') as f:
            # Suppress "File format not recognized" warnings from exifread
            with redirect_stderr(io.StringIO()):
                tags = exifread.process_file(f, stop_tag='EXIF DateTimeOriginal', details=False)
        
        # Try different EXIF date tags in order of preference
        date_tags = [
            'EXIF DateTimeOriginal',
            'EXIF DateTimeDigitized',
            'Image DateTime'
        ]
        
        for tag in date_tags:
            if tag in tags:
                date_str = str(tags[tag])
                # EXIF date format: "YYYY:MM:DD HH:MM:SS"
                return datetime.strptime(date_str, '%Y:%m:%d %H:%M:%S')
    except Exception:
        pass
    
    return None


def get_file_date(file_path: Path) -> datetime:
    """Get the modification date of a file as fallback."""
    return datetime.fromtimestamp(file_path.stat().st_mtime)


def get_photo_date(file_path: Path) -> datetime:
    """Get the date for organizing a photo, preferring EXIF data."""
    exif_date = get_exif_date(file_path)
    if exif_date:
        return exif_date
    
    # Fall back to file modification date
    return get_file_date(file_path)


def is_photo_file(file_path: Path) -> bool:
    """Check if a file is a supported photo format."""
    return file_path.suffix.lower() in PHOTO_EXTENSIONS


def get_target_path(target_base: Path, photo_date: datetime, filename: str) -> Path:
    """Generate the target path for a photo based on its date."""
    year = str(photo_date.year)
    month = MONTH_NAMES[photo_date.month - 1]
    day = str(photo_date.day).zfill(2)
    return target_base / year / month / day / filename


def copy_photo(source: Path, target: Path, overwrite: bool = False) -> tuple[str, str]:
    """
    Copy a photo to the target location.
    
    Returns:
        tuple: (status: str, target_path: str)
        status is one of: 'copied', 'overwritten', 'skipped'
    """
    # Create target directory if needed
    target.parent.mkdir(parents=True, exist_ok=True)
    
    if target.exists():
        if not overwrite:
            return 'skipped', str(target)
        else:
            shutil.copy2(source, target)
            return 'overwritten', str(target)
    else:
        shutil.copy2(source, target)
        return 'copied', str(target)


def scan_photos(source_path: Path, show_progress: bool = True) -> list[Path]:
    """Recursively scan for photo files in the source directory."""
    photos = []
    
    if show_progress:
        with Progress(
            SpinnerColumn(),
            TextColumn("[info]Scanning for photos...[/info]"),
            console=console,
            transient=True,
        ) as progress:
            progress.add_task("scan", total=None)
            for file_path in source_path.rglob('*'):
                if file_path.is_file() and is_photo_file(file_path):
                    photos.append(file_path)
    else:
        for file_path in source_path.rglob('*'):
            if file_path.is_file() and is_photo_file(file_path):
                photos.append(file_path)
    
    return sorted(photos)


def format_size(size_bytes: int) -> str:
    """Format file size in human-readable format."""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} TB"


def print_summary(stats: dict, dry_run: bool = False):
    """Print a beautiful summary table."""
    table = Table(
        title="📸 Photo Copy Summary" + (" [dim](Dry Run)[/dim]" if dry_run else ""),
        show_header=True,
        header_style="bold cyan",
    )
    
    table.add_column("Metric", style="bold")
    table.add_column("Count", justify="right")
    
    table.add_row("Total photos found", str(stats['total']))
    table.add_row(
        "[success]✓ Copied[/success]" if not dry_run else "[info]Would copy[/info]",
        f"[success]{stats['copied']}[/success]" if stats['copied'] > 0 else "0"
    )
    
    if stats['overwritten'] > 0:
        table.add_row(
            "[warning]⟳ Overwritten[/warning]",
            f"[warning]{stats['overwritten']}[/warning]"
        )
    
    table.add_row(
        "[skip]○ Skipped[/skip]" if not dry_run else "[skip]Would skip[/skip]",
        f"[skip]{stats['skipped']}[/skip]" if stats['skipped'] > 0 else "0"
    )
    
    if stats['errors'] > 0:
        table.add_row(
            "[error]✗ Errors[/error]",
            f"[error]{stats['errors']}[/error]"
        )
    
    if stats.get('total_size', 0) > 0:
        table.add_row("Total size copied", format_size(stats['total_size']))
    
    console.print()
    console.print(table)


def copy_photos(
    source: str | Path,
    target: str | Path,
    overwrite: bool = False,
    dry_run: bool = False,
    quiet: bool = False
) -> dict:
    """
    Copy photos from source to target, organizing by year and month.
    
    Args:
        source: Source directory path (e.g., SD card mount point)
        target: Target directory path for organized photos
        overwrite: If True, overwrite existing files; if False, skip them
        dry_run: If True, only show what would be done without copying
        quiet: If True, suppress progress display
    
    Returns:
        dict: Statistics about the copy operation
    """
    source_path = Path(source)
    target_path = Path(target)
    
    if not source_path.exists():
        raise FileNotFoundError(f"Source path does not exist: {source_path}")
    
    if not source_path.is_dir():
        raise NotADirectoryError(f"Source path is not a directory: {source_path}")
    
    stats = {
        'total': 0,
        'copied': 0,
        'skipped': 0,
        'overwritten': 0,
        'errors': 0,
        'total_size': 0
    }
    
    # Print header
    if not quiet:
        console.print(Panel.fit(
            f"[bold]Source:[/bold] [path]{source_path}[/path]\n"
            f"[bold]Target:[/bold] [path]{target_path}[/path]",
            title="📷 Photo Copier",
            border_style="cyan",
        ))
        console.print()
    
    # Scan for photos
    photos = scan_photos(source_path, show_progress=not quiet)
    stats['total'] = len(photos)
    
    if not quiet:
        console.print(f"[info]Found [bold]{len(photos)}[/bold] photo(s)[/info]")
        if dry_run:
            console.print("[warning]⚠ DRY RUN - No files will be copied[/warning]")
        console.print()
    
    if not photos:
        return stats
    
    # Process photos with progress bar
    progress_columns = [
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(bar_width=40),
        TaskProgressColumn(),
        MofNCompleteColumn(),
        TimeElapsedColumn(),
        TimeRemainingColumn(),
    ]
    
    with Progress(*progress_columns, console=console, disable=quiet) as progress:
        task = progress.add_task(
            "[cyan]Copying photos..." if not dry_run else "[cyan]Analyzing...",
            total=len(photos)
        )
        
        for photo in photos:
            try:
                photo_date = get_photo_date(photo)
                target_file = get_target_path(target_path, photo_date, photo.name)
                
                if dry_run:
                    if target_file.exists() and not overwrite:
                        stats['skipped'] += 1
                    else:
                        stats['copied'] += 1
                        stats['total_size'] += photo.stat().st_size
                else:
                    status, _ = copy_photo(photo, target_file, overwrite)
                    if status == 'copied':
                        stats['copied'] += 1
                        stats['total_size'] += photo.stat().st_size
                    elif status == 'overwritten':
                        stats['overwritten'] += 1
                        stats['total_size'] += photo.stat().st_size
                    else:
                        stats['skipped'] += 1
                        
            except Exception as e:
                stats['errors'] += 1
                if not quiet:
                    console.print(f"[error]Error processing {photo.name}: {e}[/error]")
            
            progress.advance(task)
    
    # Print summary
    if not quiet:
        print_summary(stats, dry_run)
    
    return stats


def main():
    """Main entry point for the photo copier CLI."""
    parser = argparse.ArgumentParser(
        description='Copy and organize photos from SD card by year and month.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Examples:
  %(prog)s /Volumes/SDCARD/DCIM ~/Photos
  %(prog)s /Volumes/SDCARD/DCIM ~/Photos --overwrite
  %(prog)s /Volumes/SDCARD/DCIM ~/Photos --dry-run
        '''
    )
    
    parser.add_argument(
        'source',
        help='Source directory path (e.g., SD card mount point)'
    )
    
    parser.add_argument(
        'target',
        help='Target directory path for organized photos'
    )
    
    parser.add_argument(
        '-o', '--overwrite',
        action='store_true',
        default=False,
        help='Overwrite existing files (default: skip duplicates)'
    )
    
    parser.add_argument(
        '-n', '--dry-run',
        action='store_true',
        default=False,
        help='Show what would be copied without actually copying'
    )
    
    parser.add_argument(
        '-q', '--quiet',
        action='store_true',
        default=False,
        help='Suppress progress display (only show final summary)'
    )
    
    args = parser.parse_args()
    
    try:
        stats = copy_photos(
            source=args.source,
            target=args.target,
            overwrite=args.overwrite,
            dry_run=args.dry_run,
            quiet=args.quiet
        )
        
        sys.exit(0 if stats['errors'] == 0 else 1)
        
    except FileNotFoundError as e:
        console.print(f"[error]Error: {e}[/error]")
        sys.exit(1)
    except NotADirectoryError as e:
        console.print(f"[error]Error: {e}[/error]")
        sys.exit(1)
    except KeyboardInterrupt:
        console.print("\n[warning]Operation cancelled by user.[/warning]")
        sys.exit(130)


if __name__ == '__main__':
    main()
