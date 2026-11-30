<?php
if (session_status() === PHP_SESSION_NONE) {
    session_set_cookie_params([
        'lifetime' => 0,
        'path' => '/',
        'httponly' => true,
        'samesite' => 'Lax'
    ]);
    session_start();
}

define('ADMIN_DATA_DIR', __DIR__ . '/data');
define('ADMIN_CRED_FILE', ADMIN_DATA_DIR . '/admin_credentials.json');
define('ORDERS_JSON_FILE', dirname(__DIR__) . '/api/checkout/orders.json');
define('PRODUCTS_JSON_FILE', ADMIN_DATA_DIR . '/products.json');
define('PRODUCTS_UPLOAD_DIR', dirname(__DIR__) . '/static/images/uploads');

if (!is_dir(ADMIN_DATA_DIR)) {
    @mkdir(ADMIN_DATA_DIR, 0750, true);
}

function get_admin_record() {
    if (!file_exists(ADMIN_CRED_FILE)) {
        return null;
    }
    $data = json_decode(@file_get_contents(ADMIN_CRED_FILE), true);
    if (!is_array($data) || empty($data['email']) || empty($data['password_hash'])) {
        return null;
    }
    return $data;
}

function admin_exists_php() {
    return get_admin_record() !== null;
}

function save_admin_record($record) {
    return @file_put_contents(ADMIN_CRED_FILE, json_encode($record, JSON_PRETTY_PRINT), LOCK_EX) !== false;
}

function require_admin_auth() {
    if (!admin_exists_php()) {
        header('Location: /admin/setup.php');
        exit;
    }
    $record = get_admin_record();
    if (empty($_SESSION['jc_admin_logged_in']) || empty($_SESSION['jc_admin_email']) || strtolower($_SESSION['jc_admin_email']) !== strtolower($record['email'])) {
        header('Location: /admin/login.php');
        exit;
    }
    return $record;
}
?>

