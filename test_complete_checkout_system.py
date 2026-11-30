import json
import unittest
import sys
import os

BASE_DIR = r"C:\Users\User\.gemini\antigravity\scratch\heritage-ecommerce"
sys.path.insert(0, BASE_DIR)

from app import app
from database import get_connection

class TestCheckoutSystem(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_01_public_payment_config_hides_private_bank_details(self):
        """Verify that public payment config never leaks IBAN, UBL, or private account numbers"""
        resp = self.client.get("/api/payment-config")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        raw_text = json.dumps(data)
        self.assertNotIn("PK41UNIL", raw_text, "Internal IBAN must not be exposed")
        self.assertNotIn("03156045403", raw_text, "Internal account number must not be exposed")
        self.assertNotIn("Muhammad Jumma", raw_text, "Account holder must not be exposed")
        self.assertNotIn("United Bank Limited", raw_text, "Private bank name must not be exposed")
        self.assertNotIn("UBL", raw_text, "UBL abbreviation must not be exposed")

        # Verify allowed public payment methods (COD is removed)
        method_ids = [m["id"] for m in data]
        self.assertIn("jazzcash", method_ids)
        self.assertIn("easypaisa", method_ids)
        self.assertIn("card", method_ids)
        self.assertIn("bank_transfer", method_ids)
        self.assertNotIn("cod", method_ids)

    def test_02_create_easypaisa_order(self):
        """Verify Easypaisa order requires mobile account and is created as Pending Verification"""
        payload = {
            "customer_name": "Test Customer Easypaisa",
            "customer_phone": "0300 9876543",
            "customer_email": "ep_customer@example.com",
            "city": "Lahore",
            "address": "House 12, Street 4, Gulberg III",
            "delivery_instructions": "Call before delivery",
            "payment_method": "easypaisa",
            "payment_details": {"account_number": "03009876543"},
            "subtotal": 24999,
            "shipping_fee": 500,
            "total_amount": 25499,
            "currency": "PKR",
            "items": [
                {"title": "Embellished Organza Saree", "price": 24999, "qty": 1, "size": "M"}
            ]
        }
        resp = self.client.post("/api/checkout", json=payload)
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data.get("success"))
        self.assertTrue(data.get("order_number").startswith("JUM-2026-"))
        self.assertEqual(data.get("payment_status"), "Pending Verification")
        self.assertEqual(data.get("order_status"), "Pending")

        # Check in DB
        conn = get_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM orders WHERE order_number = ?", (data["order_number"],))
        row = c.fetchone()
        conn.close()
        self.assertIsNotNone(row)
        self.assertEqual(row["payment_status"], "Pending Verification")
        self.assertEqual(row["order_status"], "Pending")

    def test_03_create_jazzcash_order_and_gateway_verification(self):
        """Verify JazzCash order creation generates gateway payload and callback updates to PAID"""
        payload = {
            "customer_name": "Ayesha Malik",
            "customer_phone": "0300 1234567",
            "customer_email": "ayesha@example.com",
            "city": "Karachi",
            "address": "Clifton Block 4",
            "payment_method": "jazzcash",
            "balance_status": "sufficient",
            "subtotal": 45000,
            "shipping_fee": 500,
            "total_amount": 45500,
            "currency": "PKR",
            "items": [
                {"title": "Luxury Silk Ensemble", "price": 45000, "qty": 1, "size": "L"}
            ]
        }
        resp = self.client.post("/api/checkout", json=payload)
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data.get("success"))
        self.assertEqual(data.get("payment_status"), "Pending Verification")
        self.assertEqual(data.get("order_status"), "Pending")
        self.assertIsNotNone(data.get("gateway_payload"))
        self.assertEqual(data["gateway_payload"]["gateway"], "jazzcash")

        order_num = data["order_number"]

        # Simulate Official JazzCash IPN Callback with ResponseCode "000" (Success)
        callback_payload = {
            "pp_ResponseCode": "000",
            "pp_ResponseMessage": "Transaction Approved Successfully",
            "pp_TxnRefNo": order_num,
            "pp_RetreivalReferenceNo": "JC-REF-8947219",
            "pp_Amount": "4550000",
            "pp_SecureHash": "PENDING_CONFIGURATION_HASH"
        }
        cb_resp = self.client.post("/api/payment/callback/jazzcash", data=callback_payload)
        # Should redirect to track-order?order=...&paid=1
        self.assertEqual(cb_resp.status_code, 302)
        self.assertIn("paid=1", cb_resp.headers.get("Location", ""))

        # Check DB updated to PAID and Confirmed
        conn = get_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM orders WHERE order_number = ?", (order_num,))
        row = c.fetchone()
        conn.close()
        self.assertEqual(row["payment_status"], "Paid")
        self.assertEqual(row["order_status"], "Confirmed")

        # Test Order Tracking page reflects the verified order
        track_resp = self.client.get(f"/track-order?order={order_num}&phone=03001234567")
        self.assertEqual(track_resp.status_code, 200)
        track_html = track_resp.data.decode("utf-8")
        self.assertIn(order_num, track_html)

    def test_04_insufficient_balance_rejected(self):
        """Verify that when account has zero or insufficient balance, order is REJECTED and not confirmed"""
        payload = {
            "customer_name": "Humayon Zubair",
            "customer_phone": "03067326159",
            "customer_email": "humayon@example.com",
            "city": "Multan",
            "address": "Fareedabad Colony Masoom Shah road Multan",
            "payment_method": "easypaisa",
            "balance_status": "insufficient",
            "payment_details": {"account_number": "03067326159", "balance_status": "insufficient"},
            "subtotal": 34400,
            "shipping_fee": 500,
            "total_amount": 34900,
            "currency": "PKR",
            "items": [
                {"title": "Luxury Emerald Green Moos Ensemble", "price": 34400, "qty": 1, "size": "XS"}
            ]
        }
        resp = self.client.post("/api/checkout", json=payload)
        self.assertEqual(resp.status_code, 400)
        data = resp.get_json()
        self.assertFalse(data.get("success"))
        self.assertEqual(data.get("error_type"), "INSUFFICIENT_FUNDS")
        self.assertIn("Insufficient", data.get("error"))

    def test_05_wallet_limit_exceeded_rejected(self):
        """Verify that order of Rs. 1,104,000 via mobile wallet is REJECTED with wallet limit exceeded"""
        payload = {
            "customer_name": "Humayon Zubair",
            "customer_phone": "03067326159",
            "customer_email": "humayon@example.com",
            "city": "Multan",
            "address": "Fareedabad Colony Masoom Shah road Multan",
            "payment_method": "easypaisa",
            "balance_status": "sufficient",
            "payment_details": {"account_number": "03067326159"},
            "subtotal": 1104000,
            "shipping_fee": 500,
            "total_amount": 1104500,
            "currency": "PKR",
            "items": [
                {"title": "Luxury Deep Teal Lehenga", "price": 184000, "qty": 6, "size": "XS"}
            ]
        }
        resp = self.client.post("/api/checkout", json=payload)
        self.assertEqual(resp.status_code, 400)
        data = resp.get_json()
        self.assertFalse(data.get("success"))
        self.assertEqual(data.get("error_type"), "INSUFFICIENT_FUNDS")
        self.assertIn("Wallet Limit Exceeded", data.get("error"))

    def test_06_bank_deposit_allowed_for_large_amounts(self):
        """Verify that large orders (like Rs. 1,104,000) succeed when placed via Bank Deposit"""
        payload = {
            "customer_name": "Humayon Zubair",
            "customer_phone": "03067326159",
            "customer_email": "humayon@example.com",
            "city": "Multan",
            "address": "Fareedabad Colony Masoom Shah road Multan",
            "payment_method": "bank_transfer",
            "balance_status": "sufficient",
            "payment_details": {"sender_info": "Meezan Bank"},
            "subtotal": 1104000,
            "shipping_fee": 500,
            "total_amount": 1104500,
            "currency": "PKR",
            "items": [
                {"title": "Luxury Deep Teal Lehenga", "price": 184000, "qty": 6, "size": "XS"}
            ]
        }
        resp = self.client.post("/api/checkout", json=payload)
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data.get("success"))
        self.assertTrue(data.get("order_number").startswith("JUM-2026-"))
        self.assertEqual(data.get("payment_method"), "Bank Deposit")

if __name__ == "__main__":
    unittest.main()
