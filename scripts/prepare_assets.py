#!/usr/bin/env python3
"""Prepara il sito GitHub Pages separato contenente soltanto PDF ed EPUB."""

import argparse
from pathlib import Path
import shutil


ASSET_SUFFIXES = {'.pdf', '.epub'}
LFS_SIGNATURE = b'version https://git-lfs.github.com/spec/v1'


def normalize_prefixes(values):
    prefixes = []
    for value in values or []:
        value = value.strip().replace('\\', '/').lstrip('/')
        if not value or '..' in Path(value).parts:
            raise ValueError(f'Prefisso asset non valido: {value}')
        prefixes.append(value.rstrip('/') + '/')
    return tuple(prefixes)


def prepare_asset_site(root, output, include_prefixes=None, exclude_prefixes=None):
    root, output = Path(root).resolve(), Path(output).resolve()
    include_prefixes = normalize_prefixes(include_prefixes)
    exclude_prefixes = normalize_prefixes(exclude_prefixes)
    courses = root / 'courses'
    if not courses.is_dir():
        raise ValueError('Directory pubblica mancante: courses')
    if output == root or output in root.parents or output == courses or courses in output.parents:
        raise ValueError('La destinazione deve essere separata dai sorgenti.')
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError('La destinazione deve essere una cartella nuova o vuota.')

    assets, total_bytes, pdf_count, epub_count = [], 0, 0, 0
    for path in sorted(courses.rglob('*')):
        if not path.is_file() or path.suffix.lower() not in ASSET_SUFFIXES:
            continue
        relative = path.relative_to(root)
        relative_url = relative.as_posix()
        if include_prefixes and not any(relative_url.startswith(prefix) for prefix in include_prefixes):
            continue
        if any(relative_url.startswith(prefix) for prefix in exclude_prefixes):
            continue
        if any(part.startswith('.') or part in {'raw', '__pycache__'} for part in relative.parts):
            continue
        if path.is_symlink():
            raise ValueError(f'Collegamento simbolico non pubblicabile: {relative}')
        with path.open('rb') as stream:
            header = stream.read(1024)
        if header.startswith(LFS_SIGNATURE):
            raise ValueError(f'Oggetto Git LFS non scaricato: {relative}')
        if path.suffix.lower() == '.pdf':
            if b'%PDF-' not in header:
                raise ValueError(f'Il file non contiene un’intestazione PDF: {relative}')
            pdf_count += 1
        else:
            if not header.startswith(b'PK'):
                raise ValueError(f'Il file non contiene un archivio EPUB valido: {relative}')
            epub_count += 1
        total_bytes += path.stat().st_size
        assets.append((path, relative))

    if not assets:
        raise ValueError('Nessun PDF o EPUB trovato.')

    output.mkdir(parents=True, exist_ok=True)
    for path, relative in assets:
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    (output / '.nojekyll').touch()
    (output / 'index.html').write_text(
        '<!doctype html><html lang="it"><head><meta charset="utf-8">'
        '<meta name="robots" content="noindex"><title>Atlante Accademico · asset</title></head>'
        '<body><main><h1>Atlante Accademico · asset didattici</h1>'
        '<p>Archivio tecnico di PDF ed EPUB collegati dal sito principale.</p></main></body></html>\n',
        encoding='utf-8',
    )
    print(
        f'Asset pronti: {len(assets)} file, {pdf_count} PDF, {epub_count} EPUB, '
        f'{total_bytes / 1024**2:.1f} MiB.'
    )
    return dict(files=len(assets), pdfs=pdf_count, epubs=epub_count, bytes=total_bytes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--include-prefix', action='append', default=[])
    parser.add_argument('--exclude-prefix', action='append', default=[])
    args = parser.parse_args()
    try:
        prepare_asset_site(args.root, args.output, args.include_prefix, args.exclude_prefix)
    except ValueError as error:
        parser.exit(1, f'Pubblicazione asset interrotta: {error}\n')


if __name__ == '__main__':
    main()
