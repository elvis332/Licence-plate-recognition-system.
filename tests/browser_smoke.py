"""Actual Chromium smoke test of built React, frontend proxy and FastAPI.

Run explicitly in CI; not part of hardware or model accuracy tests.
"""
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
PASSWORD="CI-only-account-123!"

def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        return sock.getsockname()[1]

def wait_ready(url,proc):
    for _ in range(100):
        if proc.poll() is not None:
            raise RuntimeError("Service exited before readiness")
        try:
            with urllib.request.urlopen(url,timeout=1) as response:
                if response.status==200:return
        except OSError:
            time.sleep(.2)
    raise RuntimeError("Service readiness timed out")

def main():
    with tempfile.TemporaryDirectory() as tmp:
        api,web=free_port(),free_port()
        while api==web:web=free_port()
        env={**os.environ,"LPR_LOCAL_NO_AUTH":"false","LPR_SECURE_COOKIES":"false",
             "LPR_DB_PATH":str(Path(tmp)/"test.sqlite3"),"LPR_API_PORT":str(api),
             "LPR_WEB_PORT":str(web),"LPR_WEB_HOST":"127.0.0.1"}
        seed="""from backend.app import storage, accounts
storage.init_db()
for name,role in [('testadmin','ADMIN'),('testoperator','OPERATOR'),('testviewer','VIEWER')]:
    accounts.create_user(name,'CI-only-account-123!',role,'TEST')
"""
        subprocess.run([sys.executable,"-c",seed],cwd=ROOT,env=env,check=True)
        processes=[]
        try:
            backend=subprocess.Popen([sys.executable,"-m","scripts.start_api"],cwd=ROOT,env=env)
            processes.append(backend)
            wait_ready(f"http://127.0.0.1:{api}/api/health",backend)
            frontend=subprocess.Popen([sys.executable,"-m","scripts.serve_frontend"],cwd=ROOT,env=env)
            processes.append(frontend)
            url=f"http://127.0.0.1:{web}"
            wait_ready(url+"/api/health",frontend)
            with sync_playwright() as p:
                browser=p.chromium.launch()
                for role in ("admin","operator","viewer"):
                    context=browser.new_context(accept_downloads=True)
                    page=context.new_page()
                    errors=[]
                    page.on("pageerror",lambda error:errors.append(str(error)))
                    page.goto(url)
                    page.get_by_label("Username",exact=True).fill("test"+role)
                    page.get_by_label("Administrator password",exact=True).fill(PASSWORD)
                    page.get_by_role("button",name="Sign in",exact=True).click()
                    expect(page.get_by_role("heading",name="Access Control Center",exact=True)).to_be_visible()
                    expect(page.locator("html")).to_have_attribute("lang","en")
                    nav=page.get_by_role("navigation",name="Navigation")
                    for title in ("Cameras","Authorized Vehicles","Access Events","System Health","Overview"):
                        nav.get_by_role("button",name=title,exact=True).click()
                        expect(page.locator("main h1")).to_be_visible()
                        if title=="Cameras":
                            expect(page.get_by_role("button",name="Add camera",exact=True).first).to_have_count(0 if role!="admin" else 1)
                        if title=="System Health":
                            expect(page.get_by_text("Camera health alerts",exact=True)).to_be_visible()
                        if title=="Authorized Vehicles":
                            button=page.get_by_role("button",name="Register vehicle",exact=True)
                            if role=="viewer":
                                expect(button).to_have_count(0)
                            else:
                                expect(button.first).to_be_visible()
                                button.first.click()
                                dialog=page.get_by_role("dialog")
                                expect(dialog).to_be_visible()
                                expect(dialog.get_by_label("License plate",exact=False)).to_be_focused()
                                page.keyboard.press("Escape")
                                expect(dialog).to_have_count(0)
                                expect(button.first).to_be_focused()
                        if title=="Access Events":
                            expect(page.get_by_role("button",name="Export Excel",exact=True)).to_have_count(0 if role=="viewer" else 1)
                    visitor_nav=nav.get_by_role("button",name="Visitors & reception",exact=True)
                    if role=="viewer":
                        expect(visitor_nav).to_have_count(0)
                    else:
                        visitor_nav.click()
                        expect(page.get_by_role("heading",name="Intercom / unexpected visitor")).to_be_visible()
                        plate_input=page.locator("form").filter(has=page.get_by_role("button",name="Create reception request"))
                        plate_input.get_by_label("License plate").fill("ABC1234" if role=="admin" else "DEF1234")
                        plate_input.get_by_role("button",name="Create reception request").click()
                        expect(page.get_by_role("button",name="Review",exact=True).first).to_be_visible()
                        page.get_by_role("button",name="Review",exact=True).first.click()
                        review=page.locator("form").filter(has=page.get_by_role("button",name="Approve permission"))
                        review.get_by_label("Host / department").fill("Reception")
                        review.get_by_role("button",name="Approve permission").click()
                        expect(page.get_by_role("button",name="Cancel review")).to_have_count(0)
                    accounts=nav.get_by_role("button",name="Accounts & audit",exact=True)
                    if role=="admin":
                        accounts.click()
                        expect(page.get_by_text("testviewer",exact=True)).to_be_visible()
                    else:
                        expect(accounts).to_have_count(0)
                    gate=nav.get_by_role("button",name="Gate policy · simulation",exact=True)
                    if role=="admin":
                        gate.click()
                        expect(page.get_by_role("heading",name="Gate policy · simulation",exact=True)).to_be_visible()
                        expect(page.get_by_role("combobox",name="Equipment arrangement (hypothetical)",exact=True)).to_be_visible()
                        page.get_by_role("combobox",name="Equipment arrangement (hypothetical)",exact=True).select_option("MAIN_OUTSIDE")
                        page.get_by_role("button",name="Save simulation policy",exact=True).click()
                        expect(page.get_by_text("Simulation settings saved",exact=True)).to_be_visible()
                    else:
                        expect(gate).to_have_count(0)
                    page.get_by_role("button",name="繁體中文").click()
                    expect(page.locator("html")).to_have_attribute("lang","zh-Hant")
                    expect(page.get_by_role("navigation",name="導覽").get_by_role("button",name="總覽",exact=True)).to_be_visible()
                    page.get_by_role("button",name="登出",exact=True).click()
                    expect(page.get_by_role("button",name="登入",exact=True)).to_be_visible()
                    assert not errors,errors
                    context.close()
                browser.close()
        finally:
            for proc in reversed(processes):
                proc.terminate()
                try:proc.wait(timeout=10)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()

if __name__=="__main__":
    main()
