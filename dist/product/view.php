<?php
$slug = trim($_GET['slug'] ?? '');
$products_file = dirname(__DIR__) . '/admin/data/products.json';
$all = file_exists($products_file) ? (json_decode(@file_get_contents($products_file), true) ?: []) : [];

$product = null;
foreach ($all as $p) {
    if (($p['slug'] ?? '') === $slug && (!isset($p['is_published']) || $p['is_published'] === true)) {
        $product = $p;
        break;
    }
}

if (!$product) {
    header('Location: /shop');
    exit;
}

$shop_shell = @file_get_contents(dirname(__DIR__) . '/shop.html');
$head_part = '';
$foot_part = '';
if ($shop_shell && strpos($shop_shell, '<main>') !== false && strpos($shop_shell, '</main>') !== false) {
    $parts1 = explode('<main>', $shop_shell, 2);
    $head_part = preg_replace('/<title>.*?<\/title>/s', '<title>' . htmlspecialchars($product['title']) . ' | Jumma Couture by Noman</title>', $parts1[0]);
    $parts2 = explode('</main>', $parts1[1], 2);
    $foot_part = $parts2[1];
}

$main_img = $product['colors'][0]['image'] ?? 'emerald-gold-lehenga.jpg';
$base_pkr = floatval($product['base_price_pkr'] ?? 0);
$sale_pkr = floatval($product['sale_price_pkr'] ?? 0);
$save_pct = ($base_pkr > $sale_pkr && $base_pkr > 0) ? round((($base_pkr - $sale_pkr) / $base_pkr) * 100) : 0;
$col_name = $product['colors'][0]['name'] ?? 'Original';
$stock_count = intval($product['colors'][0]['stock_count'] ?? 5);
$sizes = $product['sizes'] ?? ['XS', 'S', 'M', 'L', 'XL'];
$gallery = $product['gallery_images'] ?? [];

