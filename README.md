# contract-diff

Compares two versions of a contract and tells you what changed where it matters: money, percentages, dates, deadlines, who has to do what, and clauses that were added, removed or moved. Spanish first (Panama), English works too.

![Report for the example lease](docs/report.png)

A plain text diff of two contracts is mostly noise. Renumber the clauses and every line changes. Change "deberá" to "podrá" and it is one word in a sea of red. contract-diff pairs the clauses first, then compares the facts inside each pair.

```
pip install -e .
contract-diff old.pdf new.docx -o changes.html
```

Reads `.pdf`, `.docx` and `.txt`. With `pip install -e ".[scans]"` it also reads scans and photos, through [legible](https://github.com/cxnieto/legible): what came back signed can be compared with what was sent. Writes HTML, Markdown or JSON. `--fail-on high` exits with 1 if anything needs review, so it can guard a folder of templates in CI.

### From an assistant

`contract-diff serve` answers over MCP, so you can ask Claude Code or any other client "what changed in the lease, and what should I ask the landlord?":

```
pip install -e ".[mcp]"
claude mcp add contracts -- contract-diff serve path/to/contracts
```

The rules find the changes and the assistant explains them, not the other way around. It can only read contracts inside that folder, and the only thing it writes is the report, always in a new file.

What it reads goes to the model of your assistant. If the contract can't leave your computer, use the command alone.

## What it flags

| Level | When |
|---|---|
| Revisar (review) | an amount, percentage, date or deadline changed; a duty became a permission or a ban; a "no" appeared or disappeared; a duty moved to the other party; renewal, penalty, liability, exclusivity or jurisdiction terms appeared or went away; a clause with money or those terms was added or removed; the amount in words does not match the amount in digits |
| Atención | other clauses added or removed; termination, confidentiality or interest terms changed |
| Menor | only the wording changed, or a clause was renumbered or moved |

Every change shows the clause before and after with the exact words struck out and added.

## How it works

1. **Split** each version into clauses by its own headings: `CLÁUSULA QUINTA`, `SÉPTIMA:`, `Artículo 5`, `5.2`, `Section 3`. With no headings it falls back to paragraphs.
2. **Pair** clauses: identical text first, then same title, then the most similar text (word-level similarity above 0.45). What is left over was added or removed. Pairs that left the longest run in the original order were moved.
3. **Extract facts** from each clause with rules: amounts (`B/. 1,500.00`, `1.500,00`, `$2,000`), percentages, dates in three formats, deadlines (`treinta (30) días hábiles`, and business days are not the same as calendar days), duties (`deberá`, `podrá`, `no podrá`, `shall`), the party in capitals that holds each duty, negations and topics. A number written only in words, `treinta días` or `dos mil balboas`, counts like its digits.
4. **Check** amounts written in words against the digits beside them: `MIL SEISCIENTOS BALBOAS (B/. 1,500.00)` is flagged even if nothing else changed.
5. **Summarize (optional).** `--summary` asks a local model through Ollama for 3 to 6 plain bullets. Each bullet must name a clause that changed and may only use numbers that appear in that clause. Lines that fail are dropped, not shown.

No step needs a network or a model. The summary is the only part that uses one, and it runs locally.

## Results

**Planted changes** (`evals/run_evals.py`, runs in CI): 120 contract pairs. Each pair gets one change that must be caught (new amount, percentage, date, deadline, duty, negation, renewal, added clause or removed clause) and, in 94 of them, noise that must not be flagged (extra spaces and line breaks, all clauses renumbered, two clauses swapped, a synonym).

| | |
|---|---:|
| Material changes caught, on the right clause, with the right reason | 120 of 120 |
| Changes flagged for review that were only noise | 0 |

This set was written by me with the same rules in mind, so a perfect score says the rules do what I meant, not that they cover real contracts. Its first run caught 84 of 120: accented headings such as `SÉPTIMA` were not recognized and swallowed the next clause.

A perfect score hid real gaps. The set only had numbers in digits, so a deadline that went from `treinta días` to `diez días` was reported as a change of wording. A change from business days to calendar days, a repeated amount of which only one changed, and text inserted with the tracked changes of Word were missed too. All four are fixed and have a test.

**The same test on paper** (`evals/scans.py`): 40 pairs in which the new version is printed and scanned, a little crooked and blurry.

| | |
|---|---:|
| Material changes caught | 40 of 40 |
| Changes flagged for review that were only noise | 2 |

The first run had 34 false alarms. Some were words that the reader had joined, "30días". Most were a mistake of this project that had nothing to do with scans: a line that started with "30 días" was taken for the heading of a clause 30. The scans are made by a program, with one font.

**Hand-written hard cases** (`evals/hard_cases.py`, runs in CI): 11 of 11 pass, among them a clause split in two, a deadline moved to another clause, heavy rewording with the same meaning, a duty moved from one party to the other and an amount whose words and digits disagree. One case failed when I wrote it: "tendrá la obligación de" was not read as a duty, so a harmless synonym was flagged. It is in the duty list now.

**Summary with real models** (`evals/llm_summary.py`, GitHub Actions on Ollama, 10 contract pairs):

| Model | Summary lines kept | Dropped by the check |
|---|---:|---:|
| qwen2.5 7B | 23 | 1 |
| qwen2.5 1.5B | 18 | 44 |

The small model mostly put the right change under the wrong clause: the rent increase of clause *segunda* labeled as *[Primera]*. Without the check those lines would read as true. The 7B lines that survived were correct when I read them, but nothing checks whether a line describes its clause well, only that the clause and the numbers exist.

## Limits

- A Word file with tracked changes is read as if they were accepted, and the program says so. Clause numbers that Word generates by itself are not in the text, so those clauses are paired by title and content.
- Rules, not understanding. "Within a reasonable time" replacing "within 30 days" shows up as a removed deadline, but the tool cannot say whether the new text is better or worse for you.
- It does not say which side a change favors. That depends on who you are.
- A scan can have a number read wrong. The program warns about it, and refuses a scan that it reads badly, but compare the amounts with the paper.
- Parties are found by the usual capitalized defined terms (`EL ARRENDATARIO`). Contracts that use plain names miss the "duty moved to the other party" check.
- It supports a lawyer's reading. It is not legal advice.

## Development

```
pip install -e ".[dev]"
ruff check . && ruff format --check . && pytest -q
python evals/run_evals.py && python evals/hard_cases.py
```

## License

MIT
