"""Exercise a larger catalogue in one browser without writing synthetic records."""
import random

from playwright.sync_api import sync_playwright
from browser_checks import BROWSER, URL


def check(page):
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    atlas = page.request.get(URL + '/api/atlas').json()
    sites = atlas['sites']
    size = len(sites)
    rng = random.Random(9384)
    for i in range(max(1, 1000 - size)):
        sites.append(dict(sites[i % size], name=f'Synthetic site {i}',
                          lat=rng.uniform(-55, 67), lon=rng.uniform(-180, 180), places=[]))
    page.route('**/api/atlas', lambda route: route.fulfill(json=atlas))
    page.goto(URL)
    page.wait_for_selector('.pin:visible')
    assert page.inner_text('#counts') == f'{len(sites)} sites'
    target = sites[-1]['name']
    page.fill('#query', target)
    page.locator('.row').click(timeout=4000)
    assert page.inner_text('#detail h2') == target
    page.click('#brand')
    page.wait_for_timeout(900)
    page.mouse.move(651, 397)
    page.mouse.down()
    page.mouse.move(824, 455, steps=14)
    page.mouse.up()
    page.fill('#query', 'Chankillo')
    page.locator('.row', has_text='Chankillo').first.click()
    assert page.inner_text('#detail h2') == 'Chankillo'
    assert not errors, errors
    print(f'{len(sites)} sites passed, including {len(sites)-size} synthetic records')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=BROWSER, args=['--disable-webgl'])
        check(browser.new_page(viewport={'width': 1360, 'height': 845}))
        browser.close()
