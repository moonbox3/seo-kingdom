# Apple Ads checklist

For a small, capped App Store search ads test. Follow this only when `$S/data/aso/<id>/ads.md` exists, or when the user asks to plan ads for the app.

**The user makes every change in Apple Ads.** Never sign in, launch a campaign, or raise a budget, bid or end date. Recommending a pause is always fine. Never suggest spending past the approved cap without saying it would be the user's own money.

## Files

- `$S/data/aso/<id>/ads.md`: plan, approvals and weekly log (template below)
- `$S/data/aso/<id>/ads/<YYYY-MM-DD>/keywords.csv`: the user's keyword report, named for the last day it covers. Add `search-terms.csv` if they export it. Keep Apple's column headers.

Real keywords, bids, spend and sales stay in the site folder. Never put them, account IDs or invoices in a public repo.

## Before launch

- [ ] One app, one country, one theme. A small budget split across apps teaches nothing.
- [ ] The listing's first screenshots show the thing the keywords promise.
- [ ] The app has some honest ratings. Never offer rewards for them or ask only happy users.
- [ ] A custom product page used only by these ads. App Store Connect then shows that page's downloads and sales without adding tracking to the app. It appears after five first-time downloads and needs Apple's review, but no app update.
- [ ] The top-level Apple Ads account is linked to App Store Connect, and any promo credit shows under Billing.
- [ ] Break-even is written down: net proceeds per sale × assumed download-to-paid rate = the most a download can cost.
- [ ] The user approved the dates, daily budget, total cap, maximum bid and keywords in `ads.md`.

## Campaign settings for a first test

- Apple Ads Advanced, search results placement, Manage Bids.
- 5–10 exact-match keywords from `profile.md`, buyer questions and the ASO review, shortened to what people type in the App Store. Search Match off.
- Leave out competitor names. Add the brand name only if a similarly named app ranks next to it.
- **Always set an end date.** Apple then caps the total at days × daily budget, though one day can go over the daily amount. With no end date, spending renews every month.

## Every week while it runs

1. Ask for the keyword report for the last complete week. If it's missing, say so and stop here. Never estimate results.
2. Compare last week's ad change with the numbers before it. With fewer than 15 taps on a keyword, write "too early".
3. Compare total spend with the cap. If it's ahead of plan, tell the user to pause.
4. Propose **one** ad change, using these starting rules:

   | Result | Proposal |
   |---|---|
   | Almost no impressions after 48 hours | Raise that bid slightly, within the approved maximum |
   | 15+ taps and 2 or fewer downloads | Pause the keyword |
   | 35%+ of taps download, within the cost limit in `ads.md` | Keep it |
   | A search term that `profile.md` says the app isn't for | Add it as a negative keyword |

5. Stop for approval. The user applies it in Apple Ads.
6. Add a row to the weekly log. Use downloads that followed a tap, not a view.

The ad change is this week's App Store experiment. Hold listing, price and screenshot changes until the test ends. If one ships anyway, log its date and split the results there.

## Reading the results

- Low-volume search terms and small sales counts are hidden. Record missing data as unknown, never zero.
- Apple Ads aims for downloads, not purchases. Read sales from the custom product page, for the whole campaign rather than per keyword.
- A small test can show which keywords bring downloads. It can't prove ads are profitable.
- Paid taps don't improve Google or AI rankings. In the website changelog, write only `Concurrent: Apple Ads, <dates>` when a web change overlaps. Never credit web work with App Store downloads during a campaign.
- App Store searches aren't Google searches. A keyword that brings downloads can support an App Store wording test, or back up a web page that Search Console or AI data already suggests. It isn't enough on its own.

## When it ends

Compare total downloads for equal periods before, during and after, then recommend one: stop, fix the listing and retest, or continue with an amount the user approves.

## `ads.md` template

```markdown
# <App> Apple Ads

**Status:** planned | approved <date> | running | paused | ended

## Plan
- Country, dates (with end date):
- Daily budget, total cap, maximum bid:
- Funding: promo credit or own money
- Cost limit per download:
- Custom product page:
- Keywords (exact match):
- Approved by the user on:

## Weekly log
| Week ending | Keyword | Impressions | Taps | Downloads | Spend | Cost per download | Change made |
|---|---|---|---|---|---|---|---|

## App releases and listing changes during the test

## Outcome
```

Sources: [budgets](https://ads.apple.com/app-store/help/bids-and-budget/0016-manage-budgets), [promo credit](https://ads.apple.com/app-store/help/billing/0032-apple-ads-promo-credit), [reporting](https://ads.apple.com/app-store/help/reporting/0023-reporting-options-and-definitions), [custom product pages](https://developer.apple.com/help/app-store-connect-analytics/acquisition/custom-product-pages). The thresholds are starting points, not Apple guidance.
