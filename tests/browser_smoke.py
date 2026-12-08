"""Optional real browser test. Run from project root: python tests/browser_smoke.py.
Requires Playwright, installed Chromium, and a browser environment allowing local URLs.
Starts an isolated local server and writes screenshots in .qa/ (not included in ZIP).
"""
import os, sys, subprocess, tempfile, time, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as t:
    env=os.environ.copy(); env.update(DB_PATH=str(Path(t)/'browser.sqlite3'),ADMIN_PASSWORD='BrowserTest123!',SEED_DEMO='1')
    url='http://127.0.0.1:18765'
    server=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port','18765'],cwd=ROOT,env=env)
    try:
        for i in range(50):
            try:
                urllib.request.urlopen(url,timeout=1).close(); break
            except OSError: time.sleep(.2)
        else: raise RuntimeError('Servidor no iniciado')
        out=ROOT/'.qa'; out.mkdir(exist_ok=True)
        with sync_playwright() as pw:
            kwargs={'headless':True}
            if os.getenv('CHROMIUM_PATH'): kwargs['executable_path']=os.environ['CHROMIUM_PATH']
            browser=pw.chromium.launch(**kwargs); page=browser.new_page(viewport={'width':1440,'height':1000},accept_downloads=True)
            # Exercise offline fallback independently of external tile/CDN availability.
            page.route('https://**/*',lambda route:route.abort())
            errors=[]; page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(url); page.locator('#password').fill('BrowserTest123!');page.locator('#loginform button').click();expect(page.locator('#heading')).to_have_text('Resumen');expect(page.locator('#shell')).to_be_visible();page.screenshot(path=str(out/'01-dashboard.png'),full_page=True)
            page.locator('[data-page=parcels]').click();page.locator('[data-edit]').first.click();expect(page.locator('#parcelForm')).to_be_visible();page.locator('#clearPolygon').click();expect(page.locator('#polygon')).to_have_value('[]');page.locator('#polygon').fill('[[16.67,-93.17],[16.67,-93.166],[16.667,-93.166],[16.667,-93.17]]');page.locator('#parcelForm button').last.click();expect(page.locator('#notice')).to_have_text('Parcela guardada')
            page.locator('[data-page=rain]').click();page.locator('#rainForm button').click();expect(page.locator('#notice')).to_have_text('Evento registrado')
            page.locator('[data-page=simulation]').click();page.locator('#simForm button').click();expect(page.locator('#terrain')).to_be_visible();page.locator('#layer').select_option('accumulation');page.locator('#rotation').fill('45');page.screenshot(path=str(out/'02-simulation.png'),full_page=True)
            for selector in ['#pdf','#xlsx','#png']:
                with page.expect_download() as d: page.locator(selector).click()
                assert d.value.failure() is None
            page.locator('[data-page=compare]').click();expect(page.locator('#comparison')).to_contain_text('Lluvia moderada');page.locator('[data-page=admin]').click();expect(page.locator('#userForm')).to_be_visible();page.set_viewport_size({'width':390,'height':844});page.screenshot(path=str(out/'03-mobile.png'),full_page=True)
            page.locator('#logout').click();expect(page.locator('#login')).to_be_visible();assert not errors,errors
            browser.close()
    finally:
        server.terminate();server.wait(timeout=10)
