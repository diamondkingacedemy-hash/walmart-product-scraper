> **Live on Apify:** https://apify.com/quantumautomationlab/walmart-product-scraper · Built and maintained by Shadrack Shu (Quantum Automation Lab).
>
> Test fixtures (saved third-party pages) are not included in this public copy.

# Walmart Product Scraper: prices, stock and sellers

Get Walmart.com product data as clean rows: price, was-price, discount, rating, review count, seller, stock status and image. Start from keywords, search or category URLs, product URLs or item IDs. Optionally open each product page for UPC, model, specs, all images and category path.

## Who uses it
- **Resellers and arbitrage sellers:** find discounted items and compare against Amazon or eBay.
- **Brands:** check your price, stock and third-party sellers on Walmart.
- **Price monitoring:** schedule a run daily and track changes.

## Input
| Field | What it does |
|---|---|
| Search keywords | One Walmart search per keyword |
| Walmart URLs | Search, category (`/browse/...`) or product (`/ip/...`) URLs |
| Item IDs | The number at the end of a product URL |
| Max products per search or URL | Default 100 |
| Open each product page | Adds UPC, model, specs, images and category path |
| Sort, min/max price | Same as the filters on Walmart |

## Output (one row per product)
```json
{
  "itemId": "14323955177",
  "name": "Ninja Air Fryer Pro XL 6.5-Qt, 4-in-1 ...",
  "url": "https://www.walmart.com/ip/.../14323955177",
  "price": 98.0,
  "wasPrice": 109.0,
  "discountPercent": 10.1,
  "lowestOptionPrice": 79.97,
  "currency": "USD",
  "rating": 4.6,
  "reviewsCount": 8574,
  "sellerName": "Walmart.com",
  "soldByWalmart": true,
  "inStock": true,
  "availability": "In stock",
  "sponsored": true,
  "image": "https://i5.walmartimages.com/...jpeg",
  "position": 1,
  "source": "search:air fryer",
  "scrapedAt": "2026-12-15T18:35:16+00:00"
}
```

## Reliability
Walmart blocks most scrapers. This one retries every blocked page with a fresh browser fingerprint and a fresh US residential IP, up to 6 times. The run's status message reports products saved and pages that still failed.

## FAQ

### How do I scrape Walmart product prices?
Enter keywords, a search or category URL, product URLs or item IDs. The scraper returns price, was-price, discount, stock, seller, rating, reviews and UPC for each product.

### Can I track Walmart prices over time?
Yes. Save the input as a task and schedule it daily or weekly in Apify. Each run adds a dated row per product that you can compare.

### Do I need a Walmart account or API key?
No. It reads public product pages only.

### How much does it cost to scrape 1,000 Walmart products?
$1.00. Apify's free plan includes $5 of credit a month, which covers about 5,000 products.

## Pricing
Pay per product saved. You set a maximum spend per run, and the scraper stops when it reaches that limit.

## Notes
Collects public product data only. No login and no personal data.
