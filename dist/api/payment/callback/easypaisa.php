<?php
error_reporting(0);
ini_set('display_errors', '0');

$data = $_SERVER['REQUEST_METHOD'] === 'POST' ? $_POST : $_GET;

$order_status = isset($data['orderStatus']) ? trim($data['orderStatus']) : (isset($data['status']) ? trim($data['status']) : '');
$response_code = isset($data['responseCode']) ? trim($data['responseCode']) : '';
$order_ref = isset($data['orderRefNum']) ? trim($data['orderRefNum']) : '';
$transaction_id = isset($data['transactionId']) ? trim($data['transactionId']) : '';

$is_success = (strtoupper($order_status) === 'PAID' || in_array($response_code, ['0000', '000']));

$orders_file = __DIR__ . '/../../checkout/orders.json';
if (file_exists($orders_file)) {
    $orders = json_decode(@file_get_contents($orders_file), true) ?: [];
    foreach ($orders as &$ord) {
        if ($ord['order_number'] === $order_ref) {
            $ord['payment_status'] = $is_success ? 'Paid' : 'Failed';
            $ord['order_status'] = $is_success ? 'Confirmed' : 'Pending';
            $ord['transaction_id'] = $transaction_id;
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

