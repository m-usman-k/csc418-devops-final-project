import os
import pytest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service


@pytest.fixture(scope="session")
def base_url():
    return os.environ.get("BASE_URL", "http://localhost:8090")


@pytest.fixture(scope="function")
def driver(request):
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1280,900")
    options.binary_location = "/usr/bin/chromium"

    service = Service("/usr/bin/chromedriver")
    browser = webdriver.Chrome(service=service, options=options)
    browser.implicitly_wait(5)
    yield browser

    screenshot_dir = os.path.join("test-results", "screenshots")
    os.makedirs(screenshot_dir, exist_ok=True)
    rep = getattr(request.node, "rep_call", None)
    if rep and rep.failed:
        browser.save_screenshot(os.path.join(screenshot_dir, f"FAILED_{request.node.name}.png"))
    browser.quit()


@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    setattr(item, f"rep_{rep.when}", rep)
