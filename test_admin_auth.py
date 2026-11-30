import os
import tempfile
import unittest
import sys

BASE_DIR = r"C:\Users\User\.gemini\antigravity\scratch\heritage-ecommerce"
sys.path.insert(0, BASE_DIR)

import database
import app as app_module


class TestAdminAuth(unittest.TestCase):
    def setUp(self):
        self.tmp_db = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
        self.tmp_db.close()
        self.orig_db_path = database.DB_PATH
        database.DB_PATH = self.tmp_db.name
        database.init_db()
        self.client = app_module.app.test_client()

    def tearDown(self):
        database.DB_PATH = self.orig_db_path
        if os.path.exists(self.tmp_db.name):
            os.remove(self.tmp_db.name)

    def test_01_no_default_admin_and_routes_protected(self):
        self.assertFalse(database.admin_exists())
        # Accessing /admin/orders redirects to /admin/setup when no admin exists
        r = self.client.get("/admin/orders")
        self.assertEqual(r.status_code, 302)
        self.assertIn("/admin/setup", r.headers["Location"])

        # Admin APIs return 401 Unauthorized
        r_api = self.client.post("/api/admin/orders/JUM-2026-0001/status", json={"payment_status": "Paid"})
        self.assertEqual(r_api.status_code, 401)

        # Public storefront and checkout remain accessible without login
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/checkout").status_code, 200)

    def test_02_setup_login_change_and_reset_password(self):
        # 1. Owner sets their own credentials via /admin/setup
        r = self.client.post("/admin/setup", data={
            "email": "myowner@example.com",
            "password": "MySecretPassword123!",
            "confirm_password": "MySecretPassword123!",
            "recovery_phrase": "MySecretRecoveryPhrase"
        })
        self.assertEqual(r.status_code, 302)
        self.assertIn("/admin/orders", r.headers["Location"])
        self.assertTrue(database.admin_exists())

        # Password must be hashed, never plaintext
        admin = database.get_admin_by_email("myowner@example.com")
        self.assertNotEqual(admin["password_hash"], "MySecretPassword123!")
        self.assertTrue(admin["password_hash"].startswith("pbkdf2:sha256:"))

        # 2. Setup page is now locked
        r_setup2 = self.client.get("/admin/setup")
        self.assertEqual(r_setup2.status_code, 302)
        self.assertIn("/admin/login", r_setup2.headers["Location"])

        # 3. Authorized owner can access /admin/orders
        self.assertEqual(self.client.get("/admin/orders").status_code, 200)

        # 4. Change password while logged in
        r_chg = self.client.post("/admin/security", data={
            "current_password": "MySecretPassword123!",
            "new_password": "NewStrongPassword456!",
            "confirm_password": "NewStrongPassword456!"
        })
        self.assertEqual(r_chg.status_code, 200)
        self.assertIn(b"updated securely", r_chg.data)

        # 5. Logout blocks access to /admin/orders
        self.client.get("/admin/logout")
        r_out = self.client.get("/admin/orders")
        self.assertEqual(r_out.status_code, 302)
        self.assertIn("/admin/login", r_out.headers["Location"])

        # 6. Wrong password rejected
        r_bad = self.client.post("/admin/login", data={
            "email": "myowner@example.com",
            "password": "WrongPassword"
        })
        self.assertEqual(r_bad.status_code, 200)
        self.assertIn(b"Invalid email or password", r_bad.data)

        # 7. Reset password using recovery phrase
        r_rst = self.client.post("/admin/reset-password", data={
            "email": "myowner@example.com",
            "recovery_phrase": "MySecretRecoveryPhrase",
            "new_password": "ResetPassword789!",
            "confirm_password": "ResetPassword789!"
        })
        self.assertEqual(r_rst.status_code, 302)
        self.assertIn("/admin/login", r_rst.headers["Location"])

        # 8. Login with new reset password succeeds
        r_ok = self.client.post("/admin/login", data={
            "email": "myowner@example.com",
            "password": "ResetPassword789!"
        })
        self.assertEqual(r_ok.status_code, 302)
        self.assertIn("/admin/orders", r_ok.headers["Location"])

    def test_03_product_crud_and_live_updates(self):
        # Unauthenticated product CRUD blocked
        self.assertEqual(self.client.get("/api/admin/products").status_code, 401)
        self.assertEqual(self.client.post("/api/admin/products").status_code, 401)

        # Setup owner & login
        self.client.post("/admin/setup", data={
            "email": "owner@example.com",
            "password": "OwnerPassword123!",
            "confirm_password": "OwnerPassword123!",
            "recovery_phrase": "OwnerRecovery123"
        })

        # Add new product with uploaded image
        import io
        r_add = self.client.post("/api/admin/products", data={
            "title": "Test Royal Velvet Suit",
            "subtitle": "Handcrafted Velvet",
            "description": "Test description",
            "category": "Bridal",
            "occasions": ["Bridal", "Wedding"],
            "base_price_pkr": "90000",
            "sale_price_pkr": "72000",
            "color_name": "Royal Emerald",
            "color_hex": "#093D37",
            "stock_count": "4",
            "sizes": "S, M, L",
            "is_published": "true",
            "images": (io.BytesIO(b"fakejpegdata"), "test_suit.jpg")
        }, content_type="multipart/form-data")
        self.assertEqual(r_add.status_code, 200)
        pdata = r_add.get_json()
        self.assertTrue(pdata["success"])
        pid = pdata["product"]["id"]
        slug = pdata["product"]["slug"]

        # Live storefront immediately shows the new product
        self.assertIn("Test Royal Velvet Suit", self.client.get("/").data.decode())
        self.assertEqual(self.client.get(f"/product/{slug}").status_code, 200)

        # Unpublish product -> disappears from public /api/products
        r_tog = self.client.post(f"/api/admin/products/{pid}/toggle", json={"is_published": False})
        self.assertEqual(r_tog.status_code, 200)
        pub_ids = [p["id"] for p in self.client.get("/api/products").get_json()]
        self.assertNotIn(pid, pub_ids)

        # Delete product -> removed permanently
        r_del = self.client.delete(f"/api/admin/products/{pid}")
        self.assertEqual(r_del.status_code, 200)
        self.assertIsNone(database.get_product_by_id(pid))


if __name__ == "__main__":
    unittest.main()

