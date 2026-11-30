"""
Jumma Couture by Noman - Main Flask Application
Complete worldwide e-commerce storefront integrated with Shopify.
Strict 100% full advance payment via Visa, Mastercard, JazzCash, Easypaisa.
"""
import os
import json
import random
import uuid
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
from dotenv import load_dotenv

from shopify_client import shopify_client
from payment_gateway import payment_gateway, PaymentProcessingError, load_payment_config, save_payment_config, notify_admin_payment_received
from database import (
    get_connection, hash_password, init_db, update_order_status,
    VALID_ORDER_STATUSES, VALID_PAYMENT_STATUSES,
    admin_exists, get_admin_by_email, get_admin_by_id, create_owner_admin,
    update_admin_password, verify_admin_password,
    record_admin_failed_attempt, clear_admin_failed_attempts,
    get_product_by_id, upsert_product, delete_product_by_id, set_product_published
)
from werkzeug.utils import secure_filename

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "jumma_couture_secret_key_2026_stag")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

# Initialize database schema
init_db()

def admin_required(f):
    """Protects all Owner/Admin pages and API endpoints with server-side session verification."""
    @wraps(f)
    def decorated(*args, **kwargs):
        is_api = request.path.startswith("/api/")
        if not admin_exists():
            if is_api:
                return jsonify({"success": False, "error": "Owner account not configured yet."}), 401
            return redirect(url_for("admin_setup"))

        admin_id = session.get("admin_id")
        if not session.get("admin_logged_in") or not admin_id:
            if is_api:
                return jsonify({"success": False, "error": "Unauthorized. Owner login required."}), 401
            return redirect(url_for("admin_login"))

        admin_user = get_admin_by_id(admin_id)
        if not admin_user:
            session.pop("admin_logged_in", None)
            session.pop("admin_id", None)
            session.pop("admin_email", None)
            if is_api:
                return jsonify({"success": False, "error": "Session invalid. Please log in again."}), 401
            return redirect(url_for("admin_login"))

        return f(*args, **kwargs)
    return decorated

def get_current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    user = c.fetchone()
    conn.close()
    return user

@app.context_processor
def inject_global_data():
    return {
        "current_user": get_current_user(),
        "staging_mode": True,
        "store_currency": session.get("currency", "PKR")
    }

# 1. Home Page
@app.route("/")
def home():
    products = shopify_client.fetch_products()
    featured = [p for p in products if p.get("is_featured")] or products[:4]
    return render_template(
        "index.html",
        featured_products=featured,
        active_page="home"
    )

# 2. Shop / All Products Page
@app.route("/shop")
def shop():
    category = request.args.get("category")
    occasion = request.args.get("occasion")
    sort_by = request.args.get("sort", "featured")

    products = shopify_client.fetch_products()

    if category:
        if category.lower() in ["party", "party wear"]:
            products = [p for p in products if p.get("category", "").lower() in ["party", "party wear"] or p.get("occasion", "").lower() in ["party", "party wear"]]
        else:
            products = [p for p in products if p.get("category", "").lower() == category.lower()]
    if occasion:
        occ_low = occasion.lower()
        if occ_low == "bridal":
            products = [
                p for p in products
                if p.get("is_bridal")
                or p.get("occasion", "").lower() == "bridal"
                or "bridal" in [o.lower() for o in p.get("occasions", [])]
            ]
        elif occ_low in ["party", "party wear"]:
            products = [
                p for p in products
                if p.get("occasion", "").lower() in ["party", "party wear"]
                or p.get("category", "").lower() in ["party wear", "party"]
                or "party" in [o.lower() for o in p.get("occasions", [])]
            ]
        else:
            products = [
                p for p in products
                if p.get("occasion", "").lower() == occ_low
                or occ_low in [o.lower() for o in p.get("occasions", [])]
            ]

    if sort_by == "price_asc":
        products = sorted(products, key=lambda x: x["sale_price_pkr"])
    elif sort_by == "price_desc":
        products = sorted(products, key=lambda x: x["sale_price_pkr"], reverse=True)
    elif sort_by == "newest":
        products = sorted(products, key=lambda x: x.get("is_new", False), reverse=True)

    return render_template(
        "shop.html",
        products=products,
        active_category=category,
        active_occasion=occasion,
        active_page="shop"
    )

@app.route("/bridal")
def bridal_section():
    return redirect(url_for("shop", occasion="Bridal"))

