<?php
require_once __DIR__ . '/auth.php';
require_admin_auth();

$order_num = trim($_GET['order'] ?? '');
if (!$order_num || !file_exists(ORDERS_JSON_FILE)) {
    http_response_code(404);
    exit('Receipt not found.');
}

$orders = json_decode(@file_get_contents(ORDERS_JSON_FILE), true) ?: [];
$receipt_name = '';
foreach ($orders as $o) {
    if (($o['order_number'] ?? '') === $order_num) {
        $receipt_name = basename($o['receipt_path'] ?? '');
        break;
    }
}

$file_path = ADMIN_DATA_DIR . '/receipts/' . $receipt_name;
if (!$receipt_name || !file_exists($file_path)) {
    http_response_code(404);
    exit('Receipt file missing.');
}

$ext = strtolower(pathinfo($receipt_name, PATHINFO_EXTENSION));
$mime = ($ext === 'pdf') ? 'application/pdf' : (($ext === 'png') ? 'image/png' : 'image/jpeg');
header('Content-Type: ' . $mime);
header('Content-Disposition: inline; filename="' . $receipt_name . '"');
readfile($file_path);
exit;
?>

