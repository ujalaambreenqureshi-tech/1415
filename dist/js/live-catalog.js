/* Automatic Live Catalog Sync for GoogieHost (Static + PHP API) */
(function () {
  function escHtml(str) {
    return String(str || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function formatPkr(val) {
    return 'Rs. ' + Number(val || 0).toLocaleString('en-US');
  }

  function buildProductCard(p) {
    const col = (p.colors && p.colors[0]) ? p.colors[0] : { name: 'Original', hex: '#0E0D0D', image: 'emerald-gold-lehenga.jpg', variant_id: 'v1' };
    const size0 = (p.sizes && p.sizes[0]) ? p.sizes[0] : 'M';
    const occs = (p.occasions && p.occasions.length) ? p.occasions : [p.occasion || ''];
    const catTags = [p.category || '', ...occs, p.is_bridal ? 'bridal' : ''].join(' ').toLowerCase();

    let badgeHtml = '';
    if (p.is_bestseller) badgeHtml = '<span class="product-badge">Bestseller</span>';
    else if (p.is_new) badgeHtml = '<span class="product-badge">New Arrival</span>';

    const swatchesHtml = (p.colors || []).map((c, idx) =>
      `<div class="color-swatch-dot ${idx === 0 ? 'active' : ''}" style="background-color: ${escHtml(c.hex)};" data-color-name="${escHtml(c.name)}" data-image="${escHtml(c.image)}" data-variant-id="${escHtml(c.variant_id || '')}" title="${escHtml(c.name)}"></div>`
    ).join('');

    const payloadJson = JSON.stringify({
      slug: p.slug,
      title: p.title,
      price: p.sale_price_pkr,
      image: col.image,
      color: col.name,
      size: size0,
      qty: 1
    }).replace(/'/g, '&#39;');

    const basePriceHtml = (p.base_price_pkr > p.sale_price_pkr)
      ? `<span class="base-price" data-price-pkr="${p.base_price_pkr}">${formatPkr(p.base_price_pkr)}</span>`
      : '';

    return `
      <div class="product-card" data-category="${escHtml(catTags)}">
        ${badgeHtml}
        <button class="wishlist-toggle" data-wishlist-slug="${escHtml(p.slug)}" onclick="toggleWishlist('${escHtml(p.slug)}', '${escHtml(p.title)}')" title="Save to Wishlist">♡</button>
        <a href="/product/${escHtml(p.slug)}" class="product-img-wrap">
          <img src="/static/images/${escHtml(col.image)}" alt="${escHtml(p.title)}" id="card-img-${escHtml(p.id)}" />
        </a>
        <div class="product-details">
          <a href="/product/${escHtml(p.slug)}"><h4 class="product-title">${escHtml(p.title)}</h4></a>
          <p class="product-subtitle">${escHtml(p.subtitle)}</p>
          <div class="color-swatches">${swatchesHtml}</div>
          <div class="product-price-row">
            <span class="sale-price" data-price-pkr="${p.sale_price_pkr}">${formatPkr(p.sale_price_pkr)}</span>
            ${basePriceHtml}
          </div>
          <div class="product-card-actions">
            <button class="btn-card-action btn-add-bag" onclick='addToCart(${payloadJson})'>ADD TO BAG</button>
            <button class="btn-card-action btn-buy-now" onclick='buyNow(${payloadJson})'>BUY NOW</button>
          </div>
        </div>
      </div>`;
  }

  function filterForCurrentPage(products) {
    const path = window.location.pathname.toLowerCase();
    const params = new URLSearchParams(window.location.search);
    const occ = (params.get('occasion') || '').toLowerCase();
    const cat = (params.get('category') || '').toLowerCase();

    let targetOcc = occ;
    let targetCat = cat;
    if (path.includes('/bridal')) targetOcc = 'bridal';
    else if (path.includes('/wedding')) targetOcc = 'wedding';
    else if (path.includes('/festive')) targetOcc = 'festive';
    else if (path.includes('/party')) targetOcc = 'party';
    else if (path.includes('/accessories')) targetCat = 'accessories';

    return products.filter(p => {
      const pOccs = (p.occasions && p.occasions.length ? p.occasions : [p.occasion || '']).map(x => x.toLowerCase());
      const pCat = (p.category || '').toLowerCase();
      if (targetCat) {
        if (targetCat === 'party' || targetCat === 'party wear') {
          return pCat.includes('party') || pOccs.includes('party');
        }
        return pCat === targetCat || pOccs.includes(targetCat);
      }
      if (targetOcc) {
        if (targetOcc === 'bridal') return p.is_bridal || pOccs.includes('bridal') || pCat === 'bridal';
        if (targetOcc === 'party') return pCat.includes('party') || pOccs.includes('party');
        return pOccs.includes(targetOcc);
      }
      return true;
    });
  }

  document.addEventListener('DOMContentLoaded', async function () {
    const homeGrid = document.getElementById('homepage-products-grid');
    const shopGrid = document.querySelector('.shop-layout-grid .products-grid');
    if (!homeGrid && !shopGrid) return;

    try {
      const resp = await fetch('/api/products', { cache: 'no-store' });
      const ct = resp.headers.get('content-type') || '';
      if (!resp.ok || !ct.includes('application/json')) return;
      const data = await resp.json();
      if (!data || !Array.isArray(data.products)) return;

      if (homeGrid) {
        const featured = data.products.filter(p => p.is_featured !== false);
        homeGrid.innerHTML = featured.map(buildProductCard).join('');
      }
      if (shopGrid) {
        const filtered = filterForCurrentPage(data.products);
        if (filtered.length === 0) {
          shopGrid.innerHTML = '<div style="grid-column: 1 / -1; text-align: center; padding: 60px 20px; background: #FAF8F5; border: 1px solid #E8E2D9; border-radius: 8px;"><h3 style="font-family: var(--font-serif); font-size: 22px; color: #0E0D0D; margin-bottom: 10px;">Coming Soon</h3><p style="font-size: 13.5px; color: #6E6860; margin-bottom: 20px;">Handcrafted pieces for this collection are being curated.</p><a href="/shop" class="btn-primary">VIEW ALL COLLECTIONS →</a></div>';
        } else {
          shopGrid.innerHTML = filtered.map(buildProductCard).join('');
        }
      }
    } catch (e) {
      // Keep server-rendered HTML intact if offline
    }
  });
})();