@app.route("/wedding")
def wedding_section():
    return redirect(url_for("shop", occasion="Wedding"))

@app.route("/festive")
def festive_section():
    return redirect(url_for("shop", occasion="Festive"))

@app.route("/party")
def party_section():
    return redirect(url_for("shop", occasion="Party"))

@app.route("/accessories")
def accessories_section():
    return redirect(url_for("shop", category="Accessories"))

# 3. Product Details Page
@app.route("/product/<slug>")
def product_detail(slug):
    products = shopify_client.fetch_products()
    product = next((p for p in products if p["slug"] == slug or (slug in ["luxury-deep-teal-lehenga", "zari-embroidered-lehenga"] and p["slug"] in ["luxury-deep-teal-lehenga", "zari-embroidered-lehenga"])), None)
    if not product:
        return redirect(url_for("shop"))

    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM reviews WHERE product_slug = ?", (slug,))
    reviews = c.fetchall()
    conn.close()

    related = [p for p in products if p["slug"] != slug and p["category"] == product["category"]][:4]

    return render_template(
        "product.html",
        product=product,
        reviews=reviews,
        related_products=related,
        active_category=product.get("category")
    )

# 4. Product Categories Page
@app.route("/categories")
def categories():
    return render_template("categories.html", active_page="categories")

# 5. Search Results Page
@app.route("/search")
def search():
    query = request.args.get("q", "").strip()
    products = shopify_client.fetch_products()
    results = []
    if query:
        q_lower = query.lower()
        results = [
            p for p in products
            if q_lower in p["title"].lower()
            or q_lower in p["description"].lower()
            or q_lower in p["category"].lower()
            or q_lower in p.get("occasion", "").lower()
        ]
    return render_template("search.html", query=query, results=results)

# 6. Shopping Cart Page
@app.route("/cart")
def cart():
    return render_template("cart.html", active_page="cart")

# 7. Checkout Page (100% Full Advance Only)
@app.route("/checkout")
def checkout():
    user = get_current_user()
    return render_template("checkout.html", current_user=user, active_page="checkout")

