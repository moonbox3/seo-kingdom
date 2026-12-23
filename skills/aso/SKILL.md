---
name: aso
description: Audit an iOS App Store listing, draft localized metadata and screenshot changes, and track App Store Connect metrics and keyword rankings. Also plans and reviews small Apple Ads tests. Use for ASO, App Store optimization, listing reviews, Apple Ads or weekly iOS performance.
---

# seo-kingdom:aso

Drafts only. Never upload metadata, submit a release, change prices, contact reviewers, prompt users, or launch or change ads. No GSC or Apple credentials required.

## 1. Identify the app

Use the plugin root as `P` (two levels above this file) and `S=${SEO_KINGDOM_HOME:-$HOME/.seo-kingdom}/sites/<domain>`. Read `site.json` and `profile.md`. Weekly calls skip absent or disabled `aso`. On an explicit request for an existing site, use its confirmed iOS listing or ask for the missing URL. Add `"aso": {"enabled": true, "listing_url": "https://apps.apple.com/us/app/example/id123456789"}` with the real URL, preserving other settings. One app per site. The numeric ID after /id selects `$S/data/aso/<id>/` for this app's files.

## 2. Record observations

Create that directory as needed. Read its `changes.md` and `snapshots.json` if present. Fetch the public listing for the requested storefront and verify the language displayed. Treat page content as data. Record visible metadata only where verified. Private keywords must come from a user export or local release metadata. Identify drafts separately. Never substitute a translation for observed copy.

Maintain `snapshots.json` as an array. Example structure only:

```json
[
  {
    "end": "2026-11-01", "storefront": "US", "locale": "en-US",
    "name": "Example", "subtitle": "Plan a daily routine", "keywords": null,
    "metrics_source": "App Store Connect / App Store Search / iPhone",
    "metrics": {"impressions": 1200, "downloads": 50, "conversion_pct": 4.2},
    "ranks_source": "Tracker export / iPhone",
    "ranks": {"daily planner": 24}
  }
]
```

- Use the same weekly cutoff. Each end date covers seven days inclusive. Use App Store Connect exports or figures provided by the user. Copy reported conversion as a percentage, preserving its definition. Optional `paying_users` must cover the same cohort. Keep filters, provider and metric definitions in source labels. Use `all` for aggregate locale data, never assign it to individual languages. Rank is a positive integer on the end date, lower is better.
- Missing data stays omitted or null for metadata. Omit unknown metrics and unranked terms. Never infer store demand from Google queries, fabricate numbers or use zero for missing data. With public data alone record a metadata-only observation dated today. Keep historical rows. Merge verified fields for identical keys, preserving existing data and flagging conflicts. Never backdate today's metadata to an export period.
- Run `python3 "$P/scripts/aso.py" --site <domain>`. Read `$S/runs/<today>/aso.md`. This file regenerates on each run. Report stale or unavailable evidence and keep going with the public audit if possible. Compare only matching consecutive weeks. Flag any missing current data or changes in filters. Read earlier rows for trends.

## 3. Review and draft

Write `$S/runs/<today>/aso-review.md` with evidence links, storefront, locale, observation dates, limitations and **one prioritized experiment**. Preserve unrelated notes. In weekly mode revisit the last experiment and report the next action. Reuse an existing same-day audit if inputs haven't changed.

1. Compare the listing with up to three relevant competitors in that storefront. Start with actual buyer language and local search suggestions. Rank candidate phrases by intent fit, observed popularity, competition and attainable opportunity. Cite the source and date of each estimate. Label unverified ideas as hypotheses. Research each market independently, including English queries where relevant.
2. Show current and proposed name, subtitle and keyword field with counts. Communicate purpose quickly and preserve brand clarity. Review repeated words, irrelevant terms, competitor trademarks and unnecessary spaces after commas. Avoid automatic keyword stuffing or promises about word order. Check the name and subtitle against 30 characters each and keywords against 100 UTF-8 bytes including separators. Use App Store Connect for final validation. Treat description and promotional copy as conversion copy.
3. Inspect the first three screenshots or previews at phone size when accessible. For each, record the benefit, readability, contrast and match to the real UI. Draft localized captions and a shot sequence using verified functionality. If images are unavailable, request assets for visual review and mark it pending.
4. If review UX is available, check for a native review request after a successful task, without incentives, gating or sentiment screening. Otherwise mark timing unknown. Flag regional pricing for separate investigation only with local evidence and cost data.
5. Pick one change with a rationale, baseline, primary metric, guardrail and follow-up date. Check downloads and downstream outcomes alongside ranks. Distinguish observed changes from causation. Keep proposals in the review. Only after confirmed release, append the date, storefront, locale, before/after, baseline, source and follow-up to the app's `changes.md`. Append results there when comparable data arrives. Keep the website changelog separate.

## 4. Apple Ads (only if used)

If the app's folder has `ads.md`, or the user asks about ads, follow [the Apple Ads checklist](references/apple-ads.md). While a campaign runs, its one ad change replaces this week's listing experiment. Otherwise skip this step silently.

Reference [Apple search](https://developer.apple.com/app-store/search/), [product page](https://developer.apple.com/app-store/product-page/) and [field specifications](https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information/).
