"""Build the downloadable source and the Amplify artifact from public files only."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
ROOT = Path(__file__).resolve().parents[1]
SOURCE = ('.gitignore .env.example README.md mintlatch.py mcp_server.py model_brief.py '
          'docs/ai.md examples/base.json examples/proposed.json qa/ai-run.json '
          'media/01-match.png media/02-mismatch.png media/03-reverse-evidence.png media/04-audit.png '
          'media/capture.json media/render_demo.py tests/test_bundle.py tests/test_mappings.py tests/test_mcp.py '
          'tests/test_model_brief.py tools/collect.py tools/proof.py tools/package.py').split()
SITE = 'index.html styles.css app.js demo.mp4 data/cases.json data/evidence.json data/ai-run.json'.split()
def pack(zip_path, entries):
    base = ROOT / 'site' if zip_path.parent == ROOT/'release' else ROOT
    with ZipFile(zip_path, 'w', compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for name in sorted(entries):
            path = base/name
            if path.is_symlink() or not path.is_file(): raise ValueError('Expected a regular file: '+name)
            archive.write(path, name)
    with ZipFile(zip_path) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist()) == set(entries)
    print(zip_path.relative_to(ROOT), len(entries), 'files', zip_path.stat().st_size, 'bytes')
if __name__ == '__main__':
    (ROOT/'release').mkdir(exist_ok=True)
    pack(ROOT/'site/mintlatch-source.zip',SOURCE+['site/'+p for p in SITE])
    pack(ROOT/'release/mintlatch-site.zip',SITE+['mintlatch-source.zip'])
