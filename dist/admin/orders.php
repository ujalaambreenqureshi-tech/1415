<?php
require_once __DIR__ . '/auth.php';
$admin = require_admin_auth();

if (!is_dir(PRODUCTS_UPLOAD_DIR)) {
    @mkdir(PRODUCTS_UPLOAD_DIR, 0755, true);
}

function load_orders_php() {
    if (!file_exists(ORDERS_JSON_FILE)) return [];
    return json_decode(@file_get_contents(ORDERS_JSON_FILE), true) ?: [];
}

function load_products_php() {
    if (!file_exists(PRODUCTS_JSON_FILE)) return [];
    return json_decode(@file_get_contents(PRODUCTS_JSON_FILE), true) ?: [];
}

function save_products_php($list) {
    return @file_put_contents(PRODUCTS_JSON_FILE, json_encode(array_values($list), JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE), LOCK_EX) !== false;
}

function slugify_php($text) {
    $s = strtolower(trim(preg_replace('/[^A-Za-z0-9]+/', '-', $text), '-'));
    return $s ?: ('product-' . substr(md5(uniqid()), 0, 6));
}

$orders = array_reverse(load_orders_php());
$products = load_products_php();

$msg = '';
$err = '';
$active_tab = $_GET['tab'] ?? 'orders';

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $action = $_POST['action'] ?? '';

    if ($action === 'update_order') {
        $active_tab = 'orders';
        $order_num = trim($_POST['order_number'] ?? '');
        $pay_status = trim($_POST['payment_status'] ?? '');
        $ord_status = trim($_POST['order_status'] ?? '');
        $all = load_orders_php();
        foreach ($all as &$o) {
            if (($o['order_number'] ?? '') === $order_num) {
                if ($pay_status) $o['payment_status'] = $pay_status;
                if ($ord_status) $o['order_status'] = $ord_status;
                break;
            }
        }
        unset($o);
        @file_put_contents(ORDERS_JSON_FILE, json_encode($all, JSON_PRETTY_PRINT), LOCK_EX);
        $orders = array_reverse($all);
        $msg = "Order $order_num updated successfully.";

    } elseif ($action === 'confirm_payment') {
        $active_tab = 'orders';
        $order_num = trim($_POST['order_number'] ?? '');
        $all = load_orders_php();
        $now = date('Y-m-d H:i:s T');
        foreach ($all as &$o) {
            if (($o['order_number'] ?? '') === $order_num) {
                $o['payment_status'] = 'Paid';
                $o['order_status'] = 'Confirmed';
                $o['verified_by'] = $admin['email'];
                $o['verified_at'] = $now;
                $o['rejection_reason'] = '';
                $o['notification_message'] = "Payment verified and order $order_num confirmed on $now.";
                if (!isset($o['audit_log']) || !is_array($o['audit_log'])) $o['audit_log'] = [];
                $o['audit_log'][] = ['action' => 'PAYMENT_CONFIRMED', 'by' => $admin['email'], 'at' => $now];
                break;
            }
        }
        unset($o);
        @file_put_contents(ORDERS_JSON_FILE, json_encode($all, JSON_PRETTY_PRINT), LOCK_EX);
        $orders = array_reverse($all);
        $msg = "Order $order_num marked Paid & Confirmed!";

    } elseif ($action === 'reject_payment') {
        $active_tab = 'orders';
        $order_num = trim($_POST['order_number'] ?? '');
        $reason = trim($_POST['reason'] ?? 'Payment not received in our account or invalid receipt.');
        $all = load_orders_php();
        $now = date('Y-m-d H:i:s T');
        foreach ($all as &$o) {
            if (($o['order_number'] ?? '') === $order_num) {
                $o['payment_status'] = 'Rejected';
                $o['order_status'] = 'Pending';
                $o['verified_by'] = $admin['email'];
                $o['verified_at'] = $now;
                $o['rejection_reason'] = $reason;
                $o['notification_message'] = "Payment rejected ($reason). Order remains unconfirmed.";
                if (!isset($o['audit_log']) || !is_array($o['audit_log'])) $o['audit_log'] = [];
                $o['audit_log'][] = ['action' => 'PAYMENT_REJECTED', 'by' => $admin['email'], 'at' => $now, 'reason' => $reason];
                break;
            }
        }
        unset($o);
        @file_put_contents(ORDERS_JSON_FILE, json_encode($all, JSON_PRETTY_PRINT), LOCK_EX);
        $orders = array_reverse($all);
        $msg = "Payment for order $order_num rejected. Order remains unconfirmed.";

    } elseif ($action === 'save_product') {
        $active_tab = 'products';
        $prod_id = trim($_POST['id'] ?? '');
        $title = trim($_POST['title'] ?? '');
        $subtitle = trim($_POST['subtitle'] ?? '');
        $description = trim($_POST['description'] ?? '');
        $category = trim($_POST['category'] ?? 'Bridal');
        $occasions = $_POST['occasions'] ?? [$category];
        if (!is_array($occasions) || empty($occasions)) $occasions = [$category];
        $primary_occasion = $occasions[0];

        $base_price = floatval($_POST['base_price_pkr'] ?? 0);
        $sale_price = floatval($_POST['sale_price_pkr'] ?? $base_price);
        if ($base_price < $sale_price) $base_price = $sale_price;

        $color_name = trim($_POST['color_name'] ?? 'Original') ?: 'Original';
        $color_hex = trim($_POST['color_hex'] ?? '#0E0D0D') ?: '#0E0D0D';
        $stock_count = intval($_POST['stock_count'] ?? 5);
        $sizes_raw = trim($_POST['sizes'] ?? 'XS, S, M, L, XL, Custom Stitched');
        $sizes = array_values(array_filter(array_map('trim', explode(',', $sizes_raw))));
        if (empty($sizes)) $sizes = ['XS', 'S', 'M', 'L', 'XL'];

        $fabric = trim($_POST['fabric'] ?? '');
        $embellishment = trim($_POST['embellishment_details'] ?? '');
        $is_published = !empty($_POST['is_published']);
        $is_bridal = (stripos($category, 'bridal') !== false) || in_array('Bridal', $occasions);

        if (!$title || $sale_price <= 0) {
            $err = 'Product name and a valid price are required.';
        } else {
            // Handle multiple uploaded images
            $uploaded_imgs = [];
            if (!empty($_FILES['images']['name'][0])) {
                $count = count($_FILES['images']['name']);
                for ($i = 0; $i < $count; $i++) {
                    if ($_FILES['images']['error'][$i] === UPLOAD_ERR_OK) {
                        $orig = $_FILES['images']['name'][$i];
                        $ext = strtolower(pathinfo($orig, PATHINFO_EXTENSION));
                        if (in_array($ext, ['jpg', 'jpeg', 'png', 'webp'])) {
                            $safe = 'prod_' . substr(md5(uniqid('', true)), 0, 8) . '_' . preg_replace('/[^A-Za-z0-9._-]/', '_', $orig);
                            if (@move_uploaded_file($_FILES['images']['tmp_name'][$i], PRODUCTS_UPLOAD_DIR . '/' . $safe)) {
                                $uploaded_imgs[] = 'uploads/' . $safe;
                            }
                        }
                    }
                }
            }

            $existing_idx = -1;
            foreach ($products as $idx => $ex) {
                if ($prod_id && ($ex['id'] ?? '') === $prod_id) {
                    $existing_idx = $idx;
                    break;
                }
            }

            $existing = ($existing_idx >= 0) ? $products[$existing_idx] : null;
            $gallery = [];
            if (!empty($uploaded_imgs)) {
                $labels = ['Model View', 'Shirt Front', 'Shirt Back', 'Shalwar / Trouser', 'Dupatta'];
                foreach ($uploaded_imgs as $i => $img_rel) {
                    $gallery[] = [
                        'id' => 'gal_' . substr(md5(uniqid('', true)), 0, 6),
                        'title' => $labels[$i] ?? ('View ' . ($i + 1)),
                        'caption' => $title,
                        'image' => $img_rel
                    ];
                }
                $main_img = $uploaded_imgs[0];
            } elseif ($existing) {
                $gallery = $existing['gallery_images'] ?? [];
                $main_img = $existing['colors'][0]['image'] ?? 'emerald-gold-lehenga.jpg';
            } else {
                $err = 'Please upload at least 1 product image.';
            }

            if (!$err) {
                $new_id = $existing ? $existing['id'] : ('prod_' . substr(md5(uniqid('', true)), 0, 8));
                $slug = $existing ? $existing['slug'] : (slugify_php($title) . '-' . substr(md5(uniqid('', true)), 0, 4));
                $prod_obj = [
                    'id' => $new_id,
                    'slug' => $slug,
                    'title' => $title,
                    'subtitle' => $subtitle,
                    'description' => $description,
                    'category' => $category,
                    'occasion' => $primary_occasion,
                    'occasions' => array_values($occasions),
                    'collection' => $category,
                    'is_bridal' => $is_bridal,
                    'base_price_pkr' => intval($base_price),
                    'sale_price_pkr' => intval($sale_price),
                    'base_price_usd' => intval(round($base_price / 278)),
                    'sale_price_usd' => intval(round($sale_price / 278)),
                    'sku' => $existing['sku'] ?? ('JUM-' . strtoupper(substr(md5($new_id), 0, 6))),
                    'rating' => $existing['rating'] ?? 5.0,
                    'review_count' => $existing['review_count'] ?? 0,
                    'fabric' => $fabric,
                    'care' => $existing['care'] ?? 'Professional Dry Clean Only.',
                    'fabric_details' => $existing['fabric_details'] ?? [],
                    'embellishment_details' => $embellishment,
                    'specifications' => $existing['specifications'] ?? [],
                    'gallery_images' => $gallery,
                    'colors' => [[
                        'name' => $color_name,
                        'hex' => $color_hex,
                        'image' => $main_img,
                        'in_stock' => $stock_count > 0,
                        'stock_count' => $stock_count,
                        'variant_id' => 'var_' . $new_id
                    ]],
                    'sizes' => $sizes,
                    'is_featured' => true,
                    'is_bestseller' => $existing['is_bestseller'] ?? false,
                    'is_new' => true,
                    'is_published' => $is_published
                ];

                if ($existing_idx >= 0) {
                    $products[$existing_idx] = $prod_obj;
                } else {
                    array_unshift($products, $prod_obj);
                }
                save_products_php($products);
                $msg = $is_published ? "Product '$title' saved and published live!" : "Product '$title' saved as unpublished draft.";
            }
        }

    } elseif ($action === 'toggle_publish') {
        $active_tab = 'products';
        $pid = trim($_POST['product_id'] ?? '');
        foreach ($products as &$p) {
            if (($p['id'] ?? '') === $pid) {
                $curr = !isset($p['is_published']) || $p['is_published'] === true;
                $p['is_published'] = !$curr;
                $msg = $p['is_published'] ? "Product published live!" : "Product unpublished (hidden from store).";
                break;
            }
        }
        unset($p);
        save_products_php($products);

    } elseif ($action === 'delete_product') {
        $active_tab = 'products';
        $pid = trim($_POST['product_id'] ?? '');
        $products = array_values(array_filter($products, function($p) use ($pid) {
            return ($p['id'] ?? '') !== $pid;
        }));
        save_products_php($products);
        $msg = 'Product deleted permanently.';

    } elseif (in_array($action, ['img_add', 'img_replace', 'img_delete', 'img_set_main', 'img_move'])) {
        $active_tab = 'products';
        $pid = trim($_POST['product_id'] ?? '');
        $idx = intval($_POST['img_index'] ?? -1);
        foreach ($products as &$p) {
            if (($p['id'] ?? '') !== $pid) continue;
            if (empty($p['gallery_images'])) {
                $p['gallery_images'] = [['id' => 'gal_0', 'title' => 'Main Image', 'caption' => $p['title'] ?? '', 'image' => $p['colors'][0]['image'] ?? 'emerald-gold-lehenga.jpg']];
            }
            $gal = &$p['gallery_images'];

            if ($action === 'img_add' && !empty($_FILES['images']['name'][0])) {
                $cnt = count($_FILES['images']['name']);
                $added = 0;
                for ($i = 0; $i < $cnt; $i++) {
                    if ($_FILES['images']['error'][$i] === UPLOAD_ERR_OK) {
                        $orig = $_FILES['images']['name'][$i];
                        $ext = strtolower(pathinfo($orig, PATHINFO_EXTENSION));
                        if (in_array($ext, ['jpg', 'jpeg', 'png', 'webp'])) {
                            $safe = 'prod_' . substr(md5(uniqid('', true)), 0, 8) . '_' . preg_replace('/[^A-Za-z0-9._-]/', '_', $orig);
                            if (@move_uploaded_file($_FILES['images']['tmp_name'][$i], PRODUCTS_UPLOAD_DIR . '/' . $safe)) {
                                $gal[] = ['id' => 'gal_' . substr(md5(uniqid('', true)), 0, 6), 'title' => 'View ' . (count($gal) + 1), 'caption' => $p['title'] ?? '', 'image' => 'uploads/' . $safe];
                                $added++;
                            }
                        }
                    }
                }
                if (!empty($p['colors']) && empty($p['colors'][0]['image']) && !empty($gal)) $p['colors'][0]['image'] = $gal[0]['image'];
                $msg = "Added $added image(s) to product.";
            } elseif ($action === 'img_replace' && isset($gal[$idx]) && !empty($_FILES['image']['name'])) {
                if ($_FILES['image']['error'] === UPLOAD_ERR_OK) {
                    $orig = $_FILES['image']['name'];
                    $ext = strtolower(pathinfo($orig, PATHINFO_EXTENSION));
                    if (in_array($ext, ['jpg', 'jpeg', 'png', 'webp'])) {
                        $safe = 'prod_' . substr(md5(uniqid('', true)), 0, 8) . '_' . preg_replace('/[^A-Za-z0-9._-]/', '_', $orig);
                        if (@move_uploaded_file($_FILES['image']['tmp_name'], PRODUCTS_UPLOAD_DIR . '/' . $safe)) {
                            $gal[$idx]['image'] = 'uploads/' . $safe;
                            if ($idx === 0 && !empty($p['colors'])) $p['colors'][0]['image'] = 'uploads/' . $safe;
                            $msg = 'Product image replaced.';
                        }
                    }
                }
            } elseif ($action === 'img_delete' && isset($gal[$idx])) {
                if (count($gal) <= 1) {
                    $err = 'Cannot delete the last remaining image. Replace it instead.';
                } else {
                    array_splice($gal, $idx, 1);
                    if (!empty($p['colors'])) $p['colors'][0]['image'] = $gal[0]['image'];
                    $msg = 'Image deleted from product.';
                }
            } elseif ($action === 'img_set_main' && isset($gal[$idx])) {
                $chosen = $gal[$idx];
                array_splice($gal, $idx, 1);
                array_unshift($gal, $chosen);
                if (!empty($p['colors'])) $p['colors'][0]['image'] = $chosen['image'];
                $msg = 'Main/featured product image updated.';
            } elseif ($action === 'img_move' && isset($gal[$idx])) {
                $to = intval($_POST['to_index'] ?? -1);
                if (isset($gal[$to])) {
                    $tmp = $gal[$idx];
                    $gal[$idx] = $gal[$to];
                    $gal[$to] = $tmp;
                    if (!empty($p['colors'])) $p['colors'][0]['image'] = $gal[0]['image'];
                    $msg = 'Product images reordered.';
                }
            }
            unset($gal);
            break;
        }
        unset($p);
        save_products_php($products);

    } elseif ($action === 'change_password') {
        $active_tab = 'security';
        $curr = $_POST['current_password'] ?? '';
        $newp = $_POST['new_password'] ?? '';
        $conf = $_POST['confirm_password'] ?? '';
        if (!password_verify($curr, $admin['password_hash'])) {
            $err = 'Current password is incorrect.';
        } elseif (strlen($newp) < 8) {
            $err = 'New password must be at least 8 characters.';
        } elseif ($newp !== $conf) {
            $err = 'New passwords do not match.';
        } else {
            $admin['password_hash'] = password_hash($newp, PASSWORD_DEFAULT);
            $admin['updated_at'] = date('c');
            save_admin_record($admin);
            $msg = 'Admin password updated securely.';
        }
    }
}
?>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="robots" content="noindex, nofollow" />
  <title>Owner Admin Dashboard | Jumma Couture by Noman</title>
  <link href="https://fonts.googleapis.com/css2?family=Cinzel:wght@600;700&family=Montserrat:wght@400;500;600;700&display=swap" rel="stylesheet" />
  <style>
    * { box-sizing: border-box; }
    body { margin: 0; font-family: 'Montserrat', sans-serif; background: #FAF8F5; color: #0E0D0D; }
    .topbar { background: #0E0D0D; color: #FAF8F5; padding: 16px 24px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; }
    .topbar h1 { font-family: 'Cinzel', serif; font-size: 19px; margin: 0; color: #CBB279; }
    .topbar-right { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; font-size: 12px; }
    .btn { padding: 8px 14px; border-radius: 5px; font-weight: 600; text-decoration: none; font-size: 12px; cursor: pointer; border: none; display: inline-block; }
    .btn-dark { background: #0E0D0D; color: #FAF8F5; }
    .btn-gold { background: #BFA15F; color: #0E0D0D; }
    .btn-danger { background: #991B1B; color: #FFF; }
    .container { max-width: 1320px; margin: 24px auto 60px; padding: 0 16px; }
    .tabs { display: flex; gap: 8px; border-bottom: 2px solid #E8E2D9; margin-bottom: 20px; overflow-x: auto; }
    .tab-btn { padding: 11px 18px; background: none; border: none; font-family: inherit; font-size: 13px; font-weight: 600; color: #6E6860; cursor: pointer; border-bottom: 3px solid transparent; margin-bottom: -2px; white-space: nowrap; }
    .tab-btn.active { color: #0E0D0D; border-bottom-color: #BFA15F; }
    .card { background: #FFF; border: 1px solid #E8E2D9; border-radius: 8px; padding: 20px; margin-bottom: 24px; overflow-x: auto; box-shadow: 0 2px 10px rgba(0,0,0,0.03); }
    .alert-ok { background: #DCFCE7; border: 1px solid #86EFAC; color: #166534; padding: 11px 15px; border-radius: 6px; margin-bottom: 16px; font-size: 13px; font-weight: 500; }
    .alert-err { background: #FEE2E2; border: 1px solid #FCA5A5; color: #991B1B; padding: 11px 15px; border-radius: 6px; margin-bottom: 16px; font-size: 13px; font-weight: 500; }
    table { width: 100%; border-collapse: collapse; font-size: 12.5px; min-width: 680px; }
    th, td { padding: 11px 12px; border-bottom: 1px solid #EFEAE2; text-align: left; vertical-align: middle; }
    th { background: #FAF8F5; font-weight: 700; white-space: nowrap; }
    .form-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 14px; margin-bottom: 14px; }
    .field-label { display: block; font-size: 11.5px; font-weight: 600; margin-bottom: 5px; color: #2A2621; }
    .input-ctrl { width: 100%; padding: 8px 11px; border: 1px solid #DDD6CA; border-radius: 5px; font-size: 12.5px; font-family: inherit; }
    .badge { padding: 3px 9px; border-radius: 12px; font-size: 11px; font-weight: 700; display: inline-block; }
    .badge-pub { background: #DCFCE7; color: #166534; }
    .badge-draft { background: #FEF3C7; color: #92400E; }
    @media (max-width: 640px) {
      .topbar { padding: 14px 16px; }
      .topbar h1 { font-size: 16px; }
      .card { padding: 14px; }
    }
  </style>
</head>
<body>
  <div class="topbar">
    <h1>Jumma Couture — Owner Admin Dashboard</h1>
    <div class="topbar-right">
      <span>🔒 <?= htmlspecialchars($admin['email']) ?></span>
      <a href="/" target="_blank" class="btn btn-gold">View Live Store</a>
      <a href="/admin/logout.php" class="btn btn-danger">Sign Out</a>
    </div>
  </div>

  <div class="container">
    <?php if ($msg): ?><div class="alert-ok">✓ <?= htmlspecialchars($msg) ?></div><?php endif; ?>
    <?php if ($err): ?><div class="alert-err">⚠ <?= htmlspecialchars($err) ?></div><?php endif; ?>

    <div class="tabs">
      <button class="tab-btn <?= $active_tab === 'orders' ? 'active' : '' ?>" onclick="showTab('orders', this)">Customer Orders (<?= count($orders) ?>)</button>
      <button class="tab-btn <?= $active_tab === 'products' ? 'active' : '' ?>" onclick="showTab('products', this)">Product Management (<?= count($products) ?>)</button>
      <button class="tab-btn <?= $active_tab === 'security' ? 'active' : '' ?>" onclick="showTab('security', this)">Security &amp; Password</button>
    </div>

    <!-- TAB 1: ORDERS -->
    <?php $awaiting = array_values(array_filter($orders, function($o) { return in_array($o['payment_status'] ?? '', ['Awaiting Payment Verification', 'Pending Verification']); })); ?>
    <div id="tab-orders" style="display: <?= $active_tab === 'orders' ? 'block' : 'none' ?>;">
      <div class="card" style="border: 1.5px solid #BFA15F; background: #FFFDF8;">
        <h2 style="font-family: 'Cinzel', serif; font-size: 18px; margin: 0 0 6px 0;">⏳ Awaiting Payment Verification (<?= count($awaiting) ?>)</h2>
        <p style="font-size: 12px; color: #6E6860; margin: 0 0 14px 0;">Check your actual UBL Bank / JazzCash / Easypaisa receiving account before confirming payment.</p>
        <?php if (empty($awaiting)): ?>
          <p style="color: #6E6860; font-size: 13px;">✓ No orders are awaiting payment verification.</p>
        <?php else: ?>
          <table>
            <thead>
              <tr>
                <th>Order #</th>
                <th>Customer</th>
                <th>Method &amp; TxID</th>
                <th>Items &amp; Total</th>
                <th>Receipt</th>
                <th>Verification Actions</th>
              </tr>
            </thead>
            <tbody>
              <?php foreach ($awaiting as $o): ?>
              <tr>
                <td><strong><?= htmlspecialchars($o['order_number'] ?? '') ?></strong></td>
                <td><strong><?= htmlspecialchars($o['customer_name'] ?? '') ?></strong><br /><small><?= htmlspecialchars($o['customer_phone'] ?? '') ?></small></td>
                <td><strong><?= htmlspecialchars($o['payment_method'] ?? '') ?></strong><br /><small style="font-family:monospace;">TxID: <?= htmlspecialchars($o['transaction_id'] ?? '') ?></small></td>
                <td>
                  <strong>Rs. <?= number_format(floatval($o['total_amount'] ?? 0)) ?></strong>
                  <?php if (!empty($o['items'])): foreach ($o['items'] as $it): ?>
                    <div style="font-size:11px;color:#6E6860;">• <?= htmlspecialchars($it['title'] ?? '') ?> (<?= htmlspecialchars($it['size'] ?? 'M') ?> × <?= intval($it['qty'] ?? 1) ?>)</div>
                  <?php endforeach; endif; ?>
                </td>
                <td>
                  <?php if (!empty($o['receipt_path'])): ?>
                    <button type="button" class="btn btn-dark" onclick="viewReceiptPhp('<?= htmlspecialchars($o['order_number'] ?? '') ?>', '<?= htmlspecialchars($o['receipt_path'] ?? '') ?>')">🖼️ View Receipt</button>
                  <?php else: ?>
                    <small style="color:#991B1B;">None</small>
                  <?php endif; ?>
                </td>
                <td>
                  <div style="display:flex;gap:6px;flex-wrap:wrap;">
                    <form method="POST" style="display:inline;" onsubmit="return confirm('Confirm that funds arrived in your receiving account?');">
                      <input type="hidden" name="action" value="confirm_payment" />
                      <input type="hidden" name="order_number" value="<?= htmlspecialchars($o['order_number'] ?? '') ?>" />
                      <button type="submit" class="btn" style="background:#166534;color:#FFF;">✓ Confirm Payment &amp; Order</button>
                    </form>
                    <form method="POST" style="display:inline;" onsubmit="var r=prompt('Reason for rejecting payment:','Funds not received or invalid receipt.'); if(!r)return false; this.reason.value=r;">
                      <input type="hidden" name="action" value="reject_payment" />
                      <input type="hidden" name="order_number" value="<?= htmlspecialchars($o['order_number'] ?? '') ?>" />
                      <input type="hidden" name="reason" value="" />
                      <button type="submit" class="btn btn-danger">✕ Reject Payment</button>
                    </form>
                  </div>
                </td>
              </tr>
              <?php endforeach; ?>
            </tbody>
          </table>
        <?php endif; ?>
      </div>

      <div class="card">
        <h2 style="font-family: 'Cinzel', serif; font-size: 18px; margin-top: 0;">All Customer Orders (<?= count($orders) ?>)</h2>
        <?php if (empty($orders)): ?>
          <p style="color: #6E6860; font-size: 13px;">No orders recorded yet.</p>
        <?php else: ?>
          <table>
            <thead>
              <tr>
                <th>Order #</th>
                <th>Customer Details</th>
                <th>Ordered Items</th>
                <th>Payment</th>
                <th>Total</th>
                <th>Payment Status</th>
                <th>Order Status</th>
                <th>Save</th>
              </tr>
            </thead>
            <tbody>
              <?php foreach ($orders as $o): ?>
              <tr>
                <td><strong><?= htmlspecialchars($o['order_number'] ?? '') ?></strong><br /><small style="color:#6E6860;"><?= htmlspecialchars(substr($o['timestamp'] ?? '', 0, 10)) ?></small></td>
                <td>
                  <strong><?= htmlspecialchars($o['customer_name'] ?? '') ?></strong><br />
                  <small><?= htmlspecialchars($o['customer_phone'] ?? '') ?></small><br />
                  <small style="color:#6E6860;"><?= htmlspecialchars($o['delivery_address'] ?? '') ?></small>
                </td>
                <td>
                  <?php if (!empty($o['items'])): foreach ($o['items'] as $it): ?>
                    <div style="font-size:11.5px;margin-bottom:2px;">• <?= htmlspecialchars($it['title'] ?? '') ?> (<?= htmlspecialchars($it['size'] ?? 'M') ?> × <?= intval($it['qty'] ?? 1) ?>)</div>
                  <?php endforeach; endif; ?>
                </td>
                <td>
                  <?= htmlspecialchars($o['payment_method'] ?? '') ?><br />
                  <small style="font-family:monospace;">TxID: <?= htmlspecialchars($o['transaction_id'] ?? '') ?></small>
                  <?php if (!empty($o['receipt_path'])): ?>
                    <br /><button type="button" class="btn" style="padding:3px 7px;font-size:10.5px;background:#EEE;margin-top:3px;" onclick="viewReceiptPhp('<?= htmlspecialchars($o['order_number'] ?? '') ?>', '<?= htmlspecialchars($o['receipt_path'] ?? '') ?>')">🖼️ Receipt</button>
                  <?php endif; ?>
                  <?php if (!empty($o['verified_by'])): ?>
                    <br /><small style="color:#166534;">By: <?= htmlspecialchars($o['verified_by']) ?> (<?= htmlspecialchars($o['verified_at'] ?? '') ?>)</small>
                  <?php endif; ?>
                </td>
                <td><strong>Rs. <?= number_format(floatval($o['total_amount'] ?? 0)) ?></strong></td>
                <form method="POST">
                  <input type="hidden" name="action" value="update_order" />
                  <input type="hidden" name="order_number" value="<?= htmlspecialchars($o['order_number'] ?? '') ?>" />
                  <td>
                    <select name="payment_status" class="input-ctrl">
                      <?php foreach (['Awaiting Payment Verification', 'Pending Verification', 'Paid', 'Rejected', 'Failed', 'Refunded', 'Unpaid'] as $ps): ?>
                        <option value="<?= $ps ?>" <?= (($o['payment_status'] ?? '') === $ps) ? 'selected' : '' ?>><?= $ps ?></option>
                      <?php endforeach; ?>
                    </select>
                  </td>
                  <td>
                    <select name="order_status" class="input-ctrl">
                      <?php foreach (['Pending', 'Confirmed', 'Processing', 'Shipped', 'Delivered', 'Cancelled'] as $os): ?>
                        <option value="<?= $os ?>" <?= (($o['order_status'] ?? '') === $os) ? 'selected' : '' ?>><?= $os ?></option>
                      <?php endforeach; ?>
                    </select>
                  </td>
                  <td><button type="submit" class="btn btn-gold">Save</button></td>
                </form>
              </tr>
              <?php endforeach; ?>
            </tbody>
          </table>
        <?php endif; ?>
      </div>
    </div>

    <!-- TAB 2: PRODUCTS -->
    <div id="tab-products" style="display: <?= $active_tab === 'products' ? 'block' : 'none' ?>;">
      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;margin-bottom:18px;">
          <div>
            <h2 style="font-family: 'Cinzel', serif; font-size: 18px; margin: 0;">Store Products (<?= count($products) ?>)</h2>
            <p style="font-size:12px;color:#6E6860;margin:4px 0 0 0;">Changes saved here update your live website automatically.</p>
          </div>
          <button type="button" class="btn btn-dark" onclick="openAddProductPhp()">➕ Add New Product</button>
        </div>

        <div id="php-product-editor" style="display:none;background:#FAF8F5;border:1.5px solid #CBB279;border-radius:8px;padding:18px;margin-bottom:22px;">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
            <h3 id="php-form-title" style="font-family:'Cinzel',serif;font-size:16px;margin:0;">Add New Product</h3>
            <button type="button" onclick="document.getElementById('php-product-editor').style.display='none'" style="background:none;border:none;font-size:20px;cursor:pointer;">&times;</button>
          </div>
          <form method="POST" enctype="multipart/form-data">
            <input type="hidden" name="action" value="save_product" />
            <input type="hidden" name="id" id="php-prod-id" value="" />
            <div class="form-grid">
              <div><label class="field-label">Product Name *</label><input type="text" name="title" id="php-prod-title" class="input-ctrl" required /></div>
              <div><label class="field-label">Subtitle</label><input type="text" name="subtitle" id="php-prod-subtitle" class="input-ctrl" /></div>
              <div>
                <label class="field-label">Primary Category *</label>
                <select name="category" id="php-prod-category" class="input-ctrl">
                  <option value="Bridal">Bridal</option>
                  <option value="Wedding">Wedding</option>
                  <option value="Festive">Festive</option>
                  <option value="Party Wear">Party Wear</option>
                  <option value="Accessories">Accessories</option>
                </select>
              </div>
              <div><label class="field-label">Original Price (PKR) *</label><input type="number" name="base_price_pkr" id="php-prod-base" class="input-ctrl" required min="1" /></div>
              <div><label class="field-label">Sale Price (PKR) *</label><input type="number" name="sale_price_pkr" id="php-prod-sale" class="input-ctrl" required min="1" /></div>
              <div>
                <label class="field-label">Color Name &amp; Swatch</label>
                <div style="display:flex;gap:6px;">
                  <input type="text" name="color_name" id="php-prod-color" class="input-ctrl" placeholder="e.g. Emerald Green" />
                  <input type="color" name="color_hex" id="php-prod-hex" value="#093D37" style="width:42px;height:35px;border:1px solid #DDD;border-radius:4px;" />
                </div>
              </div>
              <div><label class="field-label">Stock Quantity</label><input type="number" name="stock_count" id="php-prod-stock" class="input-ctrl" value="5" min="0" /></div>
              <div><label class="field-label">Sizes (comma-separated)</label><input type="text" name="sizes" id="php-prod-sizes" class="input-ctrl" value="XS, S, M, L, XL, Custom Stitched" /></div>
            </div>
            <div style="margin-bottom:12px;">
              <label class="field-label">Show in Store Sections:</label>
              <div style="display:flex;gap:14px;flex-wrap:wrap;font-size:12.5px;">
                <label><input type="checkbox" name="occasions[]" value="Bridal" class="php-occ-cb" /> Bridal</label>
                <label><input type="checkbox" name="occasions[]" value="Wedding" class="php-occ-cb" /> Wedding</label>
                <label><input type="checkbox" name="occasions[]" value="Festive" class="php-occ-cb" /> Festive</label>
                <label><input type="checkbox" name="occasions[]" value="Party" class="php-occ-cb" /> Party Wear</label>
                <label><input type="checkbox" name="occasions[]" value="Accessories" class="php-occ-cb" /> Accessories</label>
              </div>
            </div>
            <div class="form-grid">
              <div><label class="field-label">Fabric Details</label><input type="text" name="fabric" id="php-prod-fabric" class="input-ctrl" /></div>
              <div><label class="field-label">Embellishment Details</label><input type="text" name="embellishment_details" id="php-prod-emb" class="input-ctrl" /></div>
            </div>
            <div style="margin-bottom:12px;">
              <label class="field-label">Description</label>
              <textarea name="description" id="php-prod-desc" rows="4" class="input-ctrl"></textarea>
            </div>
            <div style="margin-bottom:14px;">
              <label class="field-label">Upload Images (Multiple Allowed)</label>
              <input type="file" name="images[]" multiple accept="image/*" />
            </div>
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;">
              <label style="font-size:12.5px;font-weight:600;"><input type="checkbox" name="is_published" id="php-prod-pub" value="1" checked /> Publish on live website</label>
              <button type="submit" class="btn btn-dark" style="padding:10px 22px;">SAVE PRODUCT</button>
            </div>
          </form>
        </div>

        <table>
          <thead>
            <tr>
              <th>Image</th>
              <th>Product</th>
              <th>Category / Occasions</th>
              <th>Price</th>
              <th>Stock</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            <?php foreach ($products as $p): $is_pub = !isset($p['is_published']) || $p['is_published'] === true; ?>
            <tr>
              <td><img src="/static/images/<?= htmlspecialchars($p['colors'][0]['image'] ?? 'emerald-gold-lehenga.jpg') ?>" style="width:50px;height:64px;object-fit:cover;border-radius:4px;border:1px solid #DDD;" /></td>
              <td><strong><?= htmlspecialchars($p['title'] ?? '') ?></strong><br /><small style="color:#6E6860;"><?= htmlspecialchars($p['colors'][0]['name'] ?? '') ?></small></td>
              <td><?= htmlspecialchars($p['category'] ?? '') ?><br /><small style="color:#6E6860;"><?= htmlspecialchars(implode(', ', $p['occasions'] ?? [$p['occasion'] ?? ''])) ?></small></td>
              <td><strong>Rs. <?= number_format(floatval($p['sale_price_pkr'] ?? 0)) ?></strong></td>
              <td><?= intval($p['colors'][0]['stock_count'] ?? 0) ?></td>
              <td><span class="badge <?= $is_pub ? 'badge-pub' : 'badge-draft' ?>"><?= $is_pub ? 'Published' : 'Unpublished' ?></span></td>
              <td>
                <div style="display:flex;gap:6px;flex-wrap:wrap;">
                  <button type="button" class="btn btn-dark" onclick='editProductPhp(<?= json_encode($p, JSON_HEX_APOS | JSON_HEX_QUOT) ?>)'>Edit</button>
                  <button type="button" class="btn" style="background:#1E40AF;color:#FFF;" onclick='openEditImagesPhp(<?= json_encode($p, JSON_HEX_APOS | JSON_HEX_QUOT) ?>)'>🖼️ Edit Product Images</button>
                  <form method="POST" style="display:inline;">
                    <input type="hidden" name="action" value="toggle_publish" />
                    <input type="hidden" name="product_id" value="<?= htmlspecialchars($p['id'] ?? '') ?>" />
                    <button type="submit" class="btn btn-gold"><?= $is_pub ? 'Unpublish' : 'Publish' ?></button>
                  </form>
                  <form method="POST" style="display:inline;" onsubmit="return confirm('Delete this product permanently?');">
                    <input type="hidden" name="action" value="delete_product" />
                    <input type="hidden" name="product_id" value="<?= htmlspecialchars($p['id'] ?? '') ?>" />
                    <button type="submit" class="btn btn-danger">Delete</button>
                  </form>
                </div>
              </td>
            </tr>
            <?php endforeach; ?>
          </tbody>
        </table>
      </div>
    </div>

    <!-- TAB 3: SECURITY -->
    <div id="tab-security" style="display: <?= $active_tab === 'security' ? 'block' : 'none' ?>;">
      <div class="card" style="max-width: 480px;">
        <h3 style="font-family: 'Cinzel', serif; font-size: 16px; margin-top: 0;">Change Admin Password</h3>
        <form method="POST" autocomplete="off">
          <input type="hidden" name="action" value="change_password" />
          <div style="margin-bottom: 10px;"><label class="field-label">Current Password</label><input type="password" name="current_password" required class="input-ctrl" /></div>
          <div style="margin-bottom: 10px;"><label class="field-label">New Password (min 8 chars)</label><input type="password" name="new_password" required minlength="8" class="input-ctrl" /></div>
          <div style="margin-bottom: 14px;"><label class="field-label">Confirm New Password</label><input type="password" name="confirm_password" required minlength="8" class="input-ctrl" /></div>
          <button type="submit" class="btn btn-gold">Update Password</button>
        </form>
      </div>
    </div>
  </div>

  <script>
    function showTab(name, btn) {
      document.getElementById('tab-orders').style.display = (name === 'orders') ? 'block' : 'none';
      document.getElementById('tab-products').style.display = (name === 'products') ? 'block' : 'none';
      document.getElementById('tab-security').style.display = (name === 'security') ? 'block' : 'none';
      document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
      if (btn) btn.classList.add('active');
    }
    function openAddProductPhp() {
      document.getElementById('php-form-title').textContent = 'Add New Product';
      document.getElementById('php-prod-id').value = '';
      document.getElementById('php-prod-title').value = '';
      document.getElementById('php-prod-subtitle').value = '';
      document.getElementById('php-prod-desc').value = '';
      document.getElementById('php-prod-base').value = '';
      document.getElementById('php-prod-sale').value = '';
      document.getElementById('php-prod-color').value = '';
      document.getElementById('php-prod-stock').value = '5';
      document.getElementById('php-prod-sizes').value = 'XS, S, M, L, XL, Custom Stitched';
      document.getElementById('php-prod-fabric').value = '';
      document.getElementById('php-prod-emb').value = '';
      document.getElementById('php-prod-pub').checked = true;
      document.querySelectorAll('.php-occ-cb').forEach(cb => cb.checked = (cb.value === 'Bridal'));
      document.getElementById('php-product-editor').style.display = 'block';
    }
    function editProductPhp(p) {
      document.getElementById('php-form-title').textContent = 'Edit Product: ' + p.title;
      document.getElementById('php-prod-id').value = p.id || '';
      document.getElementById('php-prod-title').value = p.title || '';
      document.getElementById('php-prod-subtitle').value = p.subtitle || '';
      document.getElementById('php-prod-desc').value = p.description || '';
      document.getElementById('php-prod-category').value = p.category || 'Bridal';
      document.getElementById('php-prod-base').value = p.base_price_pkr || '';
      document.getElementById('php-prod-sale').value = p.sale_price_pkr || '';
      const col = (p.colors && p.colors[0]) ? p.colors[0] : {};
      document.getElementById('php-prod-color').value = col.name || 'Original';
      document.getElementById('php-prod-hex').value = col.hex || '#093D37';
      document.getElementById('php-prod-stock').value = col.stock_count !== undefined ? col.stock_count : 5;
      document.getElementById('php-prod-sizes').value = (p.sizes || []).join(', ');
      document.getElementById('php-prod-fabric').value = p.fabric || '';
      document.getElementById('php-prod-emb').value = p.embellishment_details || '';
      document.getElementById('php-prod-pub').checked = p.is_published !== false;
      const occs = (p.occasions && p.occasions.length) ? p.occasions : [p.occasion || ''];
      document.querySelectorAll('.php-occ-cb').forEach(cb => cb.checked = occs.map(x => x.toLowerCase()).includes(cb.value.toLowerCase()));
      document.getElementById('php-product-editor').style.display = 'block';
      document.getElementById('php-product-editor').scrollIntoView({ behavior: 'smooth' });
    }
    function viewReceiptPhp(orderNum, receiptName) {
      const m = document.getElementById('php-receipt-modal');
      const img = document.getElementById('php-rv-img');
      const pdf = document.getElementById('php-rv-pdf');
      const dl = document.getElementById('php-rv-dl');
      const url = '/admin/receipt.php?order=' + encodeURIComponent(orderNum);
      document.getElementById('php-rv-title').textContent = 'Payment Receipt — ' + orderNum;
      dl.href = url;
      if ((receiptName || '').toLowerCase().endsWith('.pdf')) {
        img.style.display = 'none';
        pdf.src = url;
        pdf.style.display = 'block';
      } else {
        pdf.style.display = 'none';
        img.src = url;
        img.style.display = 'block';
      }
      m.style.display = 'flex';
    }

    function openEditImagesPhp(p) {
      const m = document.getElementById('php-images-modal');
      document.getElementById('php-im-title').textContent = 'Edit Product Images — ' + (p.title || '');
      document.getElementById('php-im-add-pid').value = p.id || '';
      const grid = document.getElementById('php-im-grid');
      let gal = (p.gallery_images && p.gallery_images.length) ? p.gallery_images : [];
      if (!gal.length && p.colors && p.colors[0]) gal = [{ image: p.colors[0].image }];

      grid.innerHTML = gal.map((g, idx) => `
        <div style="border:1.5px solid ${idx===0?'#BFA15F':'#E5E7EB'};border-radius:8px;padding:10px;background:${idx===0?'#FFFDF7':'#FFF'};display:flex;flex-direction:column;gap:8px;">
          <div style="position:relative;">
            <img src="/static/images/${g.image}" style="width:100%;height:165px;object-fit:cover;border-radius:6px;border:1px solid #EEE;" />
            ${idx===0 ? '<span style="position:absolute;top:6px;left:6px;background:#0E0D0D;color:#BFA15F;font-size:10px;font-weight:700;padding:3px 8px;border-radius:4px;">★ MAIN IMAGE</span>' : ''}
          </div>
          <div style="display:flex;gap:4px;flex-wrap:wrap;">
            ${idx > 0 ? `<form method="POST" style="flex:1;display:inline;"><input type="hidden" name="action" value="img_set_main"/><input type="hidden" name="product_id" value="${p.id}"/><input type="hidden" name="img_index" value="${idx}"/><button type="submit" class="btn btn-gold" style="width:100%;padding:5px;font-size:10.5px;">Set as Main</button></form>` : ''}
            ${idx > 0 ? `<form method="POST" style="display:inline;"><input type="hidden" name="action" value="img_move"/><input type="hidden" name="product_id" value="${p.id}"/><input type="hidden" name="img_index" value="${idx}"/><input type="hidden" name="to_index" value="${idx-1}"/><button type="submit" class="btn" style="padding:5px 8px;background:#E5E7EB;">←</button></form>` : ''}
            ${idx < gal.length - 1 ? `<form method="POST" style="display:inline;"><input type="hidden" name="action" value="img_move"/><input type="hidden" name="product_id" value="${p.id}"/><input type="hidden" name="img_index" value="${idx}"/><input type="hidden" name="to_index" value="${idx+1}"/><button type="submit" class="btn" style="padding:5px 8px;background:#E5E7EB;">→</button></form>` : ''}
          </div>
          <div style="display:flex;gap:4px;align-items:center;">
            <form method="POST" enctype="multipart/form-data" style="flex:1;">
              <input type="hidden" name="action" value="img_replace"/>
              <input type="hidden" name="product_id" value="${p.id}"/>
              <input type="hidden" name="img_index" value="${idx}"/>
              <label class="btn btn-dark" style="width:100%;text-align:center;padding:5px;font-size:10.5px;">Replace <input type="file" name="image" accept="image/*" style="display:none;" onchange="this.form.submit()" /></label>
            </form>
            ${gal.length > 1 ? `<form method="POST" style="display:inline;" onsubmit="return confirm('Delete this image?');"><input type="hidden" name="action" value="img_delete"/><input type="hidden" name="product_id" value="${p.id}"/><input type="hidden" name="img_index" value="${idx}"/><button type="submit" class="btn btn-danger" style="padding:5px 8px;font-size:10.5px;">Delete</button></form>` : ''}
          </div>
        </div>
      `).join('');
      m.style.display = 'flex';
    }
  </script>
  <div id="php-images-modal" style="display:none;position:fixed;inset:0;background:rgba(0,0,0,0.75);z-index:99999;align-items:center;justify-content:center;padding:16px;">
    <div style="background:#FAF8F5;border:1.5px solid #BFA15F;border-radius:10px;max-width:860px;width:100%;padding:22px;max-height:90vh;overflow:auto;">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;border-bottom:1px solid #E8E2D9;padding-bottom:10px;">
        <h3 id="php-im-title" style="font-family:'Cinzel',serif;margin:0;">Edit Product Images</h3>
        <button type="button" onclick="document.getElementById('php-images-modal').style.display='none'" style="background:none;border:none;font-size:24px;cursor:pointer;">&times;</button>
      </div>
      <form method="POST" enctype="multipart/form-data" style="background:#FFF;border:1px solid #DDD6CA;border-radius:8px;padding:14px;margin-bottom:16px;display:flex;gap:12px;align-items:center;flex-wrap:wrap;">
        <input type="hidden" name="action" value="img_add" />
        <input type="hidden" name="product_id" id="php-im-add-pid" value="" />
        <div style="flex:1;min-width:220px;">
          <label class="field-label">➕ Add Additional Images (Multiple Allowed)</label>
          <input type="file" name="images[]" multiple accept="image/*" required />
        </div>
        <button type="submit" class="btn btn-dark" style="padding:9px 18px;">UPLOAD &amp; ADD IMAGES</button>
      </form>
      <div id="php-im-grid" style="display:grid;grid-template-columns:repeat(auto-fill, minmax(175px, 1fr));gap:14px;"></div>
    </div>
  </div>
  <div id="php-receipt-modal" style="display:none;position:fixed;inset:0;background:rgba(0,0,0,0.75);z-index:99999;align-items:center;justify-content:center;padding:16px;">
    <div style="background:#FFF;border-radius:10px;max-width:680px;width:100%;padding:20px;max-height:90vh;overflow:auto;">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;border-bottom:1px solid #EEE;padding-bottom:8px;">
        <h3 id="php-rv-title" style="font-family:'Cinzel',serif;margin:0;">Payment Receipt</h3>
        <button type="button" onclick="document.getElementById('php-receipt-modal').style.display='none'" style="background:none;border:none;font-size:22px;cursor:pointer;">&times;</button>
      </div>
      <div style="text-align:center;">
        <img id="php-rv-img" src="" style="display:none;max-width:100%;max-height:65vh;margin:0 auto;border:1px solid #DDD;" />
        <iframe id="php-rv-pdf" src="" style="display:none;width:100%;height:65vh;border:1px solid #DDD;"></iframe>
      </div>
      <div style="text-align:right;margin-top:12px;"><a id="php-rv-dl" href="#" target="_blank" class="btn btn-dark">Open Full Size</a></div>
    </div>
  </div>
</body>
</html>
