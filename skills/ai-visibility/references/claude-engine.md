# claude-code engine (fresh subagents)

The goal is an answer from Claude-with-web-search that has **no knowledge of which brand we track**.

1. Parse `questions.md` (lines like `- [b01] question`). Batch them about 6 per subagent.
2. Start the batches in parallel. Use the `general-purpose` agent type. The prompt must contain **only** the text below plus the batch. Never mention the domain, the brand, competitors, or why you're asking.

   ```
   Answer each question below the way you would for a person who asked you directly.
   Use web search where it helps you give a current, accurate answer, and name specific
   products or sources when that is genuinely useful. Answer each one in under 250 words.

   Return ONLY JSON lines, one per question, no prose before or after:
   {"question_id": "<id>", "answer": "<your full answer>", "citations": ["<url you relied on>", ...]}

   Questions:
   [b01] ...
   [b02] ...
   ```
3. Collect the JSON lines and add `id` = `claude-code:<qid>:1`, `engine` = `claude-code`, `method` = `subagent+WebSearch`, `model` = (your model id), `kind`, `question`, `sample` = 1, `ts`. Write them to `runs/<date>/visibility/claude-code.jsonl`.
4. If a subagent returns malformed output, re-run that batch once. If it fails again, write the record with `"answer": "", "citations": [], "error": "<why>"`.

Don't answer the questions yourself in the main context. You already know the brand, so your answers would be biased.
