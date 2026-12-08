"""SQLite online backup with integrity check and rotation. No cloud credentials needed."""
import os, sqlite3, datetime, tempfile
from pathlib import Path

def backup(source, destination, keep=14):
    source=Path(source).resolve(); destination=Path(destination).resolve()
    if not source.is_file(): raise FileNotFoundError(source)
    if keep<1: raise ValueError('keep must be positive')
    destination.mkdir(parents=True,exist_ok=True,mode=0o700)
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    target=destination/f'agro-{stamp}.sqlite3'
    with tempfile.NamedTemporaryFile(dir=destination,suffix='.tmp',delete=False) as f: tmp=Path(f.name)
    try:
        a=sqlite3.connect(source.as_uri()+'?mode=ro',uri=True); b=sqlite3.connect(tmp)
        try:
            a.backup(b)
            if b.execute('PRAGMA integrity_check').fetchone()[0]!='ok': raise RuntimeError('Copia inválida')
        finally: a.close(); b.close()
        tmp.replace(target)
        for old in sorted(destination.glob('agro-*.sqlite3'),reverse=True)[keep:]: old.unlink()
        return target
    finally: tmp.unlink(missing_ok=True)

def backup_pg(destination, keep=14):
    """Respaldo lógico JSON de PostgreSQL (DATABASE_URL)."""
    import json, sys
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    from app.db import dump_json
    destination=Path(destination).resolve(); destination.mkdir(parents=True,exist_ok=True,mode=0o700)
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    target=destination/f'agro-{stamp}.json'; target.write_text(json.dumps(dump_json(),ensure_ascii=False),encoding='utf-8')
    for old in sorted(destination.glob('agro-*.json'),reverse=True)[keep:]: old.unlink()
    return target

if __name__=='__main__':
    if os.getenv('DATABASE_URL','').startswith(('postgres://','postgresql://')):
        print(backup_pg(os.getenv('BACKUP_DIR','data/backups'),int(os.getenv('BACKUP_KEEP','14')))); raise SystemExit
    print(backup(os.getenv('DB_PATH','data/agro.sqlite3'),os.getenv('BACKUP_DIR','data/backups'),int(os.getenv('BACKUP_KEEP','14'))))
