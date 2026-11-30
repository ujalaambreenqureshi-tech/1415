<?php
require_once __DIR__ . '/auth.php';
require_admin_auth();
header('Location: /admin/orders.php');
exit;
?>