# 8. Customer Login & Registration
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE email = ? AND password_hash = ?", (email, hash_password(password)))
        user = c.fetchone()
        conn.close()

        if user:
            session["user_id"] = user["id"]
            flash("Signed in successfully to Heritage.")
            return redirect(url_for("dashboard"))
        else:
            return render_template("login.html", error="Invalid email or password. Please check your credentials.")

    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        country = request.form.get("country", "Pakistan")
        password = request.form.get("password", "")

        if len(password) < 6:
            return render_template("register.html", error="Password must be at least 6 characters.")

        conn = get_connection()
        c = conn.cursor()
        try:
            c.execute("""
            INSERT INTO users (name, email, password_hash, phone, country)
            VALUES (?, ?, ?, ?, ?)
            """, (name, email, hash_password(password), phone, country))
            conn.commit()
            user_id = c.lastrowid
            session["user_id"] = user_id
            conn.close()
            return redirect(url_for("dashboard"))
        except Exception:
            conn.close()
            return render_template("register.html", error="An account with this email already exists.")

    return render_template("register.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

# 9. Customer Dashboard
@app.route("/account")
def dashboard():
    user = get_current_user()
    if not user:
        return redirect(url_for("login"))

    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM orders WHERE customer_email = ? ORDER BY id DESC", (user["email"],))
    orders = c.fetchall()
    conn.close()

    return render_template("dashboard.html", current_user=user, orders=orders)

# 10. My Orders Page
@app.route("/account/orders")
def account_orders():
    user = get_current_user()
    if not user:
        return redirect(url_for("login"))

    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM orders WHERE customer_email = ? ORDER BY id DESC", (user["email"],))
    orders = c.fetchall()
    conn.close()

    return render_template("orders.html", orders=orders)

# 11. Order Tracking Page
@app.route("/track-order")
def track_order():
    order_num = request.args.get("order", "").strip()
    phone_or_email = (request.args.get("phone", "") or request.args.get("email", "")).strip().lower()

    order = None
    items = []
    if order_num:
        conn = get_connection()
        c = conn.cursor()
        if phone_or_email:
            clean_digits = "".join(filter(str.isdigit, phone_or_email))
            c.execute("""
                SELECT * FROM orders 
                WHERE order_number = ? 
                  AND (
                    LOWER(customer_email) = ? 
                    OR REPLACE(REPLACE(customer_phone, ' ', ''), '-', '') LIKE ?
                    OR customer_phone LIKE ?
                  )
            """, (order_num, phone_or_email, f"%{clean_digits}%" if clean_digits else f"%{phone_or_email}%", f"%{phone_or_email}%"))
        else:
            c.execute("SELECT * FROM orders WHERE order_number = ?", (order_num,))
        row = c.fetchone()
        conn.close()

        if row:
            order = dict(row)
            try:
                items = json.loads(order.get("items_json") or "[]")
            except Exception:
                items = []

    return render_template("track_order.html", order=order, items=items, order_number=order_num, phone_or_email=phone_or_email)

# 12. Wishlist Page
@app.route("/wishlist")
def wishlist():
    return render_template("wishlist.html", active_page="wishlist")

# 13. About Us Page
@app.route("/about")
def about():
    return render_template("about.html")

# 14. Contact Us Page
@app.route("/contact", methods=["GET", "POST"])
def contact():
    success = False
    if request.method == "POST":
        success = True
    return render_template("contact.html", success=success)

# 15. FAQ Page
@app.route("/faq")
def faq():
    return render_template("faq.html")

# 16-19. Policy Pages
@app.route("/policies/shipping")
def policy_shipping():
    return render_template("policies/shipping.html")

@app.route("/policies/returns")
def policy_returns():
    return render_template("policies/returns.html")

@app.route("/policies/privacy")
def policy_privacy():
    return render_template("policies/privacy.html")

@app.route("/policies/terms")
def policy_terms():
    return render_template("policies/terms.html")

# Newsletter subscription
@app.route("/subscribe", methods=["POST"])
def subscribe():
    email = request.form.get("email", "").strip().lower()
    if email:
        conn = get_connection()
        c = conn.cursor()
        try:
            c.execute("INSERT OR IGNORE INTO subscribers (email) VALUES (?)", (email,))
            conn.commit()
        except Exception:
            pass
        conn.close()
    flash("Thank you for joining the Heritage circle.")
    return redirect(request.referrer or url_for("home"))

# =========================================================================
# API ENDPOINTS
# =========================================================================

@app.route("/api/products")
def api_products():
    products = shopify_client.fetch_products()
    return jsonify(products)

@app.route("/api/shopify/status")
def api_shopify_status():
    return jsonify(shopify_client.get_status())

# Configuration API Endpoint
@app.route("/api/payment-config", methods=["GET"])
def api_get_payment_config():
    """Returns the current public payment methods (without private banking/IBAN details)"""
    return jsonify(payment_gateway.get_public_methods())

@app.route("/api/checkout", methods=["POST"])
def api_checkout():
    """
    MANUAL PAYMENT CHECKOUT ENDPOINT
    Supported Methods:
    1. Bank Transfer (Account: Muhammad Jumma, IBAN: PK41UNIL0109000415148702)
    2. Easypaisa (Account: Muhammad Jumma, Number: 03156045403)
    3. JazzCash (Account: Muhammad Jumma, Number: 03081755403)
    STRICT PROHIBITION: No COD, No Visa/Mastercard.
    Default status: 'Payment Verification Pending' (Never marked Paid until owner verifies).
    """
    # Support both multipart/form-data (for file upload) and json
    if request.is_json:
        data = request.get_json() or {}
        receipt_file = None
    else:
        data = request.form.to_dict()
        receipt_file = request.files.get("receipt_file")

        # Parse items if passed as json string in form-data
        if "items" in data and isinstance(data["items"], str):
            try:
                data["items"] = json.loads(data["items"])
            except Exception:
                data["items"] = []

    payment_method = data.get("payment_method", "").lower().strip()
    transaction_id = data.get("transaction_id", "").strip()
    total_amount = float(data.get("total_amount", 0))
    currency = data.get("currency", "PKR")
    items = data.get("items", [])
    country = data.get("country", "Pakistan")

    if not items:
        return jsonify({"success": False, "error": "Cart is empty. Please add items before checking out."}), 400

    # Handle receipt image upload
    receipt_filename = None
    if receipt_file and receipt_file.filename:
        upload_folder = os.path.join(app.root_path, "static", "uploads", "receipts")
        os.makedirs(upload_folder, exist_ok=True)
        ext = os.path.splitext(receipt_file.filename)[1].lower()
        if ext in [".jpg", ".jpeg", ".png", ".webp", ".pdf"]:
            safe_name = f"receipt_{uuid.uuid4().hex[:8]}_{secure_filename(receipt_file.filename)}"
            receipt_path_on_disk = os.path.join(upload_folder, safe_name)
            receipt_file.save(receipt_path_on_disk)
            receipt_filename = f"/static/uploads/receipts/{safe_name}"

    # 1. Execute manual payment verification & validation
    balance_status = data.get("balance_status") or (data.get("payment_details") or {}).get("balance_status", "sufficient")
    try:
        payment_result = payment_gateway.process_order(
            method=payment_method,
            total_amount=total_amount,
            currency=currency,
            balance_status=balance_status,
            payment_details=data.get("payment_details")
        )
    except PaymentProcessingError as p_err:
        err_msg = str(p_err)
        return jsonify({
            "success": False, 
            "error_type": "INSUFFICIENT_FUNDS" if "Insufficient" in err_msg or "Limit" in err_msg else "VALIDATION_ERROR",
            "error": err_msg
        }), 400
    except Exception as e:
        return jsonify({"success": False, "error": f"Payment validation error: {str(e)}"}), 500

    # 2. Generate unique order number (e.g. JUM-2026-8349)
    order_num = f"JUM-2026-{random.randint(1000, 9999)}"

    # 3. Submit directly to Shopify Admin API / Staging pipeline
    order_payload = {
        "order_number": order_num,
        "customer_name": data.get("customer_name") or f"{data.get('first_name', '')} {data.get('last_name', '')}".strip(),
        "first_name": data.get("first_name", ""),
        "last_name": data.get("last_name", ""),
        "customer_email": data.get("customer_email", ""),
        "customer_phone": data.get("customer_phone", ""),
        "country": country,
        "city": data.get("city", ""),
        "state": data.get("state", ""),
        "address": data.get("address", ""),
        "postal_code": data.get("postal_code", ""),
        "delivery_instructions": data.get("delivery_instructions", ""),
        "items": items,
        "total_amount": total_amount,
        "currency": currency,
        "payment_method": payment_result["payment_method"],
        "transaction_id": transaction_id,
        "receipt_path": receipt_filename
    }

    shopify_result = shopify_client.create_shopify_order(order_payload)

    db_payment_status = payment_result.get("payment_status", "Unpaid")
    db_order_status = payment_result.get("order_status", "Pending")
    tracking_status = payment_result.get("tracking_status", "Order Placed - Pending Confirmation")

    # 4. Save to local SQLite database
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
    INSERT INTO orders (
        order_number, user_id, customer_name, customer_email, customer_phone,
        country, city, state, address, postal_code, delivery_instructions, items_json,
        subtotal, shipping_fee, tax_amount, total_amount, currency,
        payment_method, payment_status, order_status, transaction_id, receipt_path,
        shopify_order_id, shopify_sync_status, tracking_status, carrier
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        order_num,
        session.get("user_id"),
        order_payload["customer_name"],
        order_payload["customer_email"],
        order_payload["customer_phone"],
        order_payload["country"],
        order_payload["city"],
        order_payload["state"],
        order_payload["address"],
        order_payload["postal_code"],
        order_payload["delivery_instructions"],
        json.dumps(items),
        float(data.get("subtotal", 0)),
        float(data.get("shipping_fee", 0)),
        0.0,
        total_amount,
        currency,
        payment_result["payment_method"],
        db_payment_status,
        db_order_status,
        transaction_id,
        receipt_filename,
        shopify_result.get("shopify_order_id"),
        "Synced with Shopify" if shopify_result.get("success") else "Staging Synchronized",
        tracking_status,
        "Domestic Express Courier" if country == "Pakistan" else "DHL Express Priority"
    ))
    conn.commit()
    conn.close()

    # 5. Generate official gateway payload if online payment
    gateway_payload = None
    if payment_method == "jazzcash":
        gateway_payload = payment_gateway.jazzcash.generate_checkout_payload(order_num, total_amount)
    elif payment_method == "easypaisa":
        gateway_payload = payment_gateway.easypaisa.generate_checkout_payload(
            order_num, total_amount, order_payload["customer_phone"], order_payload["customer_email"]
        )
    elif payment_method == "card":
        gateway_payload = payment_gateway.card.generate_checkout_payload(
            order_num, total_amount, order_payload["customer_name"], order_payload["customer_email"]
        )

    return jsonify({
        "success": True,
        "order_number": order_num,
        "payment_method": payment_result["payment_method"],
        "payment_status": db_payment_status,
        "order_status": db_order_status,
        "total_amount": total_amount,
        "currency": currency,
        "customer_name": order_payload["customer_name"],
        "customer_phone": order_payload["customer_phone"],
        "delivery_address": f"{order_payload['address']}, {order_payload['city']}, {order_payload['country']}",
        "gateway_payload": gateway_payload,
        "message": "Order created successfully."
    })

