<?php
error_reporting(0);
ini_set('display_errors', '0');
header('Content-Type: application/json; charset=utf-8');
header('Access-Control-Allow-Origin: *');
header('Access-Control-Allow-Methods: POST, OPTIONS');
header('Access-Control-Allow-Headers: Content-Type');

if ($_SERVER['REQUEST_METHOD'] === 'OPTIONS') {
    http_response_code(200);
    exit;
}

$data = $_POST;
if (empty($data)) {
    $raw = file_get_contents('php://input');
    $data = json_decode($raw, true) ?: [];
}

$method_key = strtolower(trim($data['payment_method'] ?? ''));
if ($method_key === 'ubl_bank_transfer') $method_key = 'bank_transfer';

$methods_map = [
    'bank_transfer' => 'UBL Bank Transfer',
    'jazzcash' => 'JazzCash',
    'easypaisa' => 'Easypaisa'
];

if (!isset($methods_map[$method_key])) {
    http_response_code(400);
    echo json_encode(['success' => false, 'error' => 'Invalid payment method. Choose UBL Bank Transfer, JazzCash, or Easypaisa.']);
    exit;
}

$items = $data['items'] ?? [];
if (is_string($items)) {
    $items = json_decode($items, true) ?: [];
}
if (empty($items)) {
    http_response_code(400);
    echo json_encode(['success' => false, 'error' => 'Cart is empty.']);
    exit;
}

$transaction_id = trim($data['transaction_id'] ?? '');
if (strlen($transaction_id) < 4) {
    http_response_code(400);
    echo json_encode(['success' => false, 'error' => 'Please enter a valid Transaction / Reference ID.']);
    exit;
}

$orders_file = __DIR__ . '/orders.json';
$existing = file_exists($orders_file) ? (json_decode(@file_get_contents($orders_file), true) ?: []) : [];

// Prevent duplicate Transaction ID
foreach ($existing as $ex) {
    if (strtolower(trim($ex['transaction_id'] ?? '')) === strtolower($transaction_id) && ($ex['payment_status'] ?? '') !== 'Rejected') {
        http_response_code(400);
        echo json_encode(['success' => false, 'error' => 'This Transaction / Reference ID has already been submitted. Please enter a unique reference ID.']);
        exit;
    }
}

// Validate required receipt upload
if (empty($_FILES['receipt_file']) || $_FILES['receipt_file']['error'] !== UPLOAD_ERR_OK) {
    http_response_code(400);
    echo json_encode(['success' => false, 'error' => 'Payment screenshot / PDF receipt is required.']);
    exit;
}

$orig_name = $_FILES['receipt_file']['name'] ?? '';
$ext = strtolower(pathinfo($orig_name, PATHINFO_EXTENSION));
if (!in_array($ext, ['jpg', 'jpeg', 'png', 'pdf'])) {
    http_response_code(400);
    echo json_encode(['success' => false, 'error' => 'Only JPG, JPEG, PNG, and PDF files are accepted.']);
    exit;
}

$size = intval($_FILES['receipt_file']['size'] ?? 0);
if ($size <= 0 || $size > 10 * 1024 * 1024) {
    http_response_code(400);
    echo json_encode(['success' => false, 'error' => 'Receipt file must be between 1 byte and 10 MB.']);
    exit;
}

$tmp_path = $_FILES['receipt_file']['tmp_name'];
$head = @file_get_contents($tmp_path, false, null, 0, 8);
$is_jpg = substr($head, 0, 3) === "\xff\xd8\xff";
$is_png = substr($head, 0, 8) === "\x89PNG\r\n\x1a\n";
$is_pdf = substr($head, 0, 5) === "%PDF-";
if ((in_array($ext, ['jpg', 'jpeg']) && !$is_jpg) || ($ext === 'png' && !$is_png) || ($ext === 'pdf' && !$is_pdf)) {
    http_response_code(400);
    echo json_encode(['success' => false, 'error' => 'Uploaded file content does not match a valid JPG, PNG, or PDF.']);
    exit;
}

$order_number = 'JUM-2026-' . rand(1000, 9999);
$receipts_dir = dirname(dirname(__DIR__)) . '/admin/data/receipts';
if (!is_dir($receipts_dir)) {
    @mkdir($receipts_dir, 0750, true);
}
$safe_receipt = 'receipt_' . $order_number . '_' . substr(md5(uniqid('', true)), 0, 8) . '.' . $ext;
if (!@move_uploaded_file($tmp_path, $receipts_dir . '/' . $safe_receipt)) {
    http_response_code(500);
    echo json_encode(['success' => false, 'error' => 'Failed to save receipt securely.']);
    exit;
}

$customer_name = trim($data['customer_name'] ?? '');
$customer_phone = trim($data['customer_phone'] ?? '');
$customer_email = trim($data['customer_email'] ?? '');
$city = trim($data['city'] ?? '');
$address = trim($data['address'] ?? '');
$sender_details = trim($data['sender_details'] ?? '');
$total_amount = floatval($data['total_amount'] ?? 0);
$currency = trim($data['currency'] ?? 'PKR');
$delivery_address = ($address ? $address . ', ' : '') . ($city ? $city . ', ' : '') . 'Pakistan';
$method_label = $sender_details ? ($methods_map[$method_key] . ' (' . $sender_details . ')') : $methods_map[$method_key];

$order_record = [
    'success' => true,
    'order_number' => $order_number,
    'order_status' => 'Pending',
    'payment_status' => 'Awaiting Payment Verification',
    'payment_method' => $method_label,
    'transaction_id' => $transaction_id,
    'receipt_path' => $safe_receipt,
    'has_receipt' => true,
    'customer_name' => $customer_name,
    'customer_phone' => $customer_phone,
    'customer_email' => $customer_email,
    'delivery_address' => $delivery_address,
    'subtotal' => floatval($data['subtotal'] ?? $total_amount),
    'shipping_fee' => floatval($data['shipping_fee'] ?? 500),
    'total_amount' => $total_amount,
    'currency' => $currency,
    'items' => $items,
    'audit_log' => [[
        'action' => 'ORDER_SUBMITTED_FOR_VERIFICATION',
        'by' => 'customer',
        'at' => date('c'),
        'details' => "Method: {$methods_map[$method_key]}, TxID: $transaction_id"
    ]],
    'timestamp' => date('c')
];

$existing[] = $order_record;
@file_put_contents($orders_file, json_encode($existing, JSON_PRETTY_PRINT), LOCK_EX);

echo json_encode($order_record);
exit;
?>
