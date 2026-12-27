# Card for #372, second version: enough in the record to work a cost out later
**Outcome.** From a session's record on the issue and published rates, anybody can work out what its tokens would cost, but for the gaps in decision 2. No price is kept or shown.

Start: when merged
Merge: Ryan
## Now, and after
| In the record | Now | After |
| --- | --- | --- |
| How long a cache write lasts | One number for both | Five minutes, an hour or unknown |
| Size of each request | Nothing | In four bands |
| Fast mode, service tier, place | Nothing | Each apart |
| Provider | Nothing | Beside the model |
| What each count includes | Nothing | Said in the record |

The table on the pull request stays as it is. So does all that the first version promised (`d019eac:work/372/card.md`).
## Must never happen
- **N4.** A price, or a list of prices, is kept or shown.
- **N5.** What the tool did not say is guessed. It reads `not-recorded` or `unknown`.
- **N6.** Any text from a session's files comes out through the new fields.
- **N7.** An old record is read wrongly, or the new lines do not add up to the old numbers.
## Decisions for Ryan
1. **Where are requests cut by size?** Some models charge more for a long one.
   - (a) **At 100,000, 200,000 and 272,000 tokens. Advice.** Today's limits at Anthropic, Google and OpenAI, the last two only from search results. A new limit needs a change in the settings, and older records cannot be priced exactly for that model.
   - (b) No sizes. Haiku 5.5 already cannot be priced then.
2. **What will still be missing?**
   - Web searches cost extra: the files count none.
   - A model not on our list has no name. Whatever reads `not-recorded`, `unknown` or `other` has no exact price: older records, lost files, new settings, two providers.
   - **A sub-agent names no provider: we take its session's.**
   - (a) **Accept, and list them in the docs. Advice.** (b) Wait.
3. **Show the new numbers on the pull request too?** (a) **No. Advice:** the table is long enough for a phone, and the record has them. That record gets ten lines longer or more. (b) Yes: two rows or more for most models.

**Merging takes the advice in all three.**
## What this cannot do
It proves nothing: each agent still counts itself. Only Claude Code can be counted, until #217 adds another. The record of each whole loop, the rest of #372, is not here.

