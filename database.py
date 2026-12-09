"""
Database management for Jumma Couture By Noman Store
Manages SQLite store data: Customer accounts, Orders, Wishlists, Reviews, and Manual Payment Auditing
"""
import os
import sqlite3
import json
import hashlib
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "heritage.db")

VALID_PAYMENT_STATUSES = [
    "Unpaid",
    "Pending Verification",
    "Awaiting Payment Verification",
    "Paid",
    "Rejected",
    "Failed",
    "Refunded"
]
VALID_ORDER_STATUSES = ["Pending", "Confirmed", "Processing", "Shipped", "Delivered", "Cancelled"]


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def hash_password(password):
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def hash_admin_password(password: str) -> str:
    """Secure salted PBKDF2-SHA256 password hashing for Owner/Admin accounts"""
    return generate_password_hash(password, method="pbkdf2:sha256", salt_length=16)


def verify_admin_password(password_hash: str, password: str) -> bool:
    """Constant-time verification of salted admin password hash"""
    if not password_hash or not password:
        return False
    return check_password_hash(password_hash, password)


def init_db():
    conn = get_connection()
    c = conn.cursor()

    # Users table
    c.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        phone TEXT,
        address TEXT,
        city TEXT,
        country TEXT,
        postal_code TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Orders table (Manual Payment with Verification Workflow)
    c.execute("""
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_number TEXT UNIQUE NOT NULL,
        user_id INTEGER,
        customer_name TEXT NOT NULL,
        customer_email TEXT,
        customer_phone TEXT NOT NULL,
        country TEXT NOT NULL,
        city TEXT NOT NULL,
        state TEXT,
        address TEXT NOT NULL,
        postal_code TEXT,
        delivery_instructions TEXT,
        items_json TEXT NOT NULL,
        subtotal REAL NOT NULL,
        shipping_fee REAL NOT NULL,
        tax_amount REAL NOT NULL,
        total_amount REAL NOT NULL,
        currency TEXT NOT NULL,
        payment_method TEXT NOT NULL,
        payment_status TEXT NOT NULL DEFAULT 'Payment Verification Pending',
        transaction_id TEXT NOT NULL,
        receipt_path TEXT,
        shopify_order_id TEXT,
        shopify_sync_status TEXT NOT NULL,
        tracking_status TEXT NOT NULL,
        tracking_number TEXT,
        carrier TEXT,
        order_status TEXT NOT NULL DEFAULT 'Pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Check and migrate columns if needed
    c.execute("PRAGMA table_info(orders)")
    columns = [row["name"] for row in c.fetchall()]
    if "receipt_path" not in columns:
        try:
            c.execute("ALTER TABLE orders ADD COLUMN receipt_path TEXT")
        except Exception:
            pass
    if "delivery_instructions" not in columns:
        try:
            c.execute("ALTER TABLE orders ADD COLUMN delivery_instructions TEXT")
        except Exception:
            pass
    if "order_status" not in columns:
        try:
            c.execute("ALTER TABLE orders ADD COLUMN order_status TEXT DEFAULT 'Pending'")
        except Exception:
            pass
    for col_def in [
        ("verified_by", "TEXT"),
        ("verified_at", "TEXT"),
        ("rejection_reason", "TEXT"),
        ("notification_message", "TEXT"),
    ]:
        if col_def[0] not in columns:
            try:
                c.execute(f"ALTER TABLE orders ADD COLUMN {col_def[0]} {col_def[1]}")
            except Exception:
                pass

    # Payment Verification Audit Log Table
    c.execute("""
    CREATE TABLE IF NOT EXISTS payment_audit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_number TEXT NOT NULL,
        action TEXT NOT NULL,
        admin_email TEXT,
        details TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Wishlist table
    c.execute("""
    CREATE TABLE IF NOT EXISTS wishlist (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL,
        product_slug TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(session_id, product_slug)
    )
    """)

    # Reviews table
    c.execute("""
    CREATE TABLE IF NOT EXISTS reviews (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_slug TEXT NOT NULL,
        author TEXT NOT NULL,
        rating INTEGER NOT NULL,
        comment TEXT NOT NULL,
        verified_purchase INTEGER DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Newsletter subscribers
    c.execute("""
    CREATE TABLE IF NOT EXISTS subscribers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    conn.commit()

    # Seed demo reviews if empty
    c.execute("SELECT COUNT(*) as count FROM reviews")
    if c.fetchone()["count"] == 0:
        seed_reviews = [
            ("zari-embroidered-lehenga", "Zainab Al-Mansoor (Dubai, UAE)", 5, "Breathtaking craftsmanship! The deep maroon velvet paired with golden zardozi exceeded my couture expectations. Paid via Bank Transfer and verified smoothly.", 1),
            ("zari-embroidered-lehenga", "Ayesha Malik (London, UK)", 5, "Ordered for my sister's wedding in Mayfair. Arrived in 4 days via DHL Express. Stitching fits like a glove!", 1),
            ("embellished-organza-saree", "Fatima Khan (Lahore, PK)", 5, "The dusty mauve tone and subtle gold foil are mesmerizing. Paid via Easypaisa and receipt was verified quickly.", 1),
            ("embellished-organza-saree", "Sana Mir (Toronto, Canada)", 5, "The organza drape is so graceful and lightweight. Jumma Couture is our new family favorite for festive collections.", 1),
            ("handwoven-silk-kurta-set", "Rabia Tariq (Karachi, PK)", 5, "Silk quality is 100% authentic pure Chanderi. Paid via JazzCash and verified within minutes.", 1),
            ("anarkali-suit-set", "Mariam Siddiqui (Riyadh, KSA)", 5, "The flare on this 24-kali gown is breathtaking. Royal yellow shade is exactly as pictured in the catalog.", 1)
        ]
        c.executemany("INSERT INTO reviews (product_slug, author, rating, comment, verified_purchase) VALUES (?, ?, ?, ?, ?)", seed_reviews)
        conn.commit()

    # Seed demo owner/client user
    c.execute("SELECT COUNT(*) as count FROM users WHERE email = 'owner@jummacouturebynoman.com'")
    if c.fetchone()["count"] == 0:
        c.execute("""
        INSERT INTO users (name, email, password_hash, phone, address, city, country, postal_code)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            "Muhammad Jumma (Owner)",
            "owner@jummacouturebynoman.com",
            hash_password("JummaOwner2026!"),
            "+92 308 1755403",
            "Jumma Couture Studio, Gulberg III",
            "Lahore",
            "Pakistan",
            "54000"
        ))
        conn.commit()

    # Owner / Admin Users Table (ZERO default/hardcoded passwords - Owner sets credentials during setup)
    c.execute("""
    CREATE TABLE IF NOT EXISTS admin_users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        recovery_hash TEXT NOT NULL,
        failed_attempts INTEGER NOT NULL DEFAULT 0,
        locked_until TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Persistent Products Table
    c.execute("""
    CREATE TABLE IF NOT EXISTS products (
        id TEXT PRIMARY KEY,
        slug TEXT UNIQUE NOT NULL,
        title TEXT NOT NULL,
        subtitle TEXT,
        description TEXT,
        category TEXT NOT NULL,
        occasion TEXT NOT NULL,
        occasions_json TEXT,
        collection TEXT,
        is_bridal INTEGER NOT NULL DEFAULT 0,
        base_price_pkr REAL NOT NULL,
        sale_price_pkr REAL NOT NULL,
        base_price_usd REAL NOT NULL DEFAULT 0,
        sale_price_usd REAL NOT NULL DEFAULT 0,
        sku TEXT,
        rating REAL DEFAULT 5.0,
        review_count INTEGER DEFAULT 0,
        fabric TEXT,
        care TEXT,
        fabric_details_json TEXT,
        embellishment_details TEXT,
        specifications_json TEXT,
        gallery_images_json TEXT,
        colors_json TEXT NOT NULL,
        sizes_json TEXT NOT NULL,
        is_featured INTEGER NOT NULL DEFAULT 1,
        is_bestseller INTEGER NOT NULL DEFAULT 0,
        is_new INTEGER NOT NULL DEFAULT 1,
        is_published INTEGER NOT NULL DEFAULT 1,
        sort_order INTEGER NOT NULL DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    conn.close()


def update_order_status(order_number: str, payment_status: str = None, order_status: str = None, tracking_status: str = None, carrier: str = None, tracking_number: str = None):
    """Updates order payment status, fulfillment status, and tracking information"""
    conn = get_connection()
    c = conn.cursor()

    updates = []
    params = []

    if payment_status:
        if payment_status not in VALID_PAYMENT_STATUSES:
            raise ValueError(f"Invalid payment status '{payment_status}'. Allowed: {VALID_PAYMENT_STATUSES}")
        updates.append("payment_status = ?")
        params.append(payment_status)

    if order_status:
        if order_status not in VALID_ORDER_STATUSES:
            raise ValueError(f"Invalid order status '{order_status}'. Allowed: {VALID_ORDER_STATUSES}")
        updates.append("order_status = ?")
        params.append(order_status)

    if tracking_status is not None:
        updates.append("tracking_status = ?")
        params.append(tracking_status)

    if carrier is not None:
        updates.append("carrier = ?")
        params.append(carrier)

    if tracking_number is not None:
        updates.append("tracking_number = ?")
        params.append(tracking_number)

    if not updates:
        conn.close()
        return False

    params.append(order_number)
    query = f"UPDATE orders SET {', '.join(updates)} WHERE order_number = ?"
    c.execute(query, params)
    conn.commit()
    conn.close()
    return True


def admin_exists() -> bool:
    """Returns True if the Owner/Admin account has already been configured."""
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) as cnt FROM admin_users")
    cnt = c.fetchone()["cnt"]
    conn.close()
    return cnt > 0


def get_admin_by_email(email: str):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM admin_users WHERE LOWER(email) = ?", (email.strip().lower(),))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None


def get_admin_by_id(admin_id: int):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM admin_users WHERE id = ?", (admin_id,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None


def create_owner_admin(email: str, password: str, recovery_phrase: str) -> bool:
    """One-time creation of the Owner/Admin account. Fails if an admin already exists."""
    if admin_exists():
        return False
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "INSERT INTO admin_users (email, password_hash, recovery_hash) VALUES (?, ?, ?)",
        (email.strip().lower(), hash_admin_password(password), hash_admin_password(recovery_phrase.strip()))
    )
    conn.commit()
    conn.close()
    return True


def update_admin_password(admin_id: int, new_password: str) -> bool:
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "UPDATE admin_users SET password_hash = ?, failed_attempts = 0, locked_until = NULL, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (hash_admin_password(new_password), admin_id)
    )
    conn.commit()
    conn.close()
    return True


def record_admin_failed_attempt(admin_id: int, max_attempts: int = 5, lock_minutes: int = 5):
    from datetime import timedelta
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT failed_attempts FROM admin_users WHERE id = ?", (admin_id,))
    row = c.fetchone()
    attempts = (row["failed_attempts"] if row else 0) + 1
    locked_until = None
    if attempts >= max_attempts:
        locked_until = (datetime.utcnow() + timedelta(minutes=lock_minutes)).isoformat()
    c.execute(
        "UPDATE admin_users SET failed_attempts = ?, locked_until = ? WHERE id = ?",
        (attempts, locked_until, admin_id)
    )
    conn.commit()
    conn.close()
    return attempts, locked_until


def clear_admin_failed_attempts(admin_id: int):
    conn = get_connection()
    c = conn.cursor()
    c.execute("UPDATE admin_users SET failed_attempts = 0, locked_until = NULL WHERE id = ?", (admin_id,))
    conn.commit()
    conn.close()


def _row_to_product_dict(row):
    d = dict(row)
    return {
        "id": d["id"],
        "slug": d["slug"],
        "title": d["title"],
        "subtitle": d.get("subtitle") or "",
        "description": d.get("description") or "",
        "category": d["category"],
        "occasion": d["occasion"],
        "occasions": json.loads(d.get("occasions_json") or "[]"),
        "collection": d.get("collection") or "",
        "is_bridal": bool(d.get("is_bridal")),
        "base_price_pkr": int(d["base_price_pkr"]),
        "sale_price_pkr": int(d["sale_price_pkr"]),
        "base_price_usd": int(d.get("base_price_usd") or round(d["base_price_pkr"] / 278)),
        "sale_price_usd": int(d.get("sale_price_usd") or round(d["sale_price_pkr"] / 278)),
        "sku": d.get("sku") or "",
        "rating": float(d.get("rating") or 5.0),
        "review_count": int(d.get("review_count") or 0),
        "fabric": d.get("fabric") or "",
        "care": d.get("care") or "Professional Dry Clean Only.",
        "fabric_details": json.loads(d.get("fabric_details_json") or "[]"),
        "embellishment_details": d.get("embellishment_details") or "",
        "specifications": json.loads(d.get("specifications_json") or "[]"),
        "gallery_images": json.loads(d.get("gallery_images_json") or "[]"),
        "colors": json.loads(d.get("colors_json") or "[]"),
        "sizes": json.loads(d.get("sizes_json") or "[]"),
        "is_featured": bool(d.get("is_featured")),
        "is_bestseller": bool(d.get("is_bestseller")),
        "is_new": bool(d.get("is_new")),
        "is_published": bool(d.get("is_published")),
        "sort_order": int(d.get("sort_order") or 0)
    }


def seed_products_if_empty(catalog_list):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) as cnt FROM products")
    if c.fetchone()["cnt"] == 0:
        for idx, p in enumerate(catalog_list):
            occasions = p.get("occasions") or ([p["occasion"]] if p.get("occasion") else [])
            c.execute("""
                INSERT INTO products (
                    id, slug, title, subtitle, description, category, occasion, occasions_json,
                    collection, is_bridal, base_price_pkr, sale_price_pkr, base_price_usd, sale_price_usd,
                    sku, rating, review_count, fabric, care, fabric_details_json, embellishment_details,
                    specifications_json, gallery_images_json, colors_json, sizes_json,
                    is_featured, is_bestseller, is_new, is_published, sort_order
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                p["id"], p["slug"], p["title"], p.get("subtitle", ""), p.get("description", ""),
                p["category"], p["occasion"], json.dumps(occasions),
                p.get("collection", ""), 1 if p.get("is_bridal") else 0,
                p["base_price_pkr"], p["sale_price_pkr"], p.get("base_price_usd", 0), p.get("sale_price_usd", 0),
                p.get("sku", ""), p.get("rating", 5.0), p.get("review_count", 0),
                p.get("fabric", ""), p.get("care", ""), json.dumps(p.get("fabric_details", [])),
                p.get("embellishment_details", ""), json.dumps(p.get("specifications", [])),
                json.dumps(p.get("gallery_images", [])), json.dumps(p.get("colors", [])),
                json.dumps(p.get("sizes", ["XS", "S", "M", "L", "XL"])),
                1 if p.get("is_featured", True) else 0,
                1 if p.get("is_bestseller", False) else 0,
                1 if p.get("is_new", True) else 0,
                1 if p.get("is_published", True) else 0,
                idx
            ))
        conn.commit()
    conn.close()


def get_all_products(published_only: bool = True):
    conn = get_connection()
    c = conn.cursor()
    if published_only:
        c.execute("SELECT * FROM products WHERE is_published = 1 ORDER BY sort_order ASC, created_at DESC")
    else:
        c.execute("SELECT * FROM products ORDER BY sort_order ASC, created_at DESC")
    rows = c.fetchall()
    conn.close()
    return [_row_to_product_dict(r) for r in rows]


def get_product_by_id(product_id: str):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM products WHERE id = ?", (product_id,))
    row = c.fetchone()
    conn.close()
    return _row_to_product_dict(row) if row else None


def upsert_product(p: dict):
    conn = get_connection()
    c = conn.cursor()
    occasions = p.get("occasions") or ([p["occasion"]] if p.get("occasion") else [])
    c.execute("""
        INSERT INTO products (
            id, slug, title, subtitle, description, category, occasion, occasions_json,
            collection, is_bridal, base_price_pkr, sale_price_pkr, base_price_usd, sale_price_usd,
            sku, rating, review_count, fabric, care, fabric_details_json, embellishment_details,
            specifications_json, gallery_images_json, colors_json, sizes_json,
            is_featured, is_bestseller, is_new, is_published, sort_order, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(id) DO UPDATE SET
            slug=excluded.slug,
            title=excluded.title,
            subtitle=excluded.subtitle,
            description=excluded.description,
            category=excluded.category,
            occasion=excluded.occasion,
            occasions_json=excluded.occasions_json,
            collection=excluded.collection,
            is_bridal=excluded.is_bridal,
            base_price_pkr=excluded.base_price_pkr,
            sale_price_pkr=excluded.sale_price_pkr,
            base_price_usd=excluded.base_price_usd,
            sale_price_usd=excluded.sale_price_usd,
            sku=excluded.sku,
            fabric=excluded.fabric,
            care=excluded.care,
            fabric_details_json=excluded.fabric_details_json,
            embellishment_details=excluded.embellishment_details,
            specifications_json=excluded.specifications_json,
            gallery_images_json=excluded.gallery_images_json,
            colors_json=excluded.colors_json,
            sizes_json=excluded.sizes_json,
            is_featured=excluded.is_featured,
            is_bestseller=excluded.is_bestseller,
            is_new=excluded.is_new,
            is_published=excluded.is_published,
            updated_at=CURRENT_TIMESTAMP
    """, (
        p["id"], p["slug"], p["title"], p.get("subtitle", ""), p.get("description", ""),
        p["category"], p["occasion"], json.dumps(occasions),
        p.get("collection", ""), 1 if p.get("is_bridal") else 0,
        p["base_price_pkr"], p["sale_price_pkr"], p.get("base_price_usd", 0), p.get("sale_price_usd", 0),
        p.get("sku", ""), p.get("rating", 5.0), p.get("review_count", 0),
        p.get("fabric", ""), p.get("care", "Professional Dry Clean Only."), json.dumps(p.get("fabric_details", [])),
        p.get("embellishment_details", ""), json.dumps(p.get("specifications", [])),
        json.dumps(p.get("gallery_images", [])), json.dumps(p.get("colors", [])),
        json.dumps(p.get("sizes", ["XS", "S", "M", "L", "XL"])),
        1 if p.get("is_featured", True) else 0,
        1 if p.get("is_bestseller", False) else 0,
        1 if p.get("is_new", True) else 0,
        1 if p.get("is_published", True) else 0,
        p.get("sort_order", 100)
    ))
    conn.commit()
    conn.close()


def delete_product_by_id(product_id: str) -> bool:
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM products WHERE id = ?", (product_id,))
    changed = c.rowcount > 0
    conn.commit()
    conn.close()
    return changed


def set_product_published(product_id: str, is_published: bool) -> bool:
    conn = get_connection()
    c = conn.cursor()
    c.execute("UPDATE products SET is_published = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (1 if is_published else 0, product_id))
    changed = c.rowcount > 0
    conn.commit()
    conn.close()
    return changed


def log_payment_audit(order_number: str, action: str, admin_email: str = None, details: str = None):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "INSERT INTO payment_audit_logs (order_number, action, admin_email, details) VALUES (?, ?, ?, ?)",
        (order_number, action, admin_email or "system", details or "")
    )
    conn.commit()
    conn.close()


def get_payment_audit_logs(order_number: str = None):
    conn = get_connection()
    c = conn.cursor()
    if order_number:
        c.execute("SELECT * FROM payment_audit_logs WHERE order_number = ? ORDER BY id DESC", (order_number,))
    else:
        c.execute("SELECT * FROM payment_audit_logs ORDER BY id DESC LIMIT 100")
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return rows


def is_duplicate_transaction_id(transaction_id: str, exclude_order: str = None) -> bool:
    tx = (transaction_id or "").strip()
    if not tx or tx.upper() in ["N/A", "PENDING", "NONE"]:
        return False
    conn = get_connection()
    c = conn.cursor()
    if exclude_order:
        c.execute(
            "SELECT COUNT(*) as cnt FROM orders WHERE LOWER(transaction_id) = ? AND order_number != ? AND payment_status != 'Rejected'",
            (tx.lower(), exclude_order)
        )
    else:
        c.execute(
            "SELECT COUNT(*) as cnt FROM orders WHERE LOWER(transaction_id) = ? AND payment_status != 'Rejected'",
            (tx.lower(),)
        )
    cnt = c.fetchone()["cnt"]
    conn.close()
    return cnt > 0


def confirm_order_payment(order_number: str, admin_email: str) -> dict:
    now_iso = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
    notif = f"Payment verified and order {order_number} confirmed by Jumma Couture by Noman on {now_iso}. Your order is now being prepared for dispatch."
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        UPDATE orders
        SET payment_status = 'Paid',
            order_status = 'Confirmed',
            tracking_status = 'Payment Verified & Order Confirmed',
            verified_by = ?,
            verified_at = ?,
            rejection_reason = NULL,
            notification_message = ?
        WHERE order_number = ?
    """, (admin_email, now_iso, notif, order_number))
    updated = c.rowcount > 0
    conn.commit()
    conn.close()
    if updated:
        log_payment_audit(order_number, "PAYMENT_CONFIRMED", admin_email, f"Marked Paid & Confirmed at {now_iso}")
    return {"updated": updated, "verified_by": admin_email, "verified_at": now_iso, "notification": notif}


def reject_order_payment(order_number: str, admin_email: str, reason: str = "") -> dict:
    now_iso = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
    clean_reason = (reason or "Payment not received in receiving account or invalid receipt.").strip()
    notif = f"Payment for order {order_number} could not be verified ({clean_reason}). Your order remains unconfirmed. Please retry payment with a valid receipt."
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        UPDATE orders
        SET payment_status = 'Rejected',
            order_status = 'Pending',
            tracking_status = 'Payment Rejected - Retry Required',
            verified_by = ?,
            verified_at = ?,
            rejection_reason = ?,
            notification_message = ?
        WHERE order_number = ?
    """, (admin_email, now_iso, clean_reason, notif, order_number))
    updated = c.rowcount > 0
    conn.commit()
    conn.close()
    if updated:
        log_payment_audit(order_number, "PAYMENT_REJECTED", admin_email, f"Rejected: {clean_reason}")
    return {"updated": updated, "verified_by": admin_email, "verified_at": now_iso, "reason": clean_reason, "notification": notif}


if __name__ == "__main__":
    init_db()
    print("Database initialized successfully.")
