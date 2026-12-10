"""Opt-in real-video Streamlit journey. Requires approved local clip and Playwright.
Not a scientific accuracy or complete UI certification.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

from check import ROOT, identity


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--clip', type=Path, required=True)
    parser.add_argument('--expected-shots', type=int, required=True, help='Independent annotation, not candidate output')
    parser.add_argument('--label-revision', required=True, help='Opaque independent label version or ID')
    parser.add_argument('--arm', choices=['left', 'right'], required=True)
    parser.add_argument('--consented-local-clip', action='store_true', required=True)
    args = parser.parse_args()
    clip = args.clip.resolve()
    if not clip.is_file() or args.expected_shots <= 0:
        parser.error('Provide an existing approved clip with at least one independently labeled shot')
    evidence_root = ROOT / '.stroke-evidence'
    evidence_root.mkdir(exist_ok=True)
    evidence = Path(tempfile.mkdtemp(prefix='live-', dir=evidence_root))
    report = {'scope': 'real video upload, analyze, render and save; not metric accuracy',
              'candidate': identity(), 'clip_sha256': sha256(clip), 'label_revision': args.label_revision,
              'expected_shots': args.expected_shots, 'arm': args.arm, 'model': 'full',
              'status': 'BLOCKED', 'console_errors': [], 'page_errors': []}
    try:
        from playwright.sync_api import sync_playwright, expect
        with tempfile.TemporaryDirectory(prefix='strokelab-live-') as d:
            work = Path(d)
            # Copy only the app and package so Streamlit cannot use the owner's actual DB.
            shutil.copy2(ROOT / 'app.py', work / 'app.py')
            shutil.copytree(ROOT / 'strokelab', work / 'strokelab', ignore=shutil.ignore_patterns('__pycache__'))
            with socket.socket() as sock:
                sock.bind(('127.0.0.1', 0))
                port = sock.getsockname()[1]
            url = f'http://127.0.0.1:{port}'
            cmd = [sys.executable, '-m', 'streamlit', 'run', 'app.py', '--server.address', '127.0.0.1',
                   '--server.port', str(port), '--server.headless', 'true', '--browser.gatherUsageStats', 'false']
            report['launch'] = cmd
            with (evidence / 'server.log').open('wb') as log:
                proc = subprocess.Popen(cmd, cwd=work, stdout=log, stderr=subprocess.STDOUT,
                                        env={**os.environ, 'MPLBACKEND': 'Agg'})
                try:
                    deadline = time.monotonic() + 45
                    while time.monotonic() < deadline:
                        if proc.poll() is not None:
                            raise RuntimeError('Streamlit exited before readiness')
                        try:
                            with urlopen(url + '/_stcore/health', timeout=2) as res:
                                if res.status == 200:
                                    break
                        except OSError:
                            time.sleep(0.5)
                    else:
                        raise RuntimeError('Streamlit did not become ready')
                    with sync_playwright() as pw:
                        browser = pw.chromium.launch(headless=True)
                        try:
                            context = browser.new_context()
                            # Prevent browser-side external requests; local model download occurs server-side.
                            context.route('**/*', lambda route: route.continue_() if route.request.url.startswith(url + '/') else route.abort())
                            page = context.new_page()
                            page.on('pageerror', lambda err: report['page_errors'].append(str(err)))
                            page.on('console', lambda msg: report['console_errors'].append(msg.text) if msg.type == 'error' else None)
                            page.goto(url, wait_until='domcontentloaded')
                            expect(page.get_by_role('heading', name='Pool stroke analyzer')).to_be_visible(timeout=30_000)
                            page.get_by_text(args.arm, exact=True).click()
                            page.locator('input[type=file]').set_input_files(str(clip))
                            page.get_by_role('button', name='Analyze', exact=True).click()
                            metric = page.get_by_test_id('stMetric').filter(has_text='Shots found').get_by_test_id('stMetricValue')
                            expect(metric).to_have_text(str(args.expected_shots), timeout=600_000)
                            report['observed_shots'] = int(metric.inner_text())
                            page.wait_for_function("""() => Array.from(document.querySelectorAll('video')).some(v => v.readyState >= 2 && v.videoWidth > 0)""", timeout=60_000)
                            expect(page.get_by_test_id('stException')).to_have_count(0)
                            page.screenshot(path=str(evidence / 'analysis.png'), full_page=True)
                            page.get_by_role('button', name='Save session', exact=True).click()
                            expect(page.get_by_text('Saved as session', exact=False)).to_be_visible(timeout=30_000)
                            page.get_by_role('tab', name='History').click()
                            expect(page.get_by_text('Median of the final strokes in each session.')).to_be_visible(timeout=30_000)
                            page.screenshot(path=str(evidence / 'history.png'), full_page=True)
                            expect(page.get_by_test_id('stException')).to_have_count(0)
                            # Query the isolated DB, not only the UI success message.
                            with sqlite3.connect(work / 'strokes.db') as db:
                                counts = (db.execute('SELECT count(*) FROM sessions').fetchone()[0],
                                          db.execute('SELECT count(*) FROM shots').fetchone()[0])
                            report['db_counts'] = {'sessions': counts[0], 'shots': counts[1]}
                            if counts != (1, args.expected_shots):
                                raise AssertionError(f'Unexpected database counts: {counts}')
                            if report['page_errors']:
                                raise AssertionError('Browser reported uncaught errors')
                            if identity() != report['candidate'] or sha256(clip) != report['clip_sha256']:
                                raise AssertionError('Candidate or clip changed during verification')
                            report['status'] = 'PASS'
                        finally:
                            browser.close()
                finally:
                    proc.terminate()
                    try:
                        proc.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()
    except ImportError as exc:
        report['reason'] = f'Missing optional dependency: {exc}'
    except Exception as exc:
        report['status'] = 'FAIL'
        report['reason'] = str(exc)
    finally:
        (evidence / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f"Live journey {report['status']}: {evidence / 'report.json'}")
    return 0 if report['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
