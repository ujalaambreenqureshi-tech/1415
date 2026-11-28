<?php
error_reporting(0);
ini_set('display_errors', '0');
header('Content-Type: application/json; charset=utf-8');
header('Access-Control-Allow-Origin: *');
header('Access-Control-Allow-Methods: POST, GET, OPTIONS');
header('Access-Control-Allow-Headers: Content-Type, Authorization');

if ($_SERVER['REQUEST_METHOD'] === 'OPTIONS') {
    http_response_code(200);
    exit;
}

$raw = file_get_contents('php://input');
$data = json_decode($raw, true);
if (empty($data)) {
    $data = $_POST;
}
if (empty($data)) {
    $data = [];
}

$method_key = isset($data['payment_method']) ? strtolower(trim($data['payment_method'])) : 'jazzcash';

$methods_map = [
    'jazzcash' => [
        'title' => 'JazzCash (Official Gateway)',
        'payment_status' => 'Pending Verification',
        'order_status' => 'Pending',
        'gateway' => 'jazzcash',
        'endpoint' => 'https://sandbox.jazzcash.com.pk/CustomerPortal/transactionmanagement/merchantform'
    ],
    'easypaisa' => [
        'title' => 'Easypaisa (Official Gateway)',
        'payment_status' => 'Pending Verification',
        'order_status' => 'Pending',
        'gateway' => 'easypaisa',
        'endpoint' => 'https://easypaystg.easypaisa.com.pk/easypay/Index.jsf'
    ],
    'card' => [
        'title' => 'Visa / Mastercard (3D Secure)',
        'payment_status' => 'Pending Verification',
        'order_status' => 'Pending',
        'gateway' => 'card',
        'endpoint' => ''
    ],
    'cod' => [
        'title' => 'Cash on Delivery (COD)',
        'payment_status' => 'Unpaid',
        'order_status' => 'Pending',
        'gateway' => 'cod',
        'endpoint' => ''
    ]
];

$chosen = isset($methods_map[$method_key]) ? $methods_map[$method_key] : $methods_map['jazzcash'];

$order_number = 'JUM-2026-' . rand(1000, 9999);

$customer_name = isset($data['customer_name']) ? trim($data['customer_name']) : '';
$customer_phone = isset($data['customer_phone']) ? trim($data['customer_phone']) : '';
$customer_email = isset($data['customer_email']) ? trim($data['customer_email']) : '';
$city = isset($data['city']) ? trim($data['city']) : '';
$address = isset($data['address']) ? trim($data['address']) : '';
$total_amount = isset($data['total_amount']) ? floatval($data['total_amount']) : 0;
$currency = isset($data['currency']) ? trim($data['currency']) : 'PKR';
$items = isset($data['items']) ? $data['items'] : [];

$delivery_address = ($address ? $address . ', ' : '') . ($city ? $city . ', ' : '') . 'Pakistan';

// Generate gateway payload if online method
$gateway_payload = null;
if ($chosen['gateway'] === 'jazzcash') {
    $now = date('YmdHis');
    $expiry = date('YmdHis', strtotime('+1 hour'));
    $gateway_payload = [
        'gateway' => 'jazzcash',
        'endpoint_url' => $chosen['endpoint'],
        'is_configured' => false,
        'params' => [
            'pp_Version' => '1.1',
            'pp_TxnType' => 'MWALLET',
            'pp_Language' => 'EN',
            'pp_MerchantID' => 'PENDING_MERCHANT_ID',
            'pp_TxnRefNo' => str_replace('-', '', $order_number),
            'pp_Amount' => strval(intval(round($total_amount * 100))),
            'pp_TxnCurrency' => 'PKR',
            'pp_TxnDateTime' => $now,
            'pp_BillReference' => substr(str_replace('-', '', $order_number), 0, 20),
            'pp_Description' => 'Jumma Couture Order',
            'pp_TxnExpiryDateTime' => $expiry,
            'pp_ReturnURL' => 'https://jummacouturebynoman.com/api/payment/callback/jazzcash'
        ]
    ];
} elseif ($chosen['gateway'] === 'easypaisa') {
    $gateway_payload = [
        'gateway' => 'easypaisa',
        'endpoint_url' => $chosen['endpoint'],
        'is_configured' => false,
        'params' => [
            'storeId' => 'PENDING_STORE_ID',
            'amount' => number_format($total_amount, 2, '.', ''),
            'postBackURL' => 'https://jummacouturebynoman.com/api/payment/callback/easypaisa',
            'orderRefNum' => $order_number,
            'expiryDate' => date('Ymd His', strtotime('+1 hour')),
            'autoRedirect' => '1',
            'paymentMethod' => 'MA_PAYMENT_METHOD',
            'mobileNum' => preg_replace('/[^0-9]/', '', $customer_phone),
            'emailAddress' => $customer_email ?: 'concierge@jummacouturebynoman.com'
        ]
    ];
}

$order_record = [
    'success' => true,
    'order_number' => $order_number,
    'order_status' => $chosen['order_status'],
    'payment_status' => $chosen['payment_status'],
    'payment_method' => $chosen['title'],
    'customer_name' => $customer_name,
    'customer_phone' => $customer_phone,
    'customer_email' => $customer_email,
    'delivery_address' => $delivery_address,
    'subtotal' => isset($data['subtotal']) ? floatval($data['subtotal']) : $total_amount,
    'shipping_fee' => isset($data['shipping_fee']) ? floatval($data['shipping_fee']) : 500,
    'total_amount' => $total_amount,
    'currency' => $currency,
    'items' => $items,
    'gateway_payload' => $gateway_payload,
    'timestamp' => date('c')
];

$orders_file = __DIR__ . '/orders.json';
$existing = [];
if (file_exists($orders_file)) {
    $existing = json_decode(@file_get_contents($orders_file), true) ?: [];
}
$existing[] = $order_record;
@file_put_contents($orders_file, json_encode($existing, JSON_PRETTY_PRINT));

echo json_encode($order_record);
exit;
?>
