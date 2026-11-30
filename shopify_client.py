"""
Shopify Integration Client for Jumma Couture by Noman Store
Provides official Storefront API (GraphQL) and Admin API (REST/GraphQL) support.
Includes robust fallback offline catalog for development/staging mode.
"""
import os
import json
import logging
import requests
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("ShopifyClient")
logging.basicConfig(level=logging.INFO)

# Shopify Store Credentials from Environment
SHOPIFY_STORE_DOMAIN = os.getenv("SHOPIFY_STORE_DOMAIN", "").strip()
SHOPIFY_STOREFRONT_ACCESS_TOKEN = os.getenv("SHOPIFY_STOREFRONT_ACCESS_TOKEN", "").strip()
SHOPIFY_ADMIN_API_ACCESS_TOKEN = os.getenv("SHOPIFY_ADMIN_API_ACCESS_TOKEN", "").strip()
SHOPIFY_API_VERSION = os.getenv("SHOPIFY_API_VERSION", "2024-01").strip()

# Fallback Ethnic Luxury Catalog matching uploaded design & requirements
DEFAULT_CATALOG = [
    {
        "id": "prod_001",
        "slug": "zari-embroidered-lehenga",
        "title": "Luxury Deep Teal Lehenga – Handcrafted Bridal Elegance",
        "subtitle": "Handcrafted Bridal Masterpiece in Rich Deep Teal Sheesha Silk",
        "description": "An exquisite masterpiece in rich Deep Teal, this luxurious three-piece ensemble beautifully blends traditional craftsmanship with timeless elegance. Designed for women who appreciate intricate detailing and regal sophistication.\n\nA statement of exceptional artistry and luxury, this ensemble is perfect for weddings, bridal celebrations, receptions, and grand festive occasions. Experience the beauty of handcrafted luxury, where every detail tells a story of elegance.",
        "category": "Lehengas",
        "occasion": "Bridal",
        "collection": "Bridal Couture",
        "is_bridal": True,
        "base_price_pkr": 230000,
        "base_price_usd": 825,
        "sale_price_pkr": 184000,
        "sale_price_usd": 660,
        "sku": "HRT-BRL-001",
        "rating": 5.0,
        "review_count": 89,
        "fabric": "Kurti: Premium Sheesha Silk | Lehenga: Luxurious Sheesha Silk | Dupatta: Medium Silk / China Silk",
        "care": "Professional Dry Clean Only. Preserve in Jumma Couture bespoke muslin garment bag.",
        "fabric_details": [
            {"label": "Kurti", "value": "Premium Sheesha Silk"},
            {"label": "Lehenga", "value": "Luxurious Sheesha Silk"},
            {"label": "Dupatta", "value": "Medium Silk / China Silk"}
        ],
        "embellishment_details": "Adorned with exquisite handmade Kora Dabka work, Japanese Cut Dana, delicate Resham embroidery, shimmering sequins, elegant star embellishments, and sparkling crystals. Every detail is meticulously crafted to create a luxurious and graceful finish.",
        "specifications": [
            "180-inch grand flare",
            "12 beautifully structured panels",
            "Intricate front and back embroidery",
            "Elaborately embellished borders and hemline"
        ],
        "gallery_images": [
            {
                "id": "gal_1",
                "title": "Bridal Model Silhouette",
                "caption": "Full model drape with embroidered dupatta",
                "image": "emerald-gold-lehenga.jpg"
            },
            {
                "id": "gal_2",
                "title": "Kurti & Dabka Details",
                "caption": "Premium Sheesha Silk with Kora Dabka, Cut Dana & crystals",
                "image": "teal-lehenga-blouse.jpg"
            },
            {
                "id": "gal_3",
                "title": "180-Inch Flare & Borders",
                "caption": "12 structured panels with grand embroidered hemline",
                "image": "teal-lehenga-flare.jpg"
            },
            {
                "id": "gal_4",
                "title": "Full Ensemble Studio View",
                "caption": "Complete 3-piece handcrafted bridal ensemble",
                "image": "teal-lehenga-full.jpg"
            }
        ],
        "colors": [
            {
                "name": "Emerald Green",
                "hex": "#093D37",
                "image": "emerald-gold-lehenga.jpg",
                "in_stock": True,
                "stock_count": 9,
                "variant_id": "var_lhg_teal"
            }
        ],
        "sizes": ["XS", "S", "M", "L", "XL", "Custom Stitched"],
        "is_featured": True,
        "is_bestseller": True,
        "is_new": True
    },
    {
        "id": "prod_008",
        "slug": "luxury-emerald-green-moos-embellished-silk-ensemble",
        "title": "Luxury Emerald Green – Moos Embellished Silk Ensemble",
        "subtitle": "Exquisite Emerald Green 3-Piece Ensemble with Delicate All-Over Moos Work",
        "description": "Discover effortless elegance with this exquisite emerald green three-piece ensemble, thoughtfully designed to combine contemporary sophistication with luxurious traditional craftsmanship.\n\nFeaturing a graceful silhouette and delicate all-over Moos embellishment, this outfit offers a refined look with a beautiful touch of shimmer and elegance.\n\nThe subtle sparkle of the embellishments against the rich emerald green shade creates an elegant and sophisticated appearance.\n\nStyle: Luxury Contemporary Formal & Festive Wear\nPerfect for festive celebrations, intimate weddings, evening gatherings and special occasions.\nMinimal in silhouette, luxurious in detail — elegance that speaks for itself.",
        "category": "Party Wear",
        "occasion": "Party",
        "collection": "Party & Festive Luxury",
        "is_bridal": False,
        "base_price_pkr": 43000,
        "base_price_usd": 155,
        "sale_price_pkr": 34400,
        "sale_price_usd": 124,
        "sku": "JUM-PRT-001",
        "rating": 5.0,
        "review_count": 42,
        "fabric": "Shirt: Premium Sheesha Silk | Trouser: Premium Sheesha Silk | Dupatta: Elegant Medium Silk",
        "care": "Professional Dry Clean Only. Preserve in Jumma Couture luxury garment bag.",
        "fabric_details": [
            {"label": "Shirt", "value": "Premium Sheesha Silk"},
            {"label": "Trouser", "value": "Premium Sheesha Silk"},
            {"label": "Dupatta", "value": "Elegant Medium Silk"}
        ],
        "embellishment_details": "Intricate all-over Moos (M-U-S) embellishment, beautifully embellished neckline and front detailing, delicate Moos work distributed evenly across the shirt, and refined embellishment on sleeves for a coordinated finish.",
        "specifications": [
            "Graceful modern silhouette with delicate Moos (M-U-S) craftsmanship",
            "Intricate all-over Moos hand detailing",
            "Beautifully embellished neckline and front panel",
            "Refined embellishment on sleeves for a coordinated finish",
            "Complete 3-piece luxury ensemble (Shirt, Trouser, Dupatta)"
        ],
        "gallery_images": [
            {
                "id": "gal_eg_1",
                "title": "Shirt Front",
                "caption": "Front view with delicate all-over Moos embellishment & embellished neckline",
                "image": "emerald-silk-front.jpg"
            },
            {
                "id": "gal_eg_2",
                "title": "Shirt Back",
                "caption": "Graceful back with evenly distributed Moos handwork",
                "image": "emerald-silk-back.jpg"
            },
            {
                "id": "gal_eg_3",
                "title": "Dupatta",
                "caption": "Elegant Medium Silk dupatta with subtle shimmer accents",
                "image": "emerald-silk-dupatta.jpg"
            },
            {
                "id": "gal_eg_4",
                "title": "Trouser",
                "caption": "Premium Sheesha Silk tailored trouser",
                "image": "emerald-silk-trouser.jpg"
            },
            {
                "id": "gal_eg_5",
                "title": "Complete on Model",
                "caption": "Complete 3-piece luxury ensemble styled on model",
                "image": "emerald-silk-model.jpg"
            },
            {
                "id": "gal_eg_6",
                "title": "Side Drape Detail",
                "caption": "Close-up perspective of fabric drape and sleeve finish",
                "image": "emerald-silk-side.jpg"
            }
        ],
        "colors": [
            {
                "name": "Emerald Green",
                "hex": "#1B4D3E",
                "image": "emerald-silk-front.jpg",
                "in_stock": True,
                "stock_count": 8,
                "variant_id": "var_emr_green"
            }
        ],
        "sizes": ["XS", "S", "M", "L", "XL", "Custom Stitched"],
        "is_featured": True,
        "is_bestseller": True,
        "is_new": True
    },
    {
        "id": "prod_009",
        "slug": "midnight-black-antique-gold-luxury-ensemble",
        "title": "Midnight Black – Antique Gold Luxury Hand-Embellished Ensemble",
        "subtitle": "Regal Midnight Black Ensemble Adorned with Elaborate Antique & Golden Hand Embellishments",
        "description": "An exquisite statement of timeless elegance, this luxurious midnight black ensemble is adorned with elaborate antique and golden hand embellishments. Designed to reflect regal sophistication, the outfit showcases exceptional craftsmanship with intricate detailing and a captivating touch of sparkle.\n\nDesign & Embellishment Details:\nBeautifully embellished with a rich combination of traditional handwork and premium decorative elements:\n- Intricate traditional Dabka handwork\n- Antique and golden Japanese Cut Dana\n- Exquisite stone embellishments\n- Kholi-style decorative stone accents\n- Premium jewellery-inspired embellishment material\n- Delicate star sequins for a radiant finish\n- Fine shimmering and sparkling detailing\n- Intricate golden embroidery along the neckline, front panels, sleeves and hemline\n\nSignature Design Features:\nThe beautifully embellished neckline, statement central front panel and delicate vertical detailing create an elongated, graceful silhouette. Richly decorated sleeve borders and hemline complete the design with a luxurious finish.\n\nColour: Midnight Black with Antique & Golden Embellishments\nStyle: Luxury Designer Formal & Festive Wear\nPerfect for weddings, receptions, evening celebrations and exclusive festive occasions.\nAn extraordinary blend of traditional hand craftsmanship and contemporary luxury, created to make an unforgettable impression.",
        "category": "Party Wear",
        "occasion": "Party",
        "collection": "Party & Festive Luxury",
        "is_bridal": False,
        "base_price_pkr": 55000,
        "base_price_usd": 198,
        "sale_price_pkr": 44000,
        "sale_price_usd": 158,
        "sku": "JUM-PRT-002",
        "rating": 5.0,
        "review_count": 58,
        "fabric": "Shirt & Trouser: Premium Luxury Silk | Dupatta: Medium Silk with Gold Zari Accents",
        "care": "Professional Dry Clean Only. Preserve in Jumma Couture luxury garment bag.",
        "fabric_details": [
            {"label": "Shirt", "value": "Premium Midnight Black Silk"},
            {"label": "Trouser / Shalwar", "value": "Premium Silk with Hand-Embellished Cuffs"},
            {"label": "Dupatta", "value": "Medium Silk with Gold Zari Border"}
        ],
        "embellishment_details": "Intricate traditional Dabka handwork, Antique & golden Japanese Cut Dana, Exquisite stone embellishments, Kholi-style decorative stone accents, Premium jewellery-inspired embellishment material, Delicate star sequins, and fine shimmering detailing.",
        "specifications": [
            "Statement central front panel with delicate vertical detailing",
            "Intricate golden embroidery along neckline, front panels, sleeves, and hemline",
            "Richly decorated sleeve borders and hemline finish",
            "Hand-embellished cuff motifs on shalwar / trouser",
            "Complete 3-piece luxury ensemble (Shirt, Shalwar, Dupatta)"
        ],
        "gallery_images": [
            {
                "id": "gal_mb_1",
                "title": "Shirt Front",
                "caption": "Front view with elaborate antique gold Dabka, Cut Dana & neckline detailing",
                "image": "midnight-black-front.jpg"
            },
            {
                "id": "gal_mb_2",
                "title": "Shirt Back",
                "caption": "Back view with golden embroidery motifs along neckline and hem",
                "image": "midnight-black-back.jpg"
            },
            {
                "id": "gal_mb_3",
                "title": "Dupatta",
                "caption": "Medium Silk dupatta with gold zari accents on hanger",
                "image": "midnight-black-dupatta.jpg"
            },
            {
                "id": "gal_mb_4",
                "title": "Trouser / Shalwar",
                "caption": "Midnight Black silk shalwar with hand-embellished cuff motifs",
                "image": "midnight-black-trouser.jpg"
            },
            {
                "id": "gal_mb_5",
                "title": "Complete on Model",
                "caption": "Full ensemble styled on model with graceful dupatta drape",
                "image": "midnight-black-model.jpg"
            },
            {
                "id": "gal_mb_6",
                "title": "Side Drape Detail",
                "caption": "Studio perspective highlighting embroidered sleeve borders and silhouette",
                "image": "midnight-black-side.jpg"
            }
        ],
        "colors": [
            {
                "name": "Midnight Black",
                "hex": "#0D0D0D",
                "image": "midnight-black-front.jpg",
                "in_stock": True,
                "stock_count": 6,
                "variant_id": "var_mid_black"
            }
        ],
        "sizes": ["XS", "S", "M", "L", "XL", "Custom Stitched"],
        "is_featured": True,
        "is_bestseller": True,
        "is_new": True
    },
    {
        "id": "prod_010",
        "slug": "royal-fuchsia-sheesha-silk-ensemble",
        "title": "Royal Fuchsia – Luxury Handcrafted Sheesha Silk Ensemble",
        "subtitle": "Luxury Festive Sheesha Silk Shirt, 160-Inch Flare Palazzo & Pure Silk Churi Dupatta",
        "description": "A breathtaking expression of traditional elegance, this exquisite royal fuchsia ensemble is designed with intricate handcrafted embellishments and vibrant multicolour detailing. Featuring luxurious golden artistry and a distinctive overlapping neckline, this outfit beautifully celebrates heritage craftsmanship.\n\nA statement of exceptional craftsmanship, vibrant colours and timeless elegance, created for unforgettable celebrations. Tradition reimagined through luxurious details and exquisite handcrafted artistry.",
        "category": "Festive",
        "occasion": "Festive",
        "collection": "Festive Celebrations",
        "is_bridal": False,
        "base_price_pkr": 64000,
        "base_price_usd": 230,
        "sale_price_pkr": 64000,
        "sale_price_usd": 230,
        "sku": "HRT-FST-010",
        "rating": 5.0,
        "review_count": 24,
        "fabric": "Shirt: Premium Sheesha Silk | Palazzo: Sheesha Silk | Dupatta: Pure Silk Churi Dupatta",
        "care": "Professional Dry Clean Only. Store in Jumma Couture garment bag.",
        "fabric_details": [
            {"label": "Shirt", "value": "Premium Sheesha Silk"},
            {"label": "Palazzo", "value": "Sheesha Silk (80-inch flare per leg, 160-inch total flare)"},
            {"label": "Dupatta", "value": "Pure Silk Churi Dupatta"}
        ],
        "embellishment_details": "Traditional Dabka handwork, intricate Pearl embellishments, fine crystal detailing, delicate sequin work, multicolour floral embroidery in fuchsia, orange and mustard tones, intricate golden Dabka cords, decorative tassels on sleeves and front, and elaborate golden embroidery on neckline and sleeve borders.",
        "specifications": [
            "Wide-flare Sheesha Silk Palazzo (80-inch flare per leg / 160-inch total combined flare)",
            "Distinctive overlapping neckline with golden embroidery",
            "Matching intricate Dabka embellishment on back",
            "Decorative tassels on sleeves and front",
            "Colour: Royal Fuchsia with Multicolour & Golden Embellishments"
        ],
        "gallery_images": [
            {
                "id": "gal_rf_1",
                "title": "Model View",
                "caption": "Complete Royal Fuchsia ensemble styled on model",
                "image": "royal-fuchsia-model.jpg"
            },
            {
                "id": "gal_rf_2",
                "title": "Shirt Front",
                "caption": "Overlapping neckline with Dabka, pearls, crystals & multicolour embroidery",
                "image": "royal-fuchsia-front.jpg"
            },
            {
                "id": "gal_rf_3",
                "title": "Shirt Back",
                "caption": "Matching intricate Dabka embellishment and sleeve borders",
                "image": "royal-fuchsia-back.jpg"
            },
            {
                "id": "gal_rf_4",
                "title": "Palazzo / Shalwar",
                "caption": "Wide-flare Sheesha Silk Palazzo with 160-inch total flare",
                "image": "royal-fuchsia-shalwar.jpg"
            },
            {
                "id": "gal_rf_5",
                "title": "Churi Dupatta",
                "caption": "Pure Silk Churi Dupatta with traditional finishing",
                "image": "royal-fuchsia-dupatta.jpg"
            }
        ],
        "colors": [
            {
                "name": "Royal Fuchsia",
                "hex": "#A6084D",
                "image": "royal-fuchsia-model.jpg",
                "in_stock": True,
                "stock_count": 8,
                "variant_id": "var_rf_fuchsia"
            }
        ],
        "sizes": ["XS", "S", "M", "L", "XL", "Custom Stitched"],
        "is_featured": True,
        "is_bestseller": True,
        "is_new": True
    },
    {
        "id": "prod_011",
        "slug": "crimson-sheesha-silk-hand-embroidered-ensemble",
        "title": "Luxury Sheesha Silk Ensemble – Exquisite Hand Embroidery",
        "subtitle": "Heavy Kora Dabka, Baithki, Cut Dana & Mirror-Work Bridal & Wedding Masterpiece",
        "description": "An exceptionally elegant ensemble crafted from premium Sheesha Silk, featuring rich and intricate traditional hand embroidery. The design showcases elaborate Kora Dabka, Baithki work, shimmering sequin stars, delicate Cut Dana embellishments, and subtle crystal detailing, creating a luxurious and eye-catching appearance.\n\nThe outfit is beautifully adorned with exquisite mirror-work floral motifs, adding a distinctive traditional charm to its overall design. Extensive Dabka detailing enhances the richness of the ensemble, complemented by fine Resham embroidery and intricate Kacha handwork throughout the design.\n\nThe ensemble is paired with a luxurious Jamawar trouser and a matching Jamawar dupatta, both featuring beautifully finished four-sided borders for a coordinated and sophisticated look. Every element reflects detailed craftsmanship, artistic embroidery, and timeless elegance, making this ensemble an exceptional choice for weddings, festive celebrations, and special occasions.",
        "category": "Bridal",
        "occasion": "Wedding",
        "collection": "Bridal Couture",
        "is_bridal": True,
        "base_price_pkr": 185000,
        "base_price_usd": 660,
        "sale_price_pkr": 148000,
        "sale_price_usd": 530,
        "sku": "HRT-BRL-011",
        "rating": 5.0,
        "review_count": 31,
        "fabric": "Shirt: Premium Sheesha Silk | Trouser: Premium Jamawar | Dupatta: Jamawar with Four-Sided Border",
        "care": "Professional Dry Clean Only. Preserve in Jumma Couture bespoke muslin garment bag.",
        "fabric_details": [
            {"label": "Shirt", "value": "Premium Sheesha Silk"},
            {"label": "Trouser", "value": "Premium Jamawar"},
            {"label": "Dupatta", "value": "Jamawar with Four-Sided Border"}
        ],
        "embellishment_details": "Heavy Kora Dabka and Baithki Work, Cut Dana, Sequin Stars, Mirror-Work Floral Motifs, Crystals, Resham, and Intricate Kacha Hand Embroidery throughout the design.",
        "specifications": [
            "Heavy Kora Dabka and Baithki handwork on front & back",
            "Mirror-work floral motifs & Japanese Cut Dana",
            "Premium Jamawar Trouser",
            "Jamawar Dupatta with finished four-sided borders",
            "Ideal for Bridal & Wedding Celebrations"
        ],
        "gallery_images": [
            {
                "id": "gal_cs_1",
                "title": "Model View",
                "caption": "Full Crimson Sheesha Silk Bridal & Wedding ensemble on model",
                "image": "crimson-silk-model.jpg"
            },
            {
                "id": "gal_cs_2",
                "title": "Shirt Front",
                "caption": "Heavy Kora Dabka, Baithki, Cut Dana & mirror-work embroidery",
                "image": "crimson-silk-front.jpg"
            },
            {
                "id": "gal_cs_3",
                "title": "Shirt Back",
                "caption": "Elaborately embroidered back neckline, motifs & border",
                "image": "crimson-silk-back.jpg"
            },
            {
                "id": "gal_cs_4",
                "title": "Jamawar Trouser / Shalwar",
                "caption": "Luxurious woven Jamawar trouser",
                "image": "crimson-silk-shalwar.jpg"
            },
            {
                "id": "gal_cs_5",
                "title": "Jamawar Dupatta",
                "caption": "Matching Jamawar dupatta with four-sided embroidered border",
                "image": "crimson-silk-dupatta.jpg"
            }
        ],
        "colors": [
            {
                "name": "Crimson Red",
                "hex": "#8C0D1B",
                "image": "crimson-silk-model.jpg",
                "in_stock": True,
                "stock_count": 5,
                "variant_id": "var_cs_crimson"
            }
        ],
        "sizes": ["XS", "S", "M", "L", "XL", "Custom Stitched"],
        "is_featured": True,
        "is_bestseller": True,
        "is_new": True
    },
    {
        "id": "prod_012",
        "slug": "champagne-gold-handcrafted-embroidered-ensemble",
        "title": "Champagne Gold – Luxury Handcrafted Embroidered Ensemble",
        "subtitle": "Antique Golden Dabka, Bathki, Kacha Work & Deep Red Accents for Bridal & Weddings",
        "description": "An exquisite expression of traditional elegance, this beautiful champagne gold ensemble showcases intricate hand embroidery with rich golden embellishments and delicate floral artistry. Designed with a graceful flowing silhouette, it combines luxurious detailing with timeless sophistication.\n\nThe ensemble features extensive Dabka and Kacha handwork, beautifully complemented by delicate sequins, glitter and decorative floral motifs. The combination of champagne gold with deep red accents creates a luxurious contrast, while the heavily embellished hemline adds a regal finishing touch. Perfect for weddings, receptions, formal celebrations and special occasions.",
        "category": "Bridal",
        "occasion": "Wedding",
        "collection": "Bridal Couture",
        "is_bridal": True,
        "base_price_pkr": 135000,
        "base_price_usd": 485,
        "sale_price_pkr": 108000,
        "sale_price_usd": 388,
        "sku": "HRT-BRL-012",
        "rating": 5.0,
        "review_count": 28,
        "fabric": "Premium Flowing Tissue Silk with Embroidered Organza Dupatta & Silk Trouser",
        "care": "Professional Dry Clean Only. Preserve in Jumma Couture garment bag.",
        "fabric_details": [
            {"label": "Gown / Shirt", "value": "Premium Champagne Gold Silk"},
            {"label": "Trouser", "value": "Coordinated Champagne Silk Trouser"},
            {"label": "Dupatta", "value": "Embroidered Scalloped Dupatta with Deep Red Border"}
        ],
        "embellishment_details": "Intricate traditional Dabka handwork, detailed Bathki embellishment, rich Kacha handwork throughout, delicate glitter and shimmering sequin work, Sheesha-style floral embellishments, antique and golden floral embroidery, and heavily embellished hemline with deep red floral accents.",
        "specifications": [
            "Richly embellished neckline and front panels",
            "Elaborate handcrafted sleeve borders",
            "Heavily embellished hemline with deep red floral accents",
            "Colour: Champagne Gold with Antique Golden & Deep Red Accents",
            "Style: Luxury Bridal & Wedding Wear"
        ],
        "gallery_images": [
            {
                "id": "gal_cg_1",
                "title": "Model View",
                "caption": "Champagne Gold Bridal & Wedding ensemble styled on model",
                "image": "champagne-gold-model.jpg"
            },
            {
                "id": "gal_cg_2",
                "title": "Gown Front",
                "caption": "Intricate Dabka, Bathki, Kacha work & deep red floral hemline",
                "image": "champagne-gold-front.jpg"
            },
            {
                "id": "gal_cg_3",
                "title": "Gown Back",
                "caption": "Flowing back silhouette with floral motifs and embroidered hemline",
                "image": "champagne-gold-back.jpg"
            },
            {
                "id": "gal_cg_4",
                "title": "Trouser / Shalwar",
                "caption": "Coordinated champagne silk trouser",
                "image": "champagne-gold-shalwar.jpg"
            },
            {
                "id": "gal_cg_5",
                "title": "Scalloped Dupatta",
                "caption": "Scalloped dupatta with deep red & golden embroidered border",
                "image": "champagne-gold-dupatta.jpg"
            }
        ],
        "colors": [
            {
                "name": "Champagne Gold",
                "hex": "#C8B59B",
                "image": "champagne-gold-model.jpg",
                "in_stock": True,
                "stock_count": 6,
                "variant_id": "var_cg_champagne"
            }
        ],
        "sizes": ["XS", "S", "M", "L", "XL", "Custom Stitched"],
        "is_featured": True,
        "is_bestseller": True,
        "is_new": True
    },
    {
        "id": "prod_013",
        "slug": "ruby-red-jewellery-embellished-ensemble",
        "title": "Ruby Red – Luxury Handcrafted Jewellery-Embellished Ensemble",
        "subtitle": "Vibrant Ruby Red with Antique Gold, Maroon & Orange Jewellery-Inspired Artistry",
        "description": "A striking expression of traditional artistry, this exquisite ruby red ensemble showcases intricate handcrafted embellishments with rich multicolour accents. Designed to make a statement, the outfit combines luxurious jewellery-inspired detailing with exceptional traditional craftsmanship.\n\nA vibrant ruby red base beautifully complemented by antique gold, maroon and warm orange embellishments, creating a rich and distinctive colour combination. The heavily embellished neckline features elaborate jewellery-inspired artistry with decorative hanging details. Beautifully adorned sleeves showcase vibrant floral patterns, while delicate embellishments along the side panels and hemline complete the design.\n\nThe combination of rich Dabka, Kacha handwork, decorative stars and intricate jewellery materials gives this ensemble an exceptionally luxurious and traditional appeal. An exquisite celebration of heritage craftsmanship, vibrant colours and timeless luxury.",
        "category": "Festive",
        "occasion": "Festive",
        "occasions": ["Festive"],
        "collection": "Festive Celebrations",
        "is_bridal": False,
        "base_price_pkr": 45000,
        "base_price_usd": 162,
        "sale_price_pkr": 36000,
        "sale_price_usd": 129,
        "sku": "HRT-FST-013",
        "rating": 5.0,
        "review_count": 19,
        "fabric": "Premium Sheesha Silk Shirt with Coordinated Embroidered Trouser",
        "care": "Professional Dry Clean Only. Store in Jumma Couture garment bag.",
        "fabric_details": [
            {"label": "Shirt", "value": "Premium Ruby Red Silk"},
            {"label": "Trouser", "value": "Warm Orange Embroidered Silk Trouser"},
            {"label": "Style", "value": "Luxury Designer Festive & Wedding Wear"}
        ],
        "embellishment_details": "Intricate traditional Dabka handwork, rich Kacha hand embroidery, elaborate jewellery-material embellishments, large and medium decorative star detailing, zero-size jewellery-material work, fine Kadhai embroidery, Bathki embellishments, shimmering sequins & glitter, floral motifs with multicolour accents, and decorative hanging tassels.",
        "specifications": [
            "Heavily embellished jewellery-inspired neckline with hanging details",
            "Adorned sleeves with vibrant floral patterns",
            "Embellished side panels and hemline",
            "Colour: Ruby Red with Antique Gold, Maroon & Orange Accents"
        ],
        "gallery_images": [
            {
                "id": "gal_rr_1",
                "title": "Model View",
                "caption": "Ruby Red Jewellery-Embellished Ensemble styled on model",
                "image": "ruby-red-model.jpg"
            },
            {
                "id": "gal_rr_2",
                "title": "Shirt Front",
                "caption": "Jewellery-inspired neckline, side panels & hemline embellishments",
                "image": "ruby-red-front.jpg"
            },
            {
                "id": "gal_rr_3",
                "title": "Shirt Back",
                "caption": "Back view with embellished sleeves and maroon bead tassels",
                "image": "ruby-red-back.jpg"
            },
            {
                "id": "gal_rr_4",
                "title": "Trouser / Shalwar",
                "caption": "Warm orange silk trouser with matching floral embroidery",
                "image": "ruby-red-shalwar.jpg"
            },
            {
                "id": "gal_rr_5",
                "title": "Embellishment Detail",
                "caption": "Close-up of Dabka, Kacha, jewellery materials & floral sleeve border",
                "image": "ruby-red-detail.jpg"
            }
        ],
        "colors": [
            {
                "name": "Ruby Red",
                "hex": "#B2121D",
                "image": "ruby-red-model.jpg",
                "in_stock": True,
                "stock_count": 7,
                "variant_id": "var_rr_ruby"
            }
        ],
        "sizes": ["XS", "S", "M", "L", "XL", "Custom Stitched"],
        "is_featured": True,
        "is_bestseller": True,
        "is_new": True
    },
    {
        "id": "prod_014",
        "slug": "deep-burgundy-sheesha-silk-ensemble",
        "title": "Deep Burgundy – Luxury Sheesha Silk Embroidered Ensemble",
        "subtitle": "Intricate Dabka, Chaurasi, Kadhai & Stone Work in Deep Burgundy / Wine",
        "description": "An elegant expression of timeless sophistication, this beautiful deep burgundy ensemble is crafted from premium Sheesha Silk and adorned with exquisite traditional embroidery. Its graceful silhouette, delicate embellishments and rich detailing create a perfect balance of understated luxury and classic craftsmanship.\n\nThe beautifully embroidered neckline features intricate floral detailing, complemented by scattered sequins across the shirt for a subtle shimmer. The richly embellished sleeve cuffs and hemline add a refined finishing touch, enhancing the overall elegance of the outfit. Perfect for elegant evening gatherings, festive celebrations, intimate weddings and special occasions. Where traditional craftsmanship meets effortless elegance.",
        "category": "Wedding",
        "occasion": "Wedding",
        "occasions": ["Wedding", "Festive"],
        "collection": "Wedding & Festive",
        "is_bridal": False,
        "base_price_pkr": 52000,
        "base_price_usd": 187,
        "sale_price_pkr": 41600,
        "sale_price_usd": 150,
        "sku": "HRT-WDF-014",
        "rating": 5.0,
        "review_count": 22,
        "fabric": "Shirt: Premium Sheesha Silk | Coordinated Trouser & Dupatta",
        "care": "Professional Dry Clean Only. Store in Jumma Couture garment bag.",
        "fabric_details": [
            {"label": "Shirt", "value": "Premium Sheesha Silk"},
            {"label": "Colour", "value": "Deep Burgundy / Wine"},
            {"label": "Style", "value": "Luxury Formal, Wedding & Festive Wear"}
        ],
        "embellishment_details": "Intricate Dabka handwork, traditional Chaurasi work, fine Kadhai embroidery, beautiful stone embellishments, all-over delicate sequin work, intricate floral embroidery around neckline, and richly embellished sleeve cuffs and shirt borders.",
        "specifications": [
            "Intricate floral embroidery around the neckline",
            "Scattered sequins across the shirt for subtle shimmer",
            "Richly embellished sleeve cuffs and hemline",
            "Available for Wedding & Festive Celebrations"
        ],
        "gallery_images": [
            {
                "id": "gal_db_1",
                "title": "Model View",
                "caption": "Deep Burgundy Sheesha Silk Ensemble styled on model",
                "image": "deep-burgundy-model.jpg"
            },
            {
                "id": "gal_db_2",
                "title": "Shirt Front",
                "caption": "Floral Dabka, Chaurasi, Kadhai & stone-work neckline and borders",
                "image": "deep-burgundy-front.jpg"
            },
            {
                "id": "gal_db_3",
                "title": "Shirt Back",
                "caption": "Back silhouette with delicate scattered motifs & embroidered border",
                "image": "deep-burgundy-back.jpg"
            },
            {
                "id": "gal_db_4",
                "title": "Trouser / Shalwar",
                "caption": "Deep Burgundy silk trouser",
                "image": "deep-burgundy-shalwar.jpg"
            },
            {
                "id": "gal_db_5",
                "title": "Dupatta",
                "caption": "Matching Deep Burgundy dupatta with pearl motifs & kiran border",
                "image": "deep-burgundy-dupatta.jpg"
            }
        ],
        "colors": [
            {
                "name": "Deep Burgundy",
                "hex": "#4F0E1D",
                "image": "deep-burgundy-model.jpg",
                "in_stock": True,
                "stock_count": 6,
                "variant_id": "var_db_burgundy"
            }
        ],
        "sizes": ["XS", "S", "M", "L", "XL", "Custom Stitched"],
        "is_featured": True,
        "is_bestseller": True,
        "is_new": True
    },
    {
        "id": "prod_015",
        "slug": "luxury-sea-green-lama-tissue-ensemble",
        "title": "Luxury Sea Green Lama Tissue Ensemble",
        "subtitle": "Pure Lama Tissue with Dabka, Aari Work, Resham, Bethki & Crystal Detailing",
        "description": "Crafted on premium Pure Lama Tissue Fabric, this elegant sea-green ensemble features exquisite traditional hand embellishment. The outfit is beautifully adorned with intricate Dabka, Aari Work, Resham Embroidery, Sequins and Crystal Detailing, creating a luxurious blend of traditional craftsmanship and timeless elegance.\n\nThe delicate Bethki embellishments add extra sparkle, while the intricate embroidery enhances the richness and sophistication of the outfit. A statement piece designed for an effortlessly luxurious and graceful look, perfect for weddings, festive occasions and special celebrations.",
        "category": "Wedding",
        "occasion": "Wedding",
        "occasions": ["Wedding"],
        "collection": "Royal Wedding Edit",
        "is_bridal": False,
        "base_price_pkr": 120000,
        "base_price_usd": 430,
        "sale_price_pkr": 96000,
        "sale_price_usd": 345,
        "sku": "HRT-WED-015",
        "rating": 5.0,
        "review_count": 26,
        "fabric": "Premium Pure Lama Tissue Fabric",
        "care": "Professional Dry Clean Only. Preserve in Jumma Couture garment bag.",
        "fabric_details": [
            {"label": "Fabric", "value": "Premium Pure Lama Tissue"},
            {"label": "Colour", "value": "Sea Green"},
            {"label": "Style", "value": "Luxury Wedding Wear"}
        ],
        "embellishment_details": "Intricate Dabka, Aari Work, Resham Embroidery, Sequins, Crystal Detailing, and delicate Bethki embellishments.",
        "specifications": [
            "Crafted on Pure Lama Tissue Fabric",
            "All-over Dabka, Aari & Resham embroidery",
            "Embellished Lama Tissue Shalwar & Dupatta",
            "Ideal for Wedding Celebrations"
        ],
        "gallery_images": [
            {
                "id": "gal_sg_1",
                "title": "Model View",
                "caption": "Luxury Sea Green Lama Tissue Ensemble styled on model",
                "image": "sea-green-model.jpg"
            },
            {
                "id": "gal_sg_2",
                "title": "Shirt Front",
                "caption": "All-over Dabka, Aari, Resham, Bethki & crystal detailing",
                "image": "sea-green-front.jpg"
            },
            {
                "id": "gal_sg_3",
                "title": "Shirt Back",
                "caption": "Elaborate back neckline motif, sleeves & embellished hemline",
                "image": "sea-green-back.jpg"
            },
            {
                "id": "gal_sg_4",
                "title": "Shalwar / Trouser",
                "caption": "Sea Green Lama Tissue shalwar with embroidered hem",
                "image": "sea-green-shalwar.jpg"
            },
            {
                "id": "gal_sg_5",
                "title": "Dupatta",
                "caption": "Luminous Sea Green Lama Tissue dupatta",
                "image": "sea-green-dupatta.jpg"
            }
        ],
        "colors": [
            {
                "name": "Sea Green",
                "hex": "#6D9B99",
                "image": "sea-green-model.jpg",
                "in_stock": True,
                "stock_count": 5,
                "variant_id": "var_sg_seagreen"
            }
        ],
        "sizes": ["XS", "S", "M", "L", "XL", "Custom Stitched"],
        "is_featured": True,
        "is_bestseller": True,
        "is_new": True
    }
]

