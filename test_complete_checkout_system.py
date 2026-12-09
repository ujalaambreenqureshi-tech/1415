import io
import json
import os
import sys
import tempfile
import unittest

BASE_DIR = r"C:\Users\User\.gemini\antigravity\scratch\heritage-ecommerce"
sys.path.insert(0, BASE_DIR)

import database
import app as app_module


class TestManualPaymentVerificationSystem(unittest.TestCase):
    def setUp(self):
        self.tmp_db = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
        self.tmp_db.close()
        self.orig_db_path = database.DB_PATH
        database.DB_PATH = self.tmp_db.name
        database.init_db()
        self.client = app_module.app.test_client()

        # Setup Owner/Admin for protected verification tests
        self.admin_email = "owner_verify@jummacouturebynoman.com"
        database.create_owner_admin(self.admin_email, "OwnerPass123!", "OwnerRecovery123!")

    def tearDown(self):
        database.DB_PATH = self.orig_db_path
        if os.path.exists(self.tmp_db.name):
            os.remove(self.tmp_db.name)

    def _valid_jpg_bytes(self):
        return b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00`\x00`\x00\x00\xff\xd9"

    def _valid_pdf_bytes(self):
        return b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"

    def test_01_public_payment_config_hides_private_bank_details(self):
        """Verify public payment config shows only UBL Bank Transfer, JazzCash, Easypaisa & leaks no secrets"""
        resp = self.client.get("/api/payment-config")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        raw_text = json.dumps(data)
        self.assertNotIn("PK41UNIL", raw_text)
        self.assertNotIn("03156045403", raw_text)
        self.assertNotIn("Muhammad Jumma", raw_text)

        method_ids = [m["id"] for m in data]
        self.assertEqual(set(method_ids), {"bank_transfer", "jazzcash", "easypaisa"})

    def test_02_checkout_requires_receipt_and_valid_txid(self):
        """1. Customer cannot place an order without payment screenshot or transaction ID"""
        items_json = json.dumps([{"title": "Royal Fuchsia", "price": 64000, "qty": 1, "size": "M"}])

        # Missing receipt & txid
        r1 = self.client.post("/api/checkout", data={
            "customer_name": "Fatima Khan",
            "customer_phone": "03001234567",
            "city": "Lahore",
            "address": "Gulberg III",
            "payment_method": "bank_transfer",
            "subtotal": "64000",
            "shipping_fee": "500",
            "total_amount": "64500",
            "items": items_json
        }, content_type="multipart/form-data")
        self.assertEqual(r1.status_code, 400)
        self.assertFalse(r1.get_json()["success"])

        # Missing receipt file when txid is provided
        r2 = self.client.post("/api/checkout", data={
            "customer_name": "Fatima Khan",
            "customer_phone": "03001234567",
            "city": "Lahore",
            "address": "Gulberg III",
            "payment_method": "jazzcash",
            "transaction_id": "JC-99887766",
            "subtotal": "64000",
            "shipping_fee": "500",
            "total_amount": "64500",
            "items": items_json
        }, content_type="multipart/form-data")
        self.assertEqual(r2.status_code, 400)
        self.assertIn("receipt", r2.get_json()["error"].lower())

        # Invalid fake image bytes rejected
        r3 = self.client.post("/api/checkout", data={
            "customer_name": "Fatima Khan",
            "customer_phone": "03001234567",
            "city": "Lahore",
            "address": "Gulberg III",
            "payment_method": "jazzcash",
            "transaction_id": "JC-99887766",
            "subtotal": "64000",
            "shipping_fee": "500",
            "total_amount": "64500",
            "items": items_json,
            "receipt_file": (io.BytesIO(b"NOT_AN_IMAGE"), "fake.jpg")
        }, content_type="multipart/form-data")
        self.assertEqual(r3.status_code, 400)

    def test_03_full_manual_verification_confirm_flow(self):
        """
        Tests Steps 2-8:
        - Upload screenshot + txid -> Awaiting Payment Verification & Pending (NEVER Paid/Confirmed)
        - Prevent duplicate txid
        - Unauthorized user cannot view receipt or confirm payment (401)
        - Owner logs in -> views awaiting verification -> views receipt -> confirms payment -> Paid & Confirmed + audit + notification
        """
        items_json = json.dumps([{"title": "Crimson Sheesha Silk", "price": 148000, "qty": 1, "size": "M"}])
        r = self.client.post("/api/checkout", data={
            "customer_name": "Ayesha Tariq",
            "customer_phone": "03009876543",
            "customer_email": "ayesha@example.com",
            "city": "Karachi",
            "address": "Clifton Block 4",
            "payment_method": "bank_transfer",
            "transaction_id": "UBL-REF-55443322",
            "subtotal": "148000",
            "shipping_fee": "500",
            "total_amount": "148500",
            "items": items_json,
            "receipt_file": (io.BytesIO(self._valid_jpg_bytes()), "ubl_receipt.jpg")
        }, content_type="multipart/form-data")
        self.assertEqual(r.status_code, 200)
        res = r.get_json()
        self.assertTrue(res["success"])
        self.assertEqual(res["payment_status"], "Awaiting Payment Verification")
        self.assertEqual(res["order_status"], "Pending")
        order_num = res["order_number"]

        # Duplicate transaction ID rejected
        r_dup = self.client.post("/api/checkout", data={
            "customer_name": "Fraud User",
            "customer_phone": "03001112222",
            "city": "Lahore",
            "address": "Model Town",
            "payment_method": "bank_transfer",
            "transaction_id": "UBL-REF-55443322",
            "subtotal": "64000",
            "shipping_fee": "500",
            "total_amount": "64500",
            "items": items_json,
            "receipt_file": (io.BytesIO(self._valid_jpg_bytes()), "dup.jpg")
        }, content_type="multipart/form-data")
        self.assertEqual(r_dup.status_code, 400)
        self.assertIn("already been submitted", r_dup.get_json()["error"])

        # Customer / unauthenticated user CANNOT view receipt or confirm payment
        self.assertEqual(self.client.get(f"/api/admin/receipt/{order_num}").status_code, 401)
        self.assertEqual(self.client.post(f"/api/admin/orders/{order_num}/confirm").status_code, 401)
        self.assertEqual(self.client.post(f"/api/admin/orders/{order_num}/reject").status_code, 401)

        # Owner logs in
        login_resp = self.client.post("/admin/login", data={
            "email": self.admin_email,
            "password": "OwnerPass123!"
        })
        self.assertEqual(login_resp.status_code, 302)

        # Dashboard shows order under Awaiting Payment Verification
        dash_html = self.client.get("/admin/orders").data.decode("utf-8")
        self.assertIn("Awaiting Payment Verification", dash_html)
        self.assertIn(order_num, dash_html)
        self.assertIn("UBL-REF-55443322", dash_html)

        # Owner views uploaded receipt securely
        rec_resp = self.client.get(f"/api/admin/receipt/{order_num}")
        self.assertEqual(rec_resp.status_code, 200)
        self.assertEqual(rec_resp.data, self._valid_jpg_bytes())

        # Owner manually confirms payment & order
        conf_resp = self.client.post(f"/api/admin/orders/{order_num}/confirm")
        self.assertEqual(conf_resp.status_code, 200)
        conf_json = conf_resp.get_json()
        self.assertTrue(conf_json["success"])
        self.assertEqual(conf_json["payment_status"], "Paid")
        self.assertEqual(conf_json["order_status"], "Confirmed")
        self.assertEqual(conf_json["verified_by"], self.admin_email)

        # Audit log recorded
        logs = database.get_payment_audit_logs(order_num)
        actions = [l["action"] for l in logs]
        self.assertIn("PAYMENT_CONFIRMED", actions)
        self.assertIn("ORDER_SUBMITTED_FOR_VERIFICATION", actions)

        # Customer receives confirmation notification on track-order
        track_html = self.client.get(f"/track-order?order={order_num}&phone=03009876543").data.decode("utf-8")
        self.assertIn("Payment Confirmed", track_html)
        self.assertIn("Confirmed", track_html)

    def test_04_reject_payment_and_customer_retry_flow(self):
        """Verify owner can reject unverified payment (keeps order unconfirmed) and customer can retry"""
        items_json = json.dumps([{"title": "Champagne Gold", "price": 108000, "qty": 1, "size": "L"}])
        r = self.client.post("/api/checkout", data={
            "customer_name": "Zainab Ali",
            "customer_phone": "03112223334",
            "city": "Islamabad",
            "address": "F-7/2",
            "payment_method": "easypaisa",
            "transaction_id": "EP-11223344",
            "subtotal": "108000",
            "shipping_fee": "500",
            "total_amount": "108500",
            "items": items_json,
            "receipt_file": (io.BytesIO(self._valid_pdf_bytes()), "receipt.pdf")
        }, content_type="multipart/form-data")
        order_num = r.get_json()["order_number"]

        # Owner logs in and rejects payment
        self.client.post("/admin/login", data={"email": self.admin_email, "password": "OwnerPass123!"})
        rej = self.client.post(f"/api/admin/orders/{order_num}/reject", json={"reason": "Funds not received in Easypaisa wallet"})
        self.assertEqual(rej.status_code, 200)
        self.assertEqual(rej.get_json()["payment_status"], "Rejected")
        self.assertEqual(rej.get_json()["order_status"], "Pending")

        # Customer sees rejection + retry form on track-order
        track_html = self.client.get(f"/track-order?order={order_num}&phone=03112223334").data.decode("utf-8")
        self.assertIn("Payment Rejected", track_html)
        self.assertIn("Funds not received in Easypaisa wallet", track_html)

        # Customer retries payment with new screenshot & txid
        retry_resp = self.client.post(f"/api/orders/{order_num}/retry-payment", data={
            "customer_phone": "03112223334",
            "payment_method": "bank_transfer",
            "transaction_id": "UBL-NEW-778899",
            "receipt_file": (io.BytesIO(self._valid_jpg_bytes()), "new_ubl.jpg")
        }, content_type="multipart/form-data")
        self.assertEqual(retry_resp.status_code, 200)
        self.assertEqual(retry_resp.get_json()["payment_status"], "Awaiting Payment Verification")


if __name__ == "__main__":
    unittest.main()
