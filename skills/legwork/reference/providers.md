# Providers

How to choose a free model for the legwork worker. `legwork.py doctor` is the source of truth: it pings every model you configured and shows what answers today.

## What a worker model needs

- **Tool calling that holds up across 5 to 20 steps.** The worker edits files through Read, Edit, Write, Glob and Grep.
- **Room for big prompts.** Every step resends 15k to 30k tokens. A free tier capped at 8k tokens per minute fails on the first step with HTTP 413.
- **A daily cap you will not hit.** 50 requests a day covers only a few runs.

## Known setups

| Provider | Key | Good for | Watch out for |
|---|---|---|---|
| NVIDIA NIM | build.nvidia.com/settings/api-keys | default model: multi-file work, no daily cap | slow (18 to 80 s per step), frequent 429; prompts may be used to improve their models |
| Groq | console.groq.com/keys | a `fast` profile: one or two files | tokens-per-minute cap; after 2 or 3 steps the proxy falls back to the next model |

Set the key and MODEL in the Free Claude Code Admin UI (Providers, then Model Config). Add an ordered Fallback Models list there so a 429 moves to the next model instead of failing the run.

## Usually not worth it on the free tier

- Tiers that cap at around 20 to 50 requests a day.
- Tiers with very low tokens-per-minute limits (HTTP 413 on the first step).
- Providers that answer 402: they want payment.

## Privacy

Free tiers often keep what you send. Do not delegate proprietary third-party code, client work under NDA, or anything with personal data.
