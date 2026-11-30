import os
import shutil
import zipfile
import sys
import traceback
import time

BASE_DIR = r"C:\Users\User\.gemini\antigravity\scratch\heritage-ecommerce"
DIST_DIR = os.path.join(BASE_DIR, "dist")
ZIP_PATH = os.path.join(BASE_DIR, "googiehost-public_html.zip")

sys.path.append(BASE_DIR)

def run_build():
    t0 = time.time()
    print(">>> 1. Importing Flask app...", flush=True)
    import app
    from shopify_client import shopify_client
    client = app.app.test_client()

    print(">>> 2. Preparing dist directory...", flush=True)
    os.makedirs(DIST_DIR, exist_ok=True)

    routes = [
        ("/", "index.html"),
        ("/about", "about.html"),
        ("/cart", "cart.html"),
        ("/checkout", "checkout.html"),
        ("/categories", "categories.html"),
        ("/contact", "contact.html"),
        ("/faq", "faq.html"),
        ("/login", "login.html"),
        ("/register", "register.html"),
        ("/account", "account.html"),
        ("/track-order", "track-order.html"),
        ("/wishlist", "wishlist.html"),
        ("/shop", "shop.html"),
        ("/bridal", "bridal.html"),
        ("/wedding", "wedding.html"),
        ("/festive", "festive.html"),
        ("/party", "party.html"),
        ("/accessories", "accessories.html"),
        ("/policies/privacy", "policies/privacy.html"),
        ("/policies/returns", "policies/returns.html"),
        ("/policies/shipping", "policies/shipping.html"),
        ("/policies/terms", "policies/terms.html"),
    ]

    products = shopify_client.fetch_products()
    for p in products:
        slug = p["slug"]
        routes.append((f"/product/{slug}", f"product/{slug}.html"))

    filtered_shops = [
        ("/shop?occasion=Party", "shop/party.html"),
        ("/shop?occasion=Bridal", "shop/bridal.html"),
        ("/shop?category=Lehengas", "shop/lehengas.html"),
        ("/shop?category=Sarees", "shop/sarees.html"),
        ("/shop?category=Kurtas", "shop/kurtas.html"),
        ("/shop?category=Accessories", "shop/accessories.html"),
    ]
    routes.extend(filtered_shops)

    print(f">>> 3. Pre-rendering {len(routes)} pages...", flush=True)
    rendered_count = 0
    for route, dest_rel in routes:
        try:
            resp = client.get(route)
            if resp.status_code in [200, 302]:
                if resp.status_code == 302:
                    target = resp.headers.get("Location")
                    resp = client.get(target)

                html = resp.data.decode("utf-8")
                dest_file = os.path.join(DIST_DIR, dest_rel)
                os.makedirs(os.path.dirname(dest_file), exist_ok=True)
                with open(dest_file, "w", encoding="utf-8") as f:
                    f.write(html)

                base_name, ext = os.path.splitext(dest_rel)
                if base_name != "index":
                    index_dest = os.path.join(DIST_DIR, base_name, "index.html")
                    os.makedirs(os.path.dirname(index_dest), exist_ok=True)
                    with open(index_dest, "w", encoding="utf-8") as f:
                        f.write(html)
                rendered_count += 1
        except Exception as e:
            print(f"Error rendering {route}: {e}", flush=True)

    print(f"Rendered {rendered_count} pages successfully.", flush=True)

    print(">>> 4. Copying static assets (css, js, images)...", flush=True)
    static_src = os.path.join(BASE_DIR, "static")
    static_dst = os.path.join(DIST_DIR, "static")
    shutil.copytree(static_src, static_dst, dirs_exist_ok=True)

    for sub in ["css", "js", "images"]:
        src_sub = os.path.join(static_src, sub)
        dst_sub = os.path.join(DIST_DIR, sub)
        if os.path.exists(src_sub):
            shutil.copytree(src_sub, dst_sub, dirs_exist_ok=True)

    print(">>> 5. Writing .htaccess...", flush=True)
    htaccess_content = r"""# GoogieHost / Apache Configuration
RewriteEngine On
RewriteBase /

# Explicit API Routing
RewriteRule ^api/checkout/?$ api/checkout/index.php [L,QSA]
RewriteRule ^api/products/?$ api/products/index.php [L,QSA]
RewriteRule ^api/payment/callback/jazzcash/?$ api/payment/callback/jazzcash.php [L,QSA]
RewriteRule ^api/payment/callback/easypaisa/?$ api/payment/callback/easypaisa.php [L,QSA]
RewriteRule ^api/payment/callback/card/?$ api/payment/callback/card.php [L,QSA]

# Dynamic Live Product Pages (reflects Admin edits & newly added products automatically)
RewriteRule ^product/([^/]+)/?$ product/view.php?slug=$1 [L,QSA]

# Protected Owner/Admin PHP Routing
RewriteRule ^admin/?$ admin/index.php [L,QSA]
RewriteRule ^admin/orders/?$ admin/orders.php [L,QSA]
RewriteRule ^admin/login/?$ admin/login.php [L,QSA]
RewriteRule ^admin/setup/?$ admin/setup.php [L,QSA]
RewriteRule ^admin/reset-password/?$ admin/reset.php [L,QSA]
RewriteRule ^admin/logout/?$ admin/logout.php [L,QSA]

# Remove .html extension
RewriteCond %{REQUEST_FILENAME} !-d
RewriteCond %{REQUEST_FILENAME}.html -f
RewriteRule ^([^.]+)$ $1.html [NC,L]

# Custom Error Document
ErrorDocument 404 /index.html
"""
    with open(os.path.join(DIST_DIR, ".htaccess"), "w", encoding="utf-8") as f:
        f.write(htaccess_content)

    print(">>> 6. Ensuring PHP API handlers...", flush=True)
    api_dir = os.path.join(DIST_DIR, "api", "checkout")
    os.makedirs(api_dir, exist_ok=True)
    callback_dir = os.path.join(DIST_DIR, "api", "payment", "callback")
    os.makedirs(callback_dir, exist_ok=True)
    php_api_path = os.path.join(api_dir, "index.php")
    # Only write index.php if not existing
    if not os.path.exists(php_api_path) or os.path.getsize(php_api_path) == 0:
        with open(php_api_path, "w", encoding="utf-8") as f:
            f.write("<?php // Managed API Endpoint ?>")

    # Seed dist/admin/data/products.json if not present yet
    admin_data_dir = os.path.join(DIST_DIR, "admin", "data")
    os.makedirs(admin_data_dir, exist_ok=True)
    products_json_path = os.path.join(admin_data_dir, "products.json")
    if not os.path.exists(products_json_path):
        import json as _json
        with open(products_json_path, "w", encoding="utf-8") as pf:
            _json.dump(products, pf, indent=2, ensure_ascii=False)

    print(">>> 7. Creating googiehost-public_html.zip...", flush=True)
    temp_zip = ZIP_PATH + ".tmp"
    if os.path.exists(temp_zip):
        os.remove(temp_zip)

    with zipfile.ZipFile(temp_zip, "w", zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk(DIST_DIR):
            for file in files:
                full_path = os.path.join(root, file)
                rel_path = os.path.relpath(full_path, DIST_DIR)
                zipf.write(full_path, rel_path)

    if os.path.exists(ZIP_PATH):
        try:
            os.remove(ZIP_PATH)
        except Exception:
            pass
    shutil.move(temp_zip, ZIP_PATH)

    size_mb = os.path.getsize(ZIP_PATH) / (1024 * 1024)
    dt = time.time() - t0
    print(f"\n==========================================", flush=True)
    print(f"PRODUCTION BUILD SUCCESSFUL in {dt:.1f}s!", flush=True)
    print(f"Package: {ZIP_PATH} ({size_mb:.2f} MB)", flush=True)
    print(f"==========================================", flush=True)

if __name__ == "__main__":
    try:
        run_build()
    except Exception as e:
        traceback.print_exc()

