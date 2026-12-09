<?php
require_once __DIR__ . '/auth.php';
unset($_SESSION['jc_admin_logged_in'], $_SESSION['jc_admin_email']);
session_regenerate_id(true);
header('Location: /admin/login.php');
exit;
?>

