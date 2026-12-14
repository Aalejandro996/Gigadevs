"""Run after npm run build and npm run preview. Requires Playwright and Chromium."""
import os
from playwright.sync_api import sync_playwright, expect

failures = []
def check(label, passed):
    print(label, passed)
    if not passed:
        failures.append(label)

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'))
    for width in (375, 1440):
        page = browser.new_page(viewport={'width': width, 'height': 800}, reduced_motion='reduce')
        page.set_default_timeout(3000)
        page.on('pageerror', lambda error: failures.append(str(error)))
        page.route('**/*', lambda route: route.continue_() if route.request.url.startswith('http://127.0.0.1:4173/') else route.abort())
        page.add_init_script("window.opened = []; window.open = url => { opened.push(url); return null }")
        page.goto('http://127.0.0.1:4173/')
        page.wait_for_selector('form')
        print(width, page.locator('#menu-movil p').last.text_content())
        check('sin tasa inventada', '801' not in page.locator('#menu-movil').text_content())
        check('ancho', page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
        check('persona', page.locator('a[href^="https://persona.gigadevscorp.com/app"]').count() > 0)
        if width == 375:
            toggle = page.get_by_label('Abrir menú')
            toggle.focus()
            page.keyboard.press('Tab')
            check('sin foco oculto', page.evaluate("!document.activeElement.closest('#menu-movil')"))
            toggle.click()
            check('acceso móvil', 'Contax Persona' in page.locator('#menu-movil').inner_text())
            page.keyboard.press('Escape')
            check('escape', toggle.count() == 1)
            if not toggle.count():
                page.get_by_label('Cerrar menú').click()
        page.locator('#c-name').fill('   ')
        page.locator('form button').click()
        check('nombre', page.evaluate('opened.length === 0'))
        page.locator('#c-name').fill('Ana Prueba')
        page.locator('#c-msg').fill('Prueba & café')
        page.evaluate('opened.length=0; const f=document.querySelector("form"); f.requestSubmit(); f.requestSubmit()')
        check('doble envío', page.evaluate('opened.length === 1'))
        check('mensaje', page.evaluate("new URL(opened[0]).searchParams.get('text').includes('Prueba & café')"))
        check('alternativa', page.locator('form a[href^="https://wa.me/"]').count()==1)
        page.locator('#c-msg').fill('Nueva consulta')
        check('borrador actualizado', page.locator('form a').count() == 0)
        page.locator('form button').click()
        check('reintento', page.evaluate('opened.length === 2'))
        if os.getenv('AXE'):
            page.route('**/axe.js', lambda route: route.fulfill(path=os.environ['AXE']))
            page.add_script_tag(url='/axe.js')
            issues = page.evaluate("async()=> (await axe.run()).violations.map(v=>[v.id,v.nodes.length,v.nodes[0].target])")
            check(f'axe {issues}', not issues)
        if width == 375:
            toggle.click()
            page.locator('#menu-movil button').filter(has_text='Criteriseg').click()
            page.wait_for_timeout(400)
            box = page.locator('#criteriseg').bounding_box()
            print(box)
            check('criteriseg visible', 0 <= box['x'] < 90 and 60 <= box['y'] < 160)
        else:
            page.get_by_role('button', name='Entrar', exact=True).click()
            page.locator('header a[href*=persona]:visible').first.wait_for()
            check('acceso escritorio', page.locator('header a[href*=persona]:visible').count() == 1)
        page.route('https://ve.dolarapi.com/**', lambda route: route.fulfill(
            json={'promedio': 12.5, 'fechaActualizacion': '2025-04-01T12:00:00Z'},
            headers={'Access-Control-Allow-Origin': '*'}))
        page.goto('http://127.0.0.1:4173/#contacto')
        page.reload()
        expect(page.locator("#menu-movil")).to_contain_text("2025")
        check('tasa fechada', '12,50' in page.locator('#menu-movil').text_content())
        check('regreso', 0 <= page.locator('#contacto').bounding_box()['y'] < 160)
        page.route('https://ve.dolarapi.com/**', lambda route: route.fulfill(
            json={'promedio': -1, 'fechaActualizacion': '2025-04-01T12:00:00Z'},
            headers={'Access-Control-Allow-Origin': '*'}))
        page.reload()
        expect(page.locator("#menu-movil")).to_contain_text("no disponible")
        check('sin persistencia', page.evaluate("!localStorage.length && !sessionStorage.length"))
        check('imágenes', page.evaluate("Array.from(document.images).every(i=>i.naturalWidth>0)"))
        page.close()
    browser.close()
assert not failures, failures
