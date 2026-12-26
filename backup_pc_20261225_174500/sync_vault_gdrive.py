import os
import shutil
import subprocess
import time

def run_gdrive_stage() -> dict:
    base = os.path.dirname(os.path.abspath(__file__))
    termux_v = '/data/data/com.termux/files/home/parus_docs_vault/04_protocols/tracks'
    tracks = termux_v if os.path.isdir(termux_v) else os.path.abspath(os.path.join(base, '..', 'parus_docs_vault', '04_protocols', 'tracks'))
    outbox = os.environ.get('PARUS_GDRIVE_DIR') or os.path.abspath(os.path.join(base, '..', 'parus_gdrive_outbox'))
    os.makedirs(outbox, exist_ok=True)
    today = time.strftime('%Y%m%d')
    copied = []
    if os.path.isdir(tracks):
        for fn in sorted(os.listdir(tracks)):
            if fn.endswith('.csv') and today not in fn:
                shutil.copy2(os.path.join(tracks, fn), os.path.join(outbox, fn))
                copied.append(fn)
    mastery = os.path.join(base, 'SIMULATION', 'sim_mastery_state.json')
    if os.path.exists(mastery):
        dst_m = os.path.join(outbox, f'sim_mastery_{today}.json')
        shutil.copy2(mastery, dst_m)
        copied.append(os.path.basename(dst_m))
    rclone_sent = False
    if shutil.which('rclone') and os.environ.get('PARUS_RCLONE_REMOTE'):
        rc = subprocess.run(['rclone', 'copy', outbox, os.environ['PARUS_RCLONE_REMOTE']], check=False)
        rclone_sent = rc.returncode == 0
    return {'ok': True, 'outbox': outbox, 'staged_files': copied, 'rclone_sent': rclone_sent}

if __name__ == '__main__':
    print(run_gdrive_stage())
