import os, json, glob, hashlib, sqlite3

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
PARSED_DIR = os.path.join(ROOT_DIR, 'Documents', 'parsed_json')
DB_PATH = os.path.join(os.path.dirname(__file__), 'parus_regatta.db')

def sync_official_docs():
    if not os.path.isdir(PARSED_DIR):
        return dict(indexed_new=0, total_docs=0, status='no_dir')
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute('CREATE TABLE IF NOT EXISTS official_docs_index (doc_name TEXT, page_num INTEGER, sha256 TEXT, content TEXT)')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_docs_name ON official_docs_index(doc_name)')
    indexed = 0
    for jf in sorted(glob.glob(os.path.join(PARSED_DIR, '*.json'))):
        bname = os.path.basename(jf)
        if bname == 'ocr_manifest.json':
            continue
        data = json.load(open(jf, encoding='utf-8'))
        fhash = data.get('sha256', hashlib.sha256(open(jf, 'rb').read()).hexdigest())
        row = cur.execute('SELECT sha256 FROM official_docs_index WHERE doc_name=? LIMIT 1', (bname,)).fetchone()
        if row and row[0] == fhash:
            continue
        cur.execute('DELETE FROM official_docs_index WHERE doc_name=?', (bname,))
        for pg in data.get('pages', list()):
            cur.execute('INSERT INTO official_docs_index VALUES (?,?,?,?)', (bname, pg.get('page', 0), fhash, pg.get('text', '')))
        indexed += 1
    conn.commit()
    total = cur.execute('SELECT COUNT(DISTINCT doc_name) FROM official_docs_index').fetchone()[0]
    conn.close()
    return dict(indexed_new=indexed, total_docs=total)

def search_rules(query, limit=10):
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute('SELECT doc_name, page_num, substr(content, 1, 320) FROM official_docs_index WHERE content LIKE ? LIMIT ?', ('%' + query + '%', limit)).fetchall()
    conn.close()
    return list(dict(doc=r[0], page=r[1], snippet=r[2]) for r in rows)