## For the engineer
```loop-build
engineer: settings
reviewer: settings
size: warn 300, block 400
first-line: Refs #372 (enough to work a cost out later; the record of each loop follows)
files: tools/loop/tokens.py, tools/loop/tokens_claude_code.py, tools/loop/tokens.toml, docs/how-to/record-what-the-work-took.md, tests/test_loop_evidence.py, tests/test_card_372.py, .clerk/state/372/
```
Size counts source and docs, never tests. My trial changed 210 lines, without the docs, and a stranger's from this card 206. In `tests/test_card_372.py` only the marks and `until_built` come off. Any other file: stop and ask. If Ryan chose anything but (a), stop and ask: the tests hold (a).
### The second block
- **The first block, `loop-tokens`, does not change by one byte.** *Why:* open sessions keep the tools they began with, and those must go on reading new records. The old tests of this card hold it.
- **A second fenced block, `loop-tokens-detail`, follows it in the same comment,** after one empty line, when the record has numbers and any detail. No numbers, or an old record that gained none: no second block.
- **Five lines open it,** the reader's own fixed words, so that whoever has only the record knows what each count includes: `reader: claude-code`, `input-is: neither read from a cache nor written to one`, `output-is: with the model's thinking`, `prompt-is: input, cache writes and cache reads of one request`, `not-here: web searches, which are charged apart`.
- **Then one line for each different set of model, provider, band and settings,** numbered from 1, also without `--post`. Order: model (`unknown-model` last), provider, band from the lowest (`not-recorded` last), settings as they stand. In the record this is one line:
  `line-1: anthropic/claude-opus-5-6 prompt=0-100000 speed=standard tier=standard place=global answers=5`
  `input=9 cache-write-5m=0 cache-write-1h=56532 cache-write-unknown=0 cache-read=217983 output=4308`
- **For each model the lines add up to the first block.** What has no detail gets one line more, after all lines of all models, `not-recorded/<model>`, with `not-recorded` for the band, the settings and `answers`, and its cache write under `cache-write-unknown`. Work it out each time; never keep it.
### What each word means
- **`prompt`:** the band of one answer's input, cache writes and cache reads together. `bands = [100_000, 200_000, 272_000]` in `tokens.toml`, and an edge belongs below: `0-100000`, `100001-200000`, `200001-272000`, `272001-up`. An answer with more than one entry in `usage.iterations`, on any of its lines: `not-recorded`, as the sizes are not known apart. None or no list: one request. A list of limits that is empty, or not whole and rising, may stop the count, in any words of ours that start `not recorded: `.
- **`answers`:** how many answers the line holds.
- **Cache writes:** `usage.cache_creation.ephemeral_5m_input_tokens` and `ephemeral_1h_input_tokens`, highest of an answer's lines, like the four numbers and before the band is chosen. A line where either is not a whole number, or is below nought, gives none. Unless the two add up to `cache_creation_input_tokens`, all of that is `cache-write-unknown`. That is not `part`: no token is missing.
- **Settings:** `speed` (`standard`, `fast`), `tier` from `usage.service_tier` (`standard`, `priority`, `batch`), `place` from `usage.inference_geo` (`global`, `us`, `not_available`, shown with a dash). Missing or null: `not-recorded`. Anything else, of any type: `other`. Never the file's own word. If an answer's lines differ, the first counts, as for its model.
- **Provider:** lines of `type: api-request-route` hold `provider`, but nothing ties one to an answer. Sub-agents' files have none. So, for the whole session and its sub-agents: the one that all such lines name, else `not-recorded`, also if one line names none. Compare them as written, before any becomes `other`: that is one name that is not on the list (today `anthropic`), or no word at all. A `provider` that is missing or null names none. Never taken from the model's name.
- **The reader's module holds its word lists and its five lines.** Another maker's gives the same things, and hands over numbers that do not overlap: if a tool's input holds its cached tokens, the reader takes them out.
### A later count of the same session
- **Two counts' lines are never mixed,** as together they could hold more than the totals. For each model: the lines of the count whose lines hold more tokens in all, the `not-recorded` one left out, and the newer's if equal. *Why:* the newer may have lost files, or be all there is of a session carried on. A count without numbers leaves both blocks as they were. `unknown-model`: always the newer's.
- **An old record has no second block and stays readable.** Nothing is spread over the new fields. Another session's record is never rewritten.
- **A second block is used only if it is in exactly this form,** with `\r\n` read as `\n`, every setting and provider is a word that the reader knows, and no model's lines hold more than its first block. Any band in the right form will do, as the limits may have changed since. If not, only the first block counts, and the row does not say `part` for it.
### The other files
- `test_loop_evidence.py`: `test_the_whole_record_and_table` compares the whole comment, so its record gains the second block. Its table stays. No other test there or of the first version changes. Add tests in process for what coverage cannot see, as the first build did. Show one real record of your own session in the pull request, with no price beside it.
- The how-to page: what the record now holds and what it lacks, how to work out a cost from it, and that no price is kept. `tokens.py`'s docstring: the first version's card is at `d019eac:work/372/card.md`, this one on main.
### Known, and how
- Ran on Claude Code 2.1.358, in my own session: the split always added up, each answer had one step, thinking was within output, one provider was named, and requests fell in more than one band. A sub-agent's cache writes were all of five minutes, the session's own all of an hour. Read on Anthropic's price page, 27 December: 100,000, and that a prompt's size counts what came from the cache. Relayed, from search results that quote Google's and OpenAI's pages, which I could not open: 200,000 and 272,000, and that OpenAI's counts cached input. If a page says otherwise when you build, ask Ryan. Not tried: fast mode, another tier or place, and a second provider in real files; whether `usage.fallback_credit` or `web_fetch_requests` changes a price.
- #452 (PR #459) changes `tokens.py` and `tokens.toml` too. What is written here must be true whichever lands first.
- No test shows that the docs are right, or a real priced bill. The new tests skip Windows, as `gh` is a script there.