class ShopifyClient:
    def __init__(self):
        self.store_domain = SHOPIFY_STORE_DOMAIN
        self.storefront_token = SHOPIFY_STOREFRONT_ACCESS_TOKEN
        self.admin_token = SHOPIFY_ADMIN_API_ACCESS_TOKEN
        self.api_version = SHOPIFY_API_VERSION
        self.is_connected = bool(self.store_domain and (self.storefront_token or self.admin_token))

    def get_status(self):
        """Returns the current connection status and staging information"""
        return {
            "mode": "Development / Staging",
            "store_domain": self.store_domain or "jummacouturebynoman.com (Pending Input)",
            "storefront_configured": bool(self.storefront_token),
            "admin_configured": bool(self.admin_token),
            "api_version": self.api_version,
            "catalog_source": "Shopify GraphQL Live" if (self.store_domain and self.storefront_token) else "Local Jumma Couture by Noman Catalog (Shopify-Ready)",
            "status": "Connected to Shopify" if (self.store_domain and self.storefront_token) else "Awaiting Merchant Shopify API Keys (Fully functional in Staging Mode)"
        }

    def fetch_products(self, include_unpublished=False):
        """
        Fetches products from Shopify Storefront API GraphQL if configured.
        Otherwise reads from the persistent SQLite products table (seeding from DEFAULT_CATALOG on first run).
        """
        if not (self.store_domain and self.storefront_token):
            try:
                from database import init_db, seed_products_if_empty, get_all_products
                init_db()
                seed_products_if_empty(DEFAULT_CATALOG)
                return get_all_products(published_only=not include_unpublished)
            except Exception as e:
                logger.warning(f"Database product load fallback ({e}), using DEFAULT_CATALOG.")
                return DEFAULT_CATALOG

        graphql_endpoint = f"https://{self.store_domain}/api/{self.api_version}/graphql.json"
        query = """
        {
          products(first: 25) {
            edges {
              node {
                id
                title
                handle
                description
                productType
                tags
                priceRange {
                  minVariantPrice {
                    amount
                    currencyCode
                  }
                }
                variants(first: 10) {
                  edges {
                    node {
                      id
                      title
                      availableForSale
                      quantityAvailable
                      price {
                        amount
                        currencyCode
                      }
                      selectedOptions {
                        name
                        value
                      }
                      image {
                        url
                        altText
                      }
                    }
                  }
                }
                images(first: 5) {
                  edges {
                    node {
                      url
                      altText
                    }
                  }
                }
              }
            }
          }
        }
        """
        headers = {
            "Content-Type": "application/json",
            "X-Shopify-Storefront-Access-Token": self.storefront_token
        }
        try:
            resp = requests.post(graphql_endpoint, json={"query": query}, headers=headers, timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                edges = data.get("data", {}).get("products", {}).get("edges", [])
                if edges:
                    return self._transform_shopify_products(edges)
        except Exception as e:
            logger.warning(f"Could not fetch from live Shopify ({e}), falling back to internal catalog.")

        return DEFAULT_CATALOG

    def _transform_shopify_products(self, edges):
        products = []
        for edge in edges:
            node = edge.get("node", {})
            slug = node.get("handle")
            title = node.get("title")
            desc = node.get("description", "")
            category = node.get("productType", "Ethnic Wear")
            
            # Map variants
            colors = []
            variants = node.get("variants", {}).get("edges", [])
            for v_edge in variants:
                v_node = v_edge.get("node", {})
                v_title = v_node.get("title", "Default")
                colors.append({
                    "name": v_title,
                    "hex": "#5C1427",
                    "image": v_node.get("image", {}).get("url") if v_node.get("image") else "lehenga-maroon.jpg",
                    "in_stock": v_node.get("availableForSale", True),
                    "stock_count": v_node.get("quantityAvailable", 10),
                    "variant_id": v_node.get("id")
                })
            
            amount = float(node.get("priceRange", {}).get("minVariantPrice", {}).get("amount", 2999))
            products.append({
                "id": node.get("id"),
                "slug": slug,
                "title": title,
                "subtitle": f"Authentic Jumma Couture {category}",
                "description": desc,
                "category": category,
                "occasion": "Festive",
                "collection": "Curated Collections",
                "base_price_pkr": int(amount),
                "base_price_usd": round(amount / 278, 2),
                "sale_price_pkr": int(amount * 0.9),
                "sale_price_usd": round((amount * 0.9) / 278, 2),
                "sku": f"HRT-SHP-{node.get('id')[-4:]}",
                "rating": 4.9,
                "review_count": 25,
                "fabric": "Luxury Fabric",
                "care": "Dry Clean Only",
                "colors": colors,
                "sizes": ["S", "M", "L", "XL"],
                "is_featured": True,
                "is_bestseller": True,
                "is_new": True
            })
        return products

    def create_shopify_order(self, order_data):
        """
        Creates an official paid order in Shopify Admin API once 100% advance payment is verified.
        Never marks unpaid orders as paid.
        """
        if not (self.store_domain and self.admin_token):
            logger.info(f"[Shopify Staging] Order {order_data['order_number']} recorded in local store. "
                        f"Shopify Admin API credentials pending. Order status: 100% PAID IN ADVANCE.")
            return {
                "success": True,
                "mode": "staging_simulated",
                "shopify_order_id": f"SHP-SIM-{order_data['order_number']}",
                "message": "Order verified with 100% full advance payment and staged for Shopify sync."
            }

        endpoint = f"https://{self.store_domain}/admin/api/{self.api_version}/orders.json"
        headers = {
            "Content-Type": "application/json",
            "X-Shopify-Access-Token": self.admin_token
        }

        # Build official line items
        line_items = []
        for item in order_data.get("items", []):
            line_items.append({
                "title": item.get("title"),
                "price": str(item.get("price")),
                "quantity": item.get("quantity", 1),
                "properties": [
                    {"name": "Color", "value": item.get("color")},
                    {"name": "Size", "value": item.get("size")}
                ]
            })

        payload = {
            "order": {
                "email": order_data.get("customer_email"),
                "financial_status": "paid", # 100% advance verified
                "fulfillment_status": "unfulfilled",
                "currency": order_data.get("currency", "PKR"),
                "total_price": str(order_data.get("total_amount")),
                "note": f"Jumma Couture By Noman Order | 100% Full Advance Paid via {order_data.get('payment_method').upper()} | Transaction Ref: {order_data.get('transaction_id')}",
                "shipping_address": {
                    "first_name": order_data.get("first_name"),
                    "last_name": order_data.get("last_name"),
                    "address1": order_data.get("address"),
                    "city": order_data.get("city"),
                    "province": order_data.get("state"),
                    "country": order_data.get("country"),
                    "zip": order_data.get("postal_code"),
                    "phone": order_data.get("phone")
                },
                "line_items": line_items,
                "transactions": [
                    {
                        "kind": "sale",
                        "status": "success",
                        "amount": str(order_data.get("total_amount")),
                        "gateway": order_data.get("payment_method")
                    }
                ]
            }
        }

        try:
            resp = requests.post(endpoint, json=payload, headers=headers, timeout=8)
            if resp.status_code in [200, 201]:
                res_data = resp.json()
                shopify_id = res_data.get("order", {}).get("id")
                return {
                    "success": True,
                    "mode": "live_shopify",
                    "shopify_order_id": str(shopify_id),
                    "order_name": res_data.get("order", {}).get("name")
                }
            else:
                logger.error(f"Shopify Admin API returned error {resp.status_code}: {resp.text}")
                return {
                    "success": False,
                    "error": f"Shopify API error: {resp.status_code}",
                    "details": resp.text
                }
        except Exception as e:
            logger.error(f"Exception contacting Shopify Admin API: {e}")
            return {"success": False, "error": str(e)}

# Singleton instance
shopify_client = ShopifyClient()

