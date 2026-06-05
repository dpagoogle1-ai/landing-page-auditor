"""
Selenium scraper — reemplaza Playwright para compatibilidad con Windows + asyncio.
Corre en un thread executor para no bloquear el event loop de FastAPI.
"""
import asyncio
import time
from dataclasses import dataclass
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException
from webdriver_manager.chrome import ChromeDriverManager

SCREENSHOTS_DIR = Path(__file__).parent.parent / "output" / "screenshots"
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

TIMEOUT_SECONDS = 30


@dataclass
class ScrapeResult:
    html_content: str
    screenshot_desktop: bytes
    screenshot_mobile: bytes
    page_title: str
    meta_description: str


def _make_driver(width: int, height: int, mobile: bool = False) -> webdriver.Chrome:
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument(f"--window-size={width},{height}")
    options.add_argument("--log-level=3")
    options.add_argument("--silent")
    options.add_experimental_option("excludeSwitches", ["enable-logging"])

    if mobile:
        mobile_emulation = {
            "deviceMetrics": {"width": width, "height": height, "pixelRatio": 3.0},
            "userAgent": (
                "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                "AppleWebKit/605.1.15 (KHTML, like Gecko) "
                "Version/17.0 Mobile/15E148 Safari/604.1"
            ),
        }
        options.add_experimental_option("mobileEmulation", mobile_emulation)
    else:
        options.add_argument(
            "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        )

    service = Service(ChromeDriverManager().install())
    return webdriver.Chrome(service=service, options=options)


def _scrape_sync(url: str) -> ScrapeResult:
    """Scraping síncrono con Selenium — se ejecuta en thread executor."""

    # ── Desktop ────────────────────────────────────────────────────────────
    driver = _make_driver(1440, 900)
    try:
        driver.set_page_load_timeout(TIMEOUT_SECONDS)
        driver.get(url)

        # Esperar a que el body cargue
        try:
            WebDriverWait(driver, TIMEOUT_SECONDS).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
        except TimeoutException:
            pass

        # Scroll para cargar lazy content
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(1)
        driver.execute_script("window.scrollTo(0, 0);")
        time.sleep(0.5)

        html_content = driver.page_source
        page_title = driver.title
        try:
            meta_desc = driver.execute_script(
                "return document.querySelector('meta[name=\"description\"]')?.content || ''"
            )
        except Exception:
            meta_desc = ""

        # Screenshot desktop — expandir ventana al alto total de la página
        total_height = driver.execute_script("return document.body.scrollHeight")
        driver.set_window_size(1440, max(total_height, 900))
        time.sleep(0.3)
        screenshot_desktop = driver.get_screenshot_as_png()

    finally:
        driver.quit()

    # ── Mobile ─────────────────────────────────────────────────────────────
    driver_m = _make_driver(390, 844, mobile=True)
    try:
        driver_m.set_page_load_timeout(TIMEOUT_SECONDS)
        driver_m.get(url)

        try:
            WebDriverWait(driver_m, TIMEOUT_SECONDS).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
        except TimeoutException:
            pass

        driver_m.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(1)
        driver_m.execute_script("window.scrollTo(0, 0);")
        time.sleep(0.5)

        total_height_m = driver_m.execute_script("return document.body.scrollHeight")
        driver_m.set_window_size(390, max(total_height_m, 844))
        time.sleep(0.3)
        screenshot_mobile = driver_m.get_screenshot_as_png()

    finally:
        driver_m.quit()

    return ScrapeResult(
        html_content=html_content,
        screenshot_desktop=screenshot_desktop,
        screenshot_mobile=screenshot_mobile,
        page_title=page_title,
        meta_description=meta_desc,
    )


async def scrape_url(url: str) -> ScrapeResult:
    """Wrapper async — corre Selenium en un thread para no bloquear FastAPI."""
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _scrape_sync, url)


def delete_screenshots(filenames: list[str]) -> None:
    for name in filenames:
        path = SCREENSHOTS_DIR / name
        if path.exists():
            path.unlink()
