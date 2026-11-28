<?php
error_reporting(0);
ini_set('display_errors', '0');

$data = $_SERVER['REQUEST_METHOD'] === 'POST' ? $_POST : $_GET;
$order_ref = isset($data['order_number']) ? trim($data['order_number']) : '';
$status = isset($data['status']) ? trim($data['status']) : '';
$is_success = (strtolower($status) === 'paid' || strtolower($status) === 'success');

$orders_file = __DIR__ . '/../../checkout/orders.json';
if (file_exists($orders_file)) {
    $orders = json_decode(@file_get_contents($orders_file), true) ?: [];
    foreach ($orders as &$ord) {
        if ($ord['order_number'] === $order_ref) {
            $ord['payment_status'] = $is_success ? 'Paid' : 'Failed';
            $ord['order_status'] = $is_success ? 'Confirmed' : 'Pending';
            $ord['paid_at'] = date('c');
            break;
        }
    }
    @file_put_contents($orders_file, json_encode($orders, JSON_PRETTY_PRINT));
}

$redirect_url = '/track-order?order=' . urlencode($order_ref) . ($is_success ? '&paid=1' : '&failed=1');
header('Location: ' . $redirect_url);
exit;
?>