echo $head_part . '<main>';
?>
<div class="pdp-container">
  <div class="pdp-gallery">
    <div class="pdp-main-img-box">
      <img id="pdp-main-image" src="/static/images/<?= htmlspecialchars($main_img) ?>" alt="<?= htmlspecialchars($product['title']) ?>" />
    </div>
    <?php if (!empty($gallery)): ?>
    <div class="pdp-gallery-strip" style="margin-top: 6px;">
      <div style="font-size: 11px; letter-spacing: 1.5px; text-transform: uppercase; color: #CBB279; font-weight: 700; margin-bottom: 8px;">
        ✦ Click Angles to Inspect Handcrafted Details ✦
      </div>
      <div class="pdp-thumbnails pdp-gallery-thumbnails">
        <?php foreach ($gallery as $idx => $gal): ?>
        <div class="pdp-thumb <?= $idx === 0 ? 'active' : '' ?>" onclick="selectGalleryImage('<?= htmlspecialchars($gal['image']) ?>', this)" title="<?= htmlspecialchars($gal['title'] ?? '') ?>">
          <img src="/static/images/<?= htmlspecialchars($gal['image']) ?>" alt="<?= htmlspecialchars($gal['title'] ?? '') ?>" />
          <span class="pdp-thumb-title"><?= htmlspecialchars($gal['title'] ?? '') ?></span>
        </div>
        <?php endforeach; ?>
      </div>
    </div>
    <?php endif; ?>
  </div>

  <div class="pdp-info">
    <span class="pdp-badge"><?= htmlspecialchars($product['category'] ?? '') ?> — <?= htmlspecialchars($product['occasion'] ?? '') ?></span>
    <h2 class="pdp-title"><?= htmlspecialchars($product['title']) ?></h2>
    <p style="font-size: 14px; color: var(--color-text-muted); font-weight: 500;"><?= htmlspecialchars($product['subtitle'] ?? '') ?></p>

    <div class="pdp-price-wrap">
      <span class="pdp-sale-price" id="pdp-price-display" data-price-pkr="<?= $sale_pkr ?>">Rs. <?= number_format($sale_pkr) ?></span>
      <?php if ($base_pkr > $sale_pkr): ?>
      <span class="pdp-base-price" data-price-pkr="<?= $base_pkr ?>">Rs. <?= number_format($base_pkr) ?></span>
      <span style="background: #E8F5E9; color: #2E7D32; font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 4px;">SAVE <?= $save_pct ?>%</span>
      <?php endif; ?>
    </div>

    <div class="pdp-description-box" style="font-size: 14px; color: var(--color-text-dark); line-height: 1.8;">
      <?php foreach (explode("\n\n", $product['description'] ?? '') as $para): ?>
      <p style="margin-bottom: 10px;"><?= nl2br(htmlspecialchars($para)) ?></p>
      <?php endforeach; ?>
    </div>

    <?php if (!empty($product['fabric']) || !empty($product['embellishment_details'])): ?>
    <div class="luxury-details-card" style="background: #FAF8F5; border: 1px solid rgba(203, 178, 121, 0.45); border-radius: var(--radius-sm); padding: 18px 20px; margin: 4px 0 14px;">
      <?php if (!empty($product['fabric'])): ?>
      <div style="margin-bottom: 10px; font-size: 13px;"><strong>Fabric:</strong> <?= htmlspecialchars($product['fabric']) ?></div>
      <?php endif; ?>
      <?php if (!empty($product['embellishment_details'])): ?>
      <div style="font-size: 13px; line-height: 1.6;"><strong>Embellishment:</strong> <?= htmlspecialchars($product['embellishment_details']) ?></div>
      <?php endif; ?>
    </div>
    <?php endif; ?>

    <div class="pdp-swatches-block">
      <h4>
        <span>Select Color: <strong id="pdp-selected-color-name" style="color: var(--color-burgundy);"><?= htmlspecialchars($col_name) ?></strong></span>
        <span style="font-size: 11px; color: #2E7D32;">● <?= $stock_count > 0 ? "In Stock ($stock_count units)" : 'Out of Stock' ?></span>
      </h4>
      <div class="pdp-swatches">
        <?php foreach (($product['colors'] ?? []) as $idx => $color): ?>
        <div class="pdp-swatch-item <?= $idx === 0 ? 'active' : '' ?>" style="background-color: <?= htmlspecialchars($color['hex'] ?? '#0E0D0D') ?>;" onclick="selectVariantColor('<?= htmlspecialchars($color['name']) ?>', '<?= htmlspecialchars($color['image']) ?>', '<?= htmlspecialchars($color['variant_id'] ?? '') ?>', this)"></div>
        <?php endforeach; ?>
      </div>
    </div>

    <div class="pdp-sizes-block" style="margin-top: 12px;">
      <h4>Select Size:</h4>
      <div class="pdp-sizes-row" style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px;">
        <?php foreach ($sizes as $idx => $sz): ?>
        <button type="button" class="size-pill <?= $idx === 0 ? 'active' : '' ?>" onclick="selectSize('<?= htmlspecialchars($sz) ?>', this)"><?= htmlspecialchars($sz) ?></button>
        <?php endforeach; ?>
      </div>
    </div>

    <div class="pdp-actions" style="display:flex;gap:12px;margin-top:24px;flex-wrap:wrap;">
      <button type="button" class="btn-primary" style="flex:1;min-width:160px;" onclick='addToCart({slug: <?= json_encode($product['slug']) ?>, title: <?= json_encode($product['title']) ?>, price: <?= $sale_pkr ?>, image: <?= json_encode($main_img) ?>, color: <?= json_encode($col_name) ?>, size: window.selectedPdpSize || <?= json_encode($sizes[0]) ?>, qty: 1})'>ADD TO BAG</button>
      <button type="button" class="btn-primary" style="flex:1;min-width:160px;background:#BFA15F;color:#0E0D0D;border-color:#BFA15F;" onclick='buyNow({slug: <?= json_encode($product['slug']) ?>, title: <?= json_encode($product['title']) ?>, price: <?= $sale_pkr ?>, image: <?= json_encode($main_img) ?>, color: <?= json_encode($col_name) ?>, size: window.selectedPdpSize || <?= json_encode($sizes[0]) ?>, qty: 1})'>BUY NOW</button>
    </div>
  </div>
</div>
<script>
window.selectedPdpSize = <?= json_encode($sizes[0]) ?>;
function selectGalleryImage(img, el) {
  const m = document.getElementById('pdp-main-image');
  if (m) m.src = '/static/images/' + img;
  document.querySelectorAll('.pdp-thumb').forEach(t => t.classList.remove('active'));
  if (el) el.classList.add('active');
}
function selectSize(sz, el) {
  window.selectedPdpSize = sz;
  document.querySelectorAll('.size-pill').forEach(b => b.classList.remove('active'));
  if (el) el.classList.add('active');
}
</script>
<?php echo '</main>' . $foot_part; ?>

