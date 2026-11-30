<?php
error_reporting(0);
ini_set('display_errors', '0');

$data = $_SERVER['REQUEST_METHOD'] === 'POST' ? $_POST : $_GET;

$response_code = isset($data['pp_ResponseCode']) ? trim($data['pp_ResponseCode']) : '';
$order_ref = isset($data['pp_TxnRefNo']) ? trim($data['pp_TxnRefNo']) : '';
$amount = isset($data['pp_Amount']) ? (floatval($data['pp_Amount']) / 100.0) : 0;
$retrieval_ref = isset($data['pp_RetreivalReferenceNo']) ? trim($data['pp_RetreivalReferenceNo']) : '';

$is_success = ($response_code === '000');

$orders_file = __DIR__ . '/../../checkout/orders.json';
if (file_exists($orders_file)) {
    $orders = json_decode(@file_get_contents($orders_file), true) ?: [];
    foreach ($orders as &$ord) {
        $clean_ord_num = str_replace('-', '', $ord['order_number']);
        if ($clean_ord_num === $order_ref || $ord['order_number'] === $order_ref) {
            $ord['payment_status'] = $is_success ? 'Paid' : 'Failed';
            $ord['order_status'] = $is_success ? 'Confirmed' : 'Pending';
            $ord['retrieval_ref'] = $retrieval_ref;
            $ord['paid_at'] = date('c');
            break;
        }
    }
    @file_put_contents($orders_file, json_encode($orders, JSON_PRETTY_PRINT));
}

// Redirect customer to track order page
$redirect_url = '/track-order?order=' . urlencode($order_ref) . ($is_success ? '&paid=1' : '&failed=1');
header('Location: ' . $redirect_url);
exit;
?>