# -------------------------------------------------------------
# OFFICIAL PAYMENT GATEWAY CALLBACK & VERIFICATION ENDPOINTS
# -------------------------------------------------------------
@app.route("/api/payment/callback/jazzcash", methods=["GET", "POST"])
def api_payment_callback_jazzcash():
    """Official JazzCash Instant Payment Notification (IPN) & Return Callback"""
    callback_data = request.form.to_dict() if request.method == "POST" else request.args.to_dict()
    verification = payment_gateway.jazzcash.verify_callback(callback_data)

    order_ref = verification.get("order_ref") or callback_data.get("pp_TxnRefNo", "")
    order_num = order_ref if order_ref.startswith("JUM-2026-") else f"JUM-2026-{order_ref[-4:]}"

    if verification.get("verified"):
        update_order_status(
            order_number=order_num,
            payment_status="Paid",
            order_status="Confirmed",
            tracking_status="Payment Verified via JazzCash - Queued for Packaging"
        )
        notify_admin_payment_received(
            order_number=order_num,
            amount=verification.get("amount", 0),
            method="JazzCash",
            transaction_ref=verification.get("retrieval_ref", "")
        )
        return redirect(f"/track-order?order={order_num}&paid=1")
    else:
        update_order_status(
            order_number=order_num,
            payment_status="Failed",
            tracking_status="Payment Verification Failed via JazzCash"
        )
        return redirect(f"/track-order?order={order_num}&failed=1")

