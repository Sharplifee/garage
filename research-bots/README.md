# Lead research bots

Nine Grok bots that looked businesses up using Grok's own web search. All nine confirmed they were paused on Nov 24, 2026.

1. Facebook-Only
2. Instagram-Only
3. Service North
4. Service South
5. Product North
6. Product South
7. Weak Website Hunter
8. Enrich Existing
9. Verifier

Their instructions and method live inside their own Grok conversations, not here. The Corpus HQ copy of bots 1 to 7 is a roster entry only.

What is in the garage: the scripts that take their results and merge them into the lead data. See `lead-engine/engine/bot8_merge.py`, `grok1.py`, `grok2.py`, `grok_merge_repeats.py` and `grok_shot.py`.

To put a bot's method on this shelf, save its instruction text here as a plain file.
