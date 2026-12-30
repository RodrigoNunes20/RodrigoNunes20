"""Teste de navegação executável com Playwright e Chromium instalado."""
import tempfile
import threading
import unittest
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from .server import make_server
from .store import Store


class BrowserTest(unittest.TestCase):
    def test_flow_desktop_and_mobile(self):
        with tempfile.TemporaryDirectory() as temp:
            store = Store(Path(temp)/"browser.db")
            store.seed()
            with make_server(store, 0) as server:
                thread = threading.Thread(target=server.serve_forever,daemon=True)
                thread.start()
                try:
                    with sync_playwright() as p:
                        browser = p.chromium.launch()
                        try:
                            page = browser.new_page(viewport={"width": 1280,"height": 900})
                            page.set_default_timeout(8000)
                            errors = []
                            page.on("pageerror", lambda err: errors.append(str(err)))
                            page.goto(f"http://127.0.0.1:{server.server_port}")
                            page.locator("#rows tr").nth(2).wait_for()
                            self.assertTrue(page.locator("#metrics").get_by_text("Vencidos").is_visible())
                            page.locator("#filters [name=overdue]").check()
                            page.locator("#filters button").click()
                            expect(page.locator("#rows tr")).to_have_count(1)
                            page.locator("#rows tr").get_by_text("Wi-Fi indisponível no térreo").wait_for()
                            page.locator("#rows").get_by_role("button",name="Abrir").click()
                            page.locator("#detail [name=actor]").fill("Ana")
                            page.locator("#detail [name=note]").fill("Falha confirmada no setor")
                            page.locator("#detail").get_by_role("button",name="Salvar registro").click()
                            expect(page.locator("#detail")).to_contain_text("Falha confirmada no setor")
                            page.locator("#detail [name=action]").select_option("resolve")
                            page.locator("#detail [name=note]").fill("Conexão restabelecida e validada")
                            page.locator("#detail").get_by_role("button",name="Salvar registro").click()
                            expect(page.locator("#detail")).to_contain_text("Conexão restabelecida e validada")
                            expect(page.locator("#detail")).to_contain_text("Resolvido")
                            resolved = store.detail(1)
                            self.assertEqual(resolved["owner"], "Ana")
                            self.assertEqual(resolved["state"], "Resolvido")
                            self.assertEqual(resolved["events"][-1]["action"], "Resolvido")
                            expect(page.locator("#detail form")).to_have_count(0)
                            page.get_by_role("button",name="Inventário").click()
                            page.locator("#createAsset [name=code]").fill("NB-05")
                            page.locator("#createAsset [name=kind]").fill("Notebook")
                            page.locator("#createAsset [name=team]").fill("RH")
                            page.locator("#createAsset button").click()
                            asset=page.locator(".asset").filter(has_text="NB-05")
                            asset.wait_for()
                            asset.locator("[name=team]").fill("Compras")
                            asset.locator("[name=actor]").fill("Ana")
                            asset.get_by_role("button",name="Transferir").click()
                            expect(page.locator("#movements")).to_contain_text("NB-05 · RH → Compras")
                            self.assertEqual(store.movements()[0]["next"], "Compras")
                            page.set_viewport_size({"width":390,"height":844})
                            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"), page.evaluate("Array.from(document.querySelectorAll('*')).filter(e=>e.getBoundingClientRect().right>innerWidth && e.offsetWidth).slice(0,15).map(e=>[e.tagName,e.id,e.className,e.getBoundingClientRect().right])"))
                            page.get_by_role("button",name="Chamados",exact=True).click()
                            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"), page.evaluate("Array.from(document.querySelectorAll('*')).filter(e=>e.getBoundingClientRect().right>innerWidth && e.offsetWidth).slice(0,15).map(e=>[e.tagName,e.id,e.className,e.getBoundingClientRect().right])"))
                            self.assertEqual(errors,[])
                        finally:
                            browser.close()
                finally:
                    server.shutdown()
                    thread.join()