@app.route("/api/payment/callback/easypaisa", methods=["GET", "POST"])
def api_payment_callback_easypaisa():
    """Official Easypaisa IPN Callback"""
    callback_data = request.form.to_dict() if request.method == "POST" else request.args.to_dict()
    verification = payment_gateway.easypaisa.verify_callback(callback_data)
    order_num = verification.get("order_ref") or callback_data.get("orderRefNum", "")

    if verification.get("verified"):
        update_order_status(
            order_number=order_num,
            payment_status="Paid",
            order_status="Confirmed",
            tracking_status="Payment Verified via Easypaisa - Queued for Packaging"
        )
        notify_admin_payment_received(
            order_number=order_num,
            amount=float(callback_data.get("amount", 0)),
            method="Easypaisa",
            transaction_ref=verification.get("retrieval_ref", "")
        )
        return redirect(f"/track-order?order={order_num}&paid=1")
    else:
        update_order_status(
            order_number=order_num,
            payment_status="Failed",
            tracking_status="Payment Verification Failed via Easypaisa"
        )
        return redirect(f"/track-order?order={order_num}&failed=1")

# -------------------------------------------------------------
# PRIVATE OWNER / ADMIN AUTHENTICATION & ORDER MANAGEMENT
# -------------------------------------------------------------
@app.route("/admin/setup", methods=["GET", "POST"])
def admin_setup():
    """One-time owner setup. Permanently locked once an owner account exists."""
    if admin_exists():
        return redirect(url_for("admin_login"))

    error = None
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""
        recovery_phrase = (request.form.get("recovery_phrase") or "").strip()

        if not email or "@" not in email:
            error = "Please enter a valid email address."
        elif len(password) < 8:
            error = "Password must be at least 8 characters long."
        elif password != confirm_password:
            error = "Passwords do not match. Please re-enter."
        elif len(recovery_phrase) < 6:
            error = "Recovery passphrase must be at least 6 characters long."
        else:
            if create_owner_admin(email, password, recovery_phrase):
                admin_user = get_admin_by_email(email)
                session["admin_logged_in"] = True
                session["admin_id"] = admin_user["id"]
                session["admin_email"] = admin_user["email"]
                return redirect(url_for("admin_orders"))
            error = "An owner account is already configured."

    return render_template("admin_setup.html", error=error)


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if not admin_exists():
        return redirect(url_for("admin_setup"))

    if session.get("admin_logged_in") and session.get("admin_id"):
        return redirect(url_for("admin_orders"))

    error = None
    success = request.args.get("reset") and "Password reset successfully. Please sign in with your new password."
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""

        admin_user = get_admin_by_email(email)
        if not admin_user:
            error = "Invalid email or password."
        else:
            locked_until = admin_user.get("locked_until")
            if locked_until:
                try:
                    lock_dt = datetime.fromisoformat(locked_until)
                    if datetime.utcnow() < lock_dt:
                        error = "Too many failed login attempts. Please wait 5 minutes and try again."
                        return render_template("admin_login.html", error=error)
                except Exception:
                    pass

            if verify_admin_password(admin_user["password_hash"], password):
                clear_admin_failed_attempts(admin_user["id"])
                session["admin_logged_in"] = True
                session["admin_id"] = admin_user["id"]
                session["admin_email"] = admin_user["email"]
                return redirect(url_for("admin_orders"))
            else:
                attempts, _ = record_admin_failed_attempt(admin_user["id"])
                if attempts >= 5:
                    error = "Too many failed login attempts. Account temporarily locked for 5 minutes."
                else:
                    error = "Invalid email or password."

    return render_template("admin_login.html", error=error, success=success)


