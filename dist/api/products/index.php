<?php
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store, no-cache, must-revalidate, max-age=0');

$products_file = dirname(dirname(__DIR__)) . '/admin/data/products.json';
$all = [];
if (file_exists($products_file)) {
    $all = json_decode(@file_get_contents($products_file), true) ?: [];
}

$published = array_values(array_filter($all, function($p) {
    return !isset($p['is_published']) || $p['is_published'] === true;
}));

echo json_encode(['success' => true, 'products' => $published]);
exit;
?>

