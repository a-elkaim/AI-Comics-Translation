"""Shared helpers. Every tool is run from the PROJECT folder (the one holding config.json and the comics)."""
import json, os, re, shutil, subprocess, sys, tempfile, zipfile
from functools import lru_cache
from pathlib import Path

ROOT = Path.cwd()
TR = ROOT / 'Translation'
WORK = TR / 'work'
SRC, CLEAN, OUT = WORK / 'src', WORK / 'clean', WORK / 'out'
BLOCKS, TEXT, REF, PAGES = TR / 'blocks', TR / 'text', TR / 'reference', TR / 'pages'
IMG = ('.jpg', '.jpeg', '.png', '.webp')


@lru_cache(None)
def config():
    p = ROOT / 'config.json'
    if not p.exists():
        sys.exit(f'config.json not found in {ROOT}. Run the tools from your project folder, and copy config.example.json to config.json first.')
    return json.loads(p.read_text(encoding='utf-8'))


@lru_cache(None)
def data():
    p = ROOT / 'comparison_report' / 'data.json'
    if not p.exists():
        sys.exit('comparison_report/data.json not found: run compare_comics.py first')
    return json.loads(p.read_text(encoding='utf-8'))


def folder(side):
    """side = 'source' (the edition to translate) or 'target' (the edition in your language)"""
    return ROOT / config()[side]['folder']


def archive(side, stem):
    for p in folder(side).iterdir():
        if p.stem == stem and p.suffix.lower() in ('.cbz', '.cbr', '.zip', '.rar'):
            return p
    sys.exit(f'{stem} not found in {folder(side)}')


def page_id(book, label):
    """book counts from 1. The label is the page number written in the file name."""
    return f'b{book}_{str(label).zfill(4)}'


@lru_cache(None)
def source_pages():
    """page id -> (book from 0, file name), for every page of the source edition"""
    out = {}
    for b, label, name, *_ in data()['left']['pages']:
        k = page_id(b + 1, label)
        if k in out:
            sys.exit(f'Two pages are called {k}: rename the files inside the archive so that each number is unique')
        out[k] = (b, name)
    return out


def tar():
    t = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32' / 'tar.exe'      # Windows' own, not the one of Git Bash
    return str(t) if t.exists() else 'bsdtar'                                          # libarchive elsewhere: it reads .cbr files


def members(path):
    """names of the images of an archive, without folders"""
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z: n = z.namelist()
    else:
        n = subprocess.run([tar(), '-tf', str(path)], capture_output=True, check=True, text=True, encoding='utf-8', errors='replace').stdout.splitlines()
    return [os.path.basename(x) for x in n if x.lower().endswith(IMG)]


def unpack(path, dest):
    """Extract a comic archive and return {file name: path}."""
    dest.mkdir(parents=True, exist_ok=True)
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            z.extractall(dest)
    else:
        subprocess.run([tar(), '-xf', str(path), '-C', str(dest)], check=True)
    return {p.name: p for p in sorted(dest.rglob('*')) if p.is_file()}


def natural(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r'(\d+)', str(s))]


def find(folder_, pid):
    """The image of one page in a folder, whatever its extension (None if missing)."""
    return next((p for p in sorted(folder_.glob(pid + '.*')) if p.suffix.lower() in IMG), None)


def need(folder_, pid, hint):
    return find(folder_, pid) or sys.exit(f'{pid} not found in {folder_.relative_to(ROOT)}: {hint}')


def text_of(pid):
    p = TEXT / f'{pid}.json'
    if not p.exists():
        sys.exit(f'Translation/text/{pid}.json not found: write the translation first (see AGENTS.md, step 6)')
    return json.loads(p.read_text(encoding='utf-8'))


def ids(args):
    """Page ids from the command line, or every page that has a translation file."""
    out = args or sorted(p.stem for p in TEXT.glob('b*_*.json'))
    if not out:
        sys.exit('No page given and Translation/text/ is empty')
    return out