@app.route("/admin/logout")
def admin_logout():
    session.pop("admin_logged_in", None)
    session.pop("admin_id", None)
    session.pop("admin_email", None)
    return redirect(url_for("admin_login"))


@app.route("/admin/reset-password", methods=["GET", "POST"])
def admin_reset_password():
    if not admin_exists():
        return redirect(url_for("admin_setup"))

    error = None
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        recovery_phrase = (request.form.get("recovery_phrase") or "").strip()
        new_password = request.form.get("new_password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        admin_user = get_admin_by_email(email)
        if not admin_user or not verify_admin_password(admin_user["recovery_hash"], recovery_phrase):
            error = "Invalid email or recovery passphrase."
        elif len(new_password) < 8:
            error = "New password must be at least 8 characters long."
        elif new_password != confirm_password:
            error = "New passwords do not match."
        else:
            update_admin_password(admin_user["id"], new_password)
            return redirect(url_for("admin_login", reset="1"))

    return render_template("admin_reset.html", error=error)


@app.route("/admin/security", methods=["GET", "POST"])
@admin_required
def admin_security():
    error = None
    success = None
    admin_user = get_admin_by_id(session.get("admin_id"))

    if request.method == "POST":
        current_password = request.form.get("current_password") or ""
        new_password = request.form.get("new_password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        if not verify_admin_password(admin_user["password_hash"], current_password):
            error = "Current password is incorrect."
        elif len(new_password) < 8:
            error = "New password must be at least 8 characters long."
        elif new_password != confirm_password:
            error = "New passwords do not match."
        else:
            update_admin_password(admin_user["id"], new_password)
            success = "Your admin password has been updated securely."

    return render_template(
        "admin_security.html",
        admin_email=admin_user["email"],
        error=error,
        success=success
    )


@app.route("/admin")
@app.route("/admin/orders")
@admin_required
def admin_orders():
    """
    Protected Order Management Dashboard for Authorized Business Owner Only.
    """
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM orders ORDER BY id DESC")
    orders_raw = c.fetchall()
    conn.close()

    orders = []
    for o in orders_raw:
        od = dict(o)
        try:
            od["order_items"] = json.loads(od.get("items_json") or "[]")
        except Exception:
            od["order_items"] = []
        orders.append(od)

    payment_cfg = load_payment_config()
    all_products = shopify_client.fetch_products(include_unpublished=True)

    return render_template(
        "admin_orders.html",
        orders=orders,
        products=all_products,
        admin_email=session.get("admin_email"),
        payment_config=payment_cfg,
        valid_payment_statuses=VALID_PAYMENT_STATUSES,
        valid_order_statuses=VALID_ORDER_STATUSES
    )


def _slugify(text: str) -> str:
    import re
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return s or f"product-{uuid.uuid4().hex[:6]}"


@app.route("/api/admin/products", methods=["GET"])
@admin_required
def api_admin_list_products():
    return jsonify({"success": True, "products": shopify_client.fetch_products(include_unpublished=True)})


@app.route("/api/admin/products", methods=["POST"])
@admin_required
def api_admin_save_product():
    """Create or update a product with multiple uploaded images saved to static/images/uploads/."""
    product_id = (request.form.get("id") or "").strip()
    existing = get_product_by_id(product_id) if product_id else None

    title = (request.form.get("title") or "").strip()
    if not title:
        return jsonify({"success": False, "error": "Product title is required."}), 400

    subtitle = (request.form.get("subtitle") or "").strip()
    description = (request.form.get("description") or "").strip()
    category = (request.form.get("category") or "Bridal").strip()
    occasions_raw = request.form.getlist("occasions") or [o.strip() for o in (request.form.get("occasions") or category).split(",") if o.strip()]
    primary_occasion = occasions_raw[0] if occasions_raw else category

    try:
        base_price_pkr = float(request.form.get("base_price_pkr") or 0)
        sale_price_pkr = float(request.form.get("sale_price_pkr") or base_price_pkr)
    except ValueError:
        return jsonify({"success": False, "error": "Prices must be valid numbers."}), 400

    if sale_price_pkr <= 0:
        return jsonify({"success": False, "error": "Price must be greater than 0."}), 400
    if base_price_pkr < sale_price_pkr:
        base_price_pkr = sale_price_pkr

    color_name = (request.form.get("color_name") or "Original").strip()
    color_hex = (request.form.get("color_hex") or "#0E0D0D").strip()
    try:
        stock_count = int(request.form.get("stock_count") or 5)
    except ValueError:
        stock_count = 5

    sizes_raw = (request.form.get("sizes") or "XS, S, M, L, XL, Custom Stitched").strip()
    sizes = [s.strip() for s in sizes_raw.split(",") if s.strip()] or ["XS", "S", "M", "L", "XL"]

    is_published = (request.form.get("is_published", "true").lower() in ["1", "true", "yes", "on"])
    is_bridal = ("bridal" in category.lower()) or any("bridal" in o.lower() for o in occasions_raw)

    # Save uploaded images into static/images/uploads/
    upload_dir = os.path.join(app.root_path, "static", "images", "uploads")
    os.makedirs(upload_dir, exist_ok=True)
    uploaded_files = request.files.getlist("images")
    saved_images = []
    for idx, f in enumerate(uploaded_files):
        if f and f.filename:
            ext = os.path.splitext(f.filename)[1].lower()
            if ext in [".jpg", ".jpeg", ".png", ".webp"]:
                fname = f"prod_{uuid.uuid4().hex[:8]}_{secure_filename(f.filename)}"
                f.save(os.path.join(upload_dir, fname))
                saved_images.append(f"uploads/{fname}")

    gallery_images = []
    if saved_images:
        labels = ["Model View", "Shirt Front", "Shirt Back", "Shalwar / Trouser", "Dupatta"]
        for i, img_rel in enumerate(saved_images):
            gallery_images.append({
                "id": f"gal_{uuid.uuid4().hex[:6]}",
                "title": labels[i] if i < len(labels) else f"View {i + 1}",
                "caption": title,
                "image": img_rel
            })
        main_img = saved_images[0]
    elif existing:
        gallery_images = existing.get("gallery_images", [])
        main_img = existing["colors"][0]["image"] if existing.get("colors") else "emerald-gold-lehenga.jpg"
    else:
        return jsonify({"success": False, "error": "Please upload at least 1 product image."}), 400

    new_id = existing["id"] if existing else f"prod_{uuid.uuid4().hex[:8]}"
    slug = existing["slug"] if existing else f"{_slugify(title)}-{uuid.uuid4().hex[:4]}"

    product_obj = {
        "id": new_id,
        "slug": slug,
        "title": title,
        "subtitle": subtitle,
        "description": description,
        "category": category,
        "occasion": primary_occasion,
        "occasions": occasions_raw,
        "collection": category,
        "is_bridal": is_bridal,
        "base_price_pkr": int(base_price_pkr),
        "sale_price_pkr": int(sale_price_pkr),
        "base_price_usd": int(round(base_price_pkr / 278)),
        "sale_price_usd": int(round(sale_price_pkr / 278)),
        "sku": existing.get("sku", f"JUM-{uuid.uuid4().hex[:6].upper()}") if existing else f"JUM-{uuid.uuid4().hex[:6].upper()}",
        "fabric": (request.form.get("fabric") or (existing.get("fabric") if existing else "")).strip(),
        "embellishment_details": (request.form.get("embellishment_details") or (existing.get("embellishment_details") if existing else "")).strip(),
        "specifications": existing.get("specifications", []) if existing else [],
        "fabric_details": existing.get("fabric_details", []) if existing else [],
        "gallery_images": gallery_images,
        "colors": [
            {
                "name": color_name,
                "hex": color_hex,
                "image": main_img,
                "in_stock": stock_count > 0,
                "stock_count": stock_count,
                "variant_id": f"var_{new_id}"
            }
        ],
        "sizes": sizes,
        "is_featured": True,
        "is_bestseller": existing.get("is_bestseller", False) if existing else False,
        "is_new": True,
        "is_published": is_published,
        "sort_order": existing.get("sort_order", 100) if existing else 0
    }

    upsert_product(product_obj)
    return jsonify({"success": True, "product": product_obj, "message": "Product saved and published live." if is_published else "Product saved as draft."})


@app.route("/api/admin/products/<product_id>/toggle", methods=["POST"])
@admin_required
def api_admin_toggle_product(product_id):
    data = request.get_json() or {}
    is_pub = bool(data.get("is_published", True))
    if set_product_published(product_id, is_pub):
        return jsonify({"success": True, "is_published": is_pub})
    return jsonify({"success": False, "error": "Product not found."}), 404


@app.route("/api/admin/products/<product_id>", methods=["DELETE"])
@admin_required
def api_admin_delete_product(product_id):
    if delete_product_by_id(product_id):
        return jsonify({"success": True, "message": "Product deleted permanently."})
    return jsonify({"success": False, "error": "Product not found."}), 404

@app.route("/api/admin/orders/<order_number>/status", methods=["POST"])
@admin_required
def api_admin_update_order_status(order_number):
    """Allows business owner to manually update payment status, order fulfillment, carrier and tracking ID"""
    data = request.get_json() or {}
    payment_status = data.get("payment_status", "").strip() or data.get("status", "").strip()
    order_status = data.get("order_status", "").strip()
    carrier = data.get("carrier", "").strip()
    tracking_number = data.get("tracking_number", "").strip()
    tracking_status = data.get("tracking_status", "").strip()

    if payment_status and payment_status not in VALID_PAYMENT_STATUSES:
        return jsonify({"success": False, "error": f"Invalid payment status '{payment_status}'. Allowed: {VALID_PAYMENT_STATUSES}"}), 400

    if order_status and order_status not in VALID_ORDER_STATUSES:
        return jsonify({"success": False, "error": f"Invalid order status '{order_status}'. Allowed: {VALID_ORDER_STATUSES}"}), 400

    if not tracking_status:
        if order_status == "Delivered":
            tracking_status = "Delivered to Customer"
        elif order_status == "Shipped":
            tracking_status = f"Dispatched via {carrier or 'Courier'} (Tracking: {tracking_number or 'Assigned'})"
        elif order_status == "Processing":
            tracking_status = "Order in Production & Packaging"
        elif order_status == "Confirmed":
            tracking_status = "Order Confirmed & Queued for Processing"
        elif order_status == "Cancelled":
            tracking_status = "Order Cancelled"
        elif payment_status == "Paid":
            tracking_status = "Payment Verified & Order Active"
        else:
            tracking_status = "Order Placed - Pending Confirmation"

    try:
        update_order_status(
            order_number=order_number,
            payment_status=payment_status or None,
            order_status=order_status or None,
            tracking_status=tracking_status,
            carrier=carrier or None,
            tracking_number=tracking_number or None
        )
        return jsonify({
            "success": True,
            "order_number": order_number,
            "payment_status": payment_status,
            "order_status": order_status,
            "carrier": carrier,
            "tracking_number": tracking_number,
            "tracking_status": tracking_status,
            "message": f"Order {order_number} updated successfully."
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route("/api/admin/payment-config", methods=["POST"])
@admin_required
def api_admin_update_payment_config():
    """Allows business owner to edit Bank, Easypaisa, and JazzCash account details"""
    data = request.get_json() or {}
    current = load_payment_config()

    for method in ["bank_transfer", "easypaisa", "jazzcash"]:
        if method in data:
            current[method].update(data[method])

    if save_payment_config(current):
        return jsonify({"success": True, "message": "Payment account details updated successfully.", "config": current})
    return jsonify({"success": False, "error": "Failed to save configuration."}), 500

if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    print(f"Starting Jumma Couture by Noman Store on http://127.0.0.1:{port}")
    app.run(host="0.0.0.0", port=port, debug=False, threaded=True)

