#!/usr/bin/env python3
"""
CSSDeals New Product Monitor - Versión para Render (VPS gratuito)
=================================================================
Idéntico al script original pero adaptado para correr en Render.com
como Background Worker.

Las variables sensibles se leen de variables de entorno (Environment Variables)
en lugar de estar hardcodeadas en el código.
"""

import requests
import json
import time
import os
import sys
from datetime import datetime
from pathlib import Path

# ============================================================
# CONFIGURACIÓN via variables de entorno
# ============================================================

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
CHECK_INTERVAL = int(os.environ.get("CHECK_INTERVAL", "120"))

# En Render usamos /tmp para persistencia temporal (se pierde en redeploy)
# Para persistencia real podríamos usar Redis, pero para este caso alcanza
SEEN_FILE = Path("/tmp/cssdeals_seen_ids.json")

# ============================================================
# API de CSSDeals
# ============================================================

BASE_URL = "https://cssdeals.com/api"
PRODUCT_URL = f"{BASE_URL}/product"
CATEGORY_URL = f"{BASE_URL}/category/tree"
PRODUCT_DETAIL_URL = "https://cssdeals.com/product-detail.html?itemid="

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://cssdeals.com/",
}

# ============================================================
# Funciones de utilidad
# ============================================================

def load_seen_ids() -> set:
    if SEEN_FILE.exists():
        try:
            with open(SEEN_FILE, "r") as f:
                data = json.load(f)
                return set(data.get("seen_ids", []))
        except (json.JSONDecodeError, KeyError):
            return set()
    return set()


def save_seen_ids(seen_ids: set):
    with open(SEEN_FILE, "w") as f:
        json.dump({
            "seen_ids": list(seen_ids),
            "last_updated": datetime.now().isoformat()
        }, f)


def get_categories() -> dict:
    try:
        resp = requests.get(CATEGORY_URL, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        categories = {}
        if data.get("code") == 0 and data.get("data"):
            for parent in data["data"]:
                categories[str(parent["id"])] = parent["name"]
                if parent.get("children"):
                    for child in parent["children"]:
                        categories[str(child["id"])] = f"{parent['name']} > {child['name']}"
        return categories
    except Exception as e:
        print(f"[ERROR] Categorías: {e}", flush=True)
        return {}


def get_latest_products(page: int = 1, page_size: int = 20) -> list:
    params = {"fields": 1, "page": page, "pageSize": page_size}
    try:
        resp = requests.get(PRODUCT_URL, params=params, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        if data.get("code") == 0 and data.get("data", {}).get("records"):
            return data["data"]["records"]
        return []
    except Exception as e:
        print(f"[ERROR] Productos: {e}", flush=True)
        return []


def get_product_price(product: dict) -> str:
    skus = product.get("skus", [])
    if skus and isinstance(skus, list) and len(skus) > 0:
        price = skus[0].get("price")
        if price is not None:
            return f"¥{price}"
    return "Precio no disponible"


def escape_markdown(text: str) -> str:
    chars = ['_', '*', '[', ']', '(', ')', '~', '`', '>', '#', '+', '-', '=', '|', '{', '}', '.', '!']
    for c in chars:
        text = text.replace(c, f"\\{c}")
    return text


# ============================================================
# Telegram
# ============================================================

def send_telegram(message: str) -> bool:
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": message, "disable_web_page_preview": False}
    try:
        resp = requests.post(url, json=payload, timeout=10)
        return resp.status_code == 200
    except Exception as e:
        print(f"[ERROR] Telegram: {e}", flush=True)
        return False


# ============================================================
# Monitor principal
# ============================================================

def check_new_products(seen_ids: set, categories: dict) -> set:
    products = get_latest_products(page=1, page_size=20)
    if not products:
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Sin respuesta de la API", flush=True)
        return seen_ids

    new_products = []
    for product in products:
        pid = product.get("id")
        if pid and pid not in seen_ids:
            new_products.append(product)
            seen_ids.add(pid)

    if new_products:
        print(f"[{datetime.now().strftime('%H:%M:%S')}] {len(new_products)} producto(s) nuevo(s)!", flush=True)
        for i, product in enumerate(new_products[:10]):
            title = product.get("title", "Sin título")[:120]
            cat_id = str(product.get("categoryId", ""))
            cat_name = categories.get(cat_id, f"Cat. {cat_id}")
            price = get_product_price(product)
            link = f"{PRODUCT_DETAIL_URL}{product.get('id', '')}"

            msg = (
                f"🛍 Nuevo producto en CSSDeals!\n"
                f"📦 {title}\n"
                f"📂 {cat_name}\n"
                f"💰 {price}\n"
                f"🔗 {link}"
            )
            send_telegram(msg)
            if i < len(new_products) - 1:
                time.sleep(1)

        if len(new_products) > 10:
            send_telegram(f"... y {len(new_products) - 10} productos nuevos más en cssdeals.com")

        save_seen_ids(seen_ids)
    else:
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Sin novedades. Total: {len(seen_ids)}", flush=True)

    return seen_ids


def initial_scan(seen_ids: set) -> set:
    print("Escaneo inicial...", flush=True)
    for page in range(1, 4):
        products = get_latest_products(page=page, page_size=20)
        for product in products:
            pid = product.get("id")
            if pid:
                seen_ids.add(pid)
        print(f"  Página {page}: {len(products)} productos", flush=True)
        time.sleep(1)
    save_seen_ids(seen_ids)
    print(f"Escaneo inicial: {len(seen_ids)} productos registrados.", flush=True)
    return seen_ids


def main():
    print("=== CSSDeals Monitor (Render) ===", flush=True)

    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("ERROR: Configura TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_ID en Environment Variables", flush=True)
        sys.exit(1)

    seen_ids = load_seen_ids()
    print(f"{len(seen_ids)} productos previamente registrados", flush=True)

    categories = get_categories()
    print(f"{len(categories)} categorías cargadas", flush=True)

    if len(seen_ids) == 0:
        seen_ids = initial_scan(seen_ids)
        send_telegram(
            "✅ CSSDeals Monitor iniciado en Render!\n"
            f"Monitoreando {len(seen_ids)} productos.\n"
            "Recibirás notificaciones de productos nuevos."
        )
    else:
        send_telegram(f"🔄 CSSDeals Monitor reiniciado. {len(seen_ids)} productos registrados.")

    print(f"Monitoreando cada {CHECK_INTERVAL}s...", flush=True)

    cycle = 0
    while True:
        try:
            if cycle % 50 == 0 and cycle > 0:
                categories = get_categories()
            seen_ids = check_new_products(seen_ids, categories)
            cycle += 1
            time.sleep(CHECK_INTERVAL)
        except KeyboardInterrupt:
            save_seen_ids(seen_ids)
            break
        except Exception as e:
            print(f"[ERROR] {e}", flush=True)
            time.sleep(30)


if __name__ == "__main__":
    main()
