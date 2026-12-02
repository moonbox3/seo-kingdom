# claude-code engine (fresh subagents)

The goal is an answer from Claude-with-web-search that has **no knowledge of which brand we track**.

Like the API engines' `--samples 2`, every question is asked **twice** (sample 1 and sample 2), each time by a fresh subagent, so the best-of-2 scoring treats every engine the same.

1. Parse `questions.md` (lines like `- [b01] question`). Batch them about 6 per subagent.
2. For each sample (1 and 2), start one subagent per batch, all in parallel. Use the `general-purpose` agent type and a **new** subagent for every batch and sample; never reuse one. The prompt must contain **only** the text below plus the batch. Never mention the domain, the brand, competitors, the sample number, or why you're asking.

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
3. Save each subagent's reply **verbatim** to `$R/claude-code-raw/s<sample>-<batch>.txt`. Don't edit, merge or reformat the answers.
4. Turn the replies into records, once per sample:
   ```bash
   python3 $P/scripts/collect_agent_answers.py --site <d> --sample 1 --model <your model id> $R/claude-code-raw/s1-*.txt
   python3 $P/scripts/collect_agent_answers.py --site <d> --sample 2 --model <your model id> $R/claude-code-raw/s2-*.txt
   ```
   It writes `$R/claude-code.jsonl` in the same record schema as the API engines (`id` = `claude-code:<qid>:<sample>`, `engine`, `method` = `subagent+WebSearch`, `model`, `question_id`, `kind`, `question` as written in `questions.md`, `sample`, `ts`, `answer`, `citations`, `sources`, `error`), and prints the questions still missing for that sample. Never write `claude-code.jsonl` by hand.
5. If a batch's reply is malformed or a question is missing, re-run that batch once with a new subagent, save the reply as a new file, and run the script again with that file for the same sample (it merges). If it fails again, record it as an error: `python3 $P/scripts/collect_agent_answers.py --site <d> --sample <n> --model <id> --fill-missing "<why>"`.

Don't answer the questions yourself in the main context. You already know the brand, so your answers would be biased.
