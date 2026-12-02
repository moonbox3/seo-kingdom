# Browser sweep (consumer products)

This is the most realistic view: exactly what a buyer sees. It's slow, so run it monthly, on the buyer questions with the highest stakes, or whenever someone asks.

**Off by default, and the user's responsibility.** Automated use of these consumer products may conflict with their terms of service. Run the sweep only when the user explicitly asks for it and confirms they accept that; otherwise skip it and use the API and subagent engines.

Targets: `chatgpt.com`, `gemini.google.com`, `perplexity.ai`, `google.com` (AI Overview / AI Mode), `claude.ai`, `copilot.microsoft.com`.

Process for each product:
1. Use the built-in browser, or Claude in Chrome if the user prefers. Open a **new or temporary chat**, logged out where the product allows it, so personal memory doesn't bias the answer.
2. Type the question exactly as written. Wait for the answer to finish.
3. Read it with `get_page_text`. Collect the source links shown. On Perplexity and Google AI these may need a click on "Sources".
4. Write a record to `runs/<date>/visibility/browser-<product>.jsonl`: `id` = `browser-<product>:<qid>:1`, `engine` = `browser-<product>`, `method` = `browser`, plus `model` (if shown), `question_id`, `kind`, `question`, `answer`, `citations`, and `ts`.

Hard stops:
- A sign-in page means asking the user to sign in themselves. Never type passwords.
- A CAPTCHA or bot check ends that product's sweep. Record `error: "captcha"` and move on. Never try to solve or get around it.
- Never accept cookie banners beyond the minimum. Choose "reject non-essential".
