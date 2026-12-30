from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 390, "height": 844})
    page.set_default_timeout(2500)
    page.goto(Path(__file__).with_name("index.html").as_uri())
    assert page.locator("article").count() == 3
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    page.select_option("#filter", label="Vencidos")
    assert page.locator("article").count() == 1
    page.click("text=Assumir")
    page.once("dialog", lambda d: d.accept("Conexão testada"))
    page.click("button:text-is('Resolver')")
    page.reload()
    assert "Resolvido em atraso" in page.inner_text("main")
    page.click("#assets")
    page.fill("[name=code]", "nb-04")
    page.fill("[name=team]", "RH")
    page.click("text=Cadastrar")
    page.once("dialog", lambda d: d.accept("Compras"))
    page.click('[data-move="NB-04"]')
    page.click("#tickets")
    page.fill("[name=title]", "<b>Teste</b>")
    page.select_option("[name=asset]", "NB-04")
    page.click("text=Abrir chamado")
    assert "<b>Teste</b>" in page.inner_text("main")
    with page.expect_download() as download:
        page.click("#download")
    download.value.save_as("/tmp/turno.json")
    browser.close()
