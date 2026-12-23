#!/usr/bin/env python3
"""Playwright(headless Chromium)로 실제 runserver 화면을 캡처한다.

  viewport 1440×900, device_scale_factor=2 → 2880×1800 PNG
  docs/screenshots/*.png 로 저장, 콘솔 에러 0 확인.

사용: python scripts/capture_screenshots.py [--base http://127.0.0.1:8765] [--only 01_overview_map]
"""
from __future__ import annotations

import argparse
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "screenshots"

PAGES = [
    ("01_overview_map", "/", "#seoul-map path.district-path"),
    ("02_industries_growth", "/industries/?year=2024&industry=Q", "#trend-chart path"),
    ("03_district_compare", "/districts/?a=강남구&b=금천구&year=2024", "#c-bars .cb-bar"),
    ("04_policy_proposal", "/policy/", "#p-bars .pbar-bar"),
    ("05_report", "/report/?tab=growth", "#panel-growth .md-table"),
    ("06_lq_heatmap", "/districts/?tab=lq", "#lq-heat .lq-cell"),
    ("07_business_district", "/districts/?tab=bd", "#bd-map .bd-badge"),
]


def wait_server(base: str, timeout: float = 30.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            with urllib.request.urlopen(base + "/api/filters/", timeout=3) as r:
                if r.status == 200:
                    return
        except Exception:
            time.sleep(0.4)
    raise RuntimeError("server did not start")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8765")
    ap.add_argument("--only", default=None)
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    wait_server(args.base)
    errors: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2,
                                  locale="ko-KR")
        page = ctx.new_page()
        page.on("console", lambda m: errors.append(f"[console.{m.type}] {m.text}") if m.type in ("error",) else None)
        page.on("pageerror", lambda e: errors.append(f"[pageerror] {e}"))
        page.on("requestfailed", lambda r: errors.append(f"[requestfailed] {r.url} {r.failure}"))

        for name, path, selector in PAGES:
            if args.only and args.only not in name:
                continue
            page.goto(args.base + path, wait_until="networkidle")
            try:
                page.wait_for_selector(selector, timeout=8000)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"[selector] {name}: {selector} not found ({exc})")
            page.wait_for_timeout(900)
            out = OUT / f"{name}.png"
            page.screenshot(path=str(out))
            print("captured", out.relative_to(ROOT), out.stat().st_size)

        browser.close()

    if errors:
        print("\nERRORS:", file=sys.stderr)
        for e in errors:
            print("  ", e, file=sys.stderr)
        sys.exit(1)
    print("console errors: 0")


if __name__ == "__main__":
    main()
