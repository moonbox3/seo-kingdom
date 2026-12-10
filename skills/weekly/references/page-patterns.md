# Page patterns

## Positioning line
Use `profile.md`'s one sentence word for word near the top of the home, about and pricing pages: "<Name> is a <category> that <job> for <who>." Say who it's for and who it isn't for. Remove slogans that say nothing ("reimagine your workflow").

## Question + answer block
```html
<h2>How much does a CRM cost for a 3-person team?</h2>
<p>Most small-team CRMs cost $15–$50 per user per month; <Name> is $49/month flat for up to 5 users (as of Nov 2026). …</p>
```
- The H2 is the query exactly as people type it (from GSC), not a paraphrase.
- Sentence 1 answers directly. Sentence 2 adds one concrete fact (a number, a limit, a date).
- Then give detail, steps, or a table. Keep the block self-contained so a model can lift it whole.

## Comparison page
1. H1: "<You> vs <Them>" (or "<Them> alternatives").
2. **First H2 = the buyer's question**: "Which is better, <You> or <Them>?"
3. Under it, about 100 words of honest tradeoff that **names when the competitor wins**, then gives a clean recommendation: "Pick <Them> if…; pick <You> if…".
4. A comparison table in real HTML `<table>`: price, limits, key features, as-of date.
5. Sections for each decision criterion, then migration/switching notes (they match "switch from" queries).

## Narrow use-case page
- Target a situation, not a category: "best CRM for a 3-person team with no ops hire".
- Answer within the first 100 words.
- Then show the real workflow and **numbers from customers in that exact situation**. If there are none, mark `[NEEDS FACT]` rather than writing generic copy.

## Proprietary data
Benchmarks, survey results or time-saved figures, each with "as of <Month YYYY>" and how the data was gathered. Put them in an HTML table, not an image.

## Freshness
- Show a visible `Published <date> · Updated <date>` line in the text, matched by `dateModified` in the JSON-LD if the site uses schema.
- In the sitemap, change `lastmod` only for pages whose content meaningfully changed. Stamping every URL on each deploy teaches Google to ignore it.
- Check pricing and screenshots on every refresh.

## Links and URLs
- Internal links are real `<a href="…">` elements; Google doesn't follow `onclick` handlers or buttons that change the URL in JavaScript.
- The canonical tag, the sitemap URL and every internal link to a page use the exact same string: https, the one canonical host, the same trailing slash, no parameters.
- A new page gets at least two internal links the day it ships, with anchor text that says what the page is.

## Homepage entity markup
JSON-LD on the homepage: `WebSite` with `name` (and `alternateName` for other common forms of the name), which is Google's main input for the site name in results; and `Organization` with `logo` and `sameAs` listing every profile the site owns (GitHub, LinkedIn, X, YouTube, listing sites). It won't rank a page on its own; it ties the brand name to the domain. Validate with Google's Rich Results Test.

## Programmatic pages
Only build them with a tight template, **unique data on each URL**, internal links built in, and a liftable direct answer in each one. If the unique data isn't there, don't build them.

## Semantic HTML
Use real `<nav>`, `<header>`, `<main>`, `<article>`, `<h1>`–`<h3>`, `<table>`, `<button>`. Prices, limits and testimonials must be text you can select in the raw HTML, not images or content that only appears after JavaScript runs.
