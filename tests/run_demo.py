"""Run every step on the made-up comic. Usage: run_demo.py <new folder> [python of the comic-translate environment]
Without the second argument, only the comparison and the hybrid are tested. COMIC_TRANSLATE must be set for the full test."""
import os, shutil, subprocess, sys
from pathlib import Path
if len(sys.argv) < 2: sys.exit(__doc__)
R = Path(__file__).resolve().parent.parent; W = Path(sys.argv[1]).resolve(); ct = sys.argv[2] if len(sys.argv) > 2 else None
W.mkdir(parents=True); shutil.copy2(R / 'config.example.json', W / 'config.json')


def run(script, *a, py=sys.executable):
    print(f'\n$ {script} {" ".join(a)}', flush=True); subprocess.run([py, '-X', 'utf8', str(R / script), *a], cwd=W, check=True)


run('tools/get_fonts.py'); run('tests/make_demo.py'); run('tools/compare_comics.py'); run('tools/make_hybrid.py'); run('tools/verify.py')
if not ct: sys.exit()
run('tools/extract.py', '--missing'); run('tools/read_text.py', py=ct); run('tools/read_reference.py', py=ct); run('tools/search_reference.py', '-n', '2', 'phare')
run('tools/match_font.py', 'b1_0009', '1', 'WHERE DID|EVERYBODY GO?', *[f'Translation/fonts/{f}.ttf' for f in ('ComicNeue-Bold', 'PlaypenSans', 'Anton-Regular')])
run('tools/make_font.py', 'Translation/fonts/PlaypenSans.ttf', 'Translation/fonts/test.ttf', '--width', '.8', '--weight', '600', py=ct)
shutil.copytree(R / 'tests/demo_text', W / 'Translation/text')
run('tools/clean.py', py=ct); run('tools/letter.py', py=ct); run('tools/check_page.py'); run('tools/export.py'); run('tools/make_hybrid.py'); run('tools/verify.py'); run('tools/make_viewer.py')
P = ('b1_0003', 'b1_0005', 'b1_0009'); run('tools/sheet.py', 'demo.jpg', '500', '6', *[f for p in P for f in (f'Translation/work/src/{p}.jpg', f'Translation/pages/{p}.jpg')])
print('\nDONE: look at', W / 'demo.jpg', 'and', W / 'Translation/viewer.html')
