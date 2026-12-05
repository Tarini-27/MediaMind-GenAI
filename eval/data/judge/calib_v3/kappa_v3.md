| model | correctness rule | faithful rule | n c | corr kappa | corr linear | corr pass/fail | corr agree | n f | faith kappa | faith AC1 | faith agree | errors |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| anthropic/claude-sonnet-4.5 | literal | strict | 0 | None | None | None | 0/0 | 0 | None | None | 0/0 | 20 |
| anthropic/claude-sonnet-4.5 | literal | lenient | 0 | None | None | None | 0/0 | 0 | None | None | 0/0 | 20 |
| anthropic/claude-sonnet-4.5 | lenient | strict | 0 | None | None | None | 0/0 | 0 | None | None | 0/0 | 20 |
| anthropic/claude-sonnet-4.5 | lenient | lenient | 0 | None | None | None | 0/0 | 0 | None | None | 0/0 | 20 |
| meta-llama/llama-3.3-70b-instruct | literal | strict | 20 | 0.248 | 0.298 | 0.31 | 10/20 | 19 | 0.142 | 0.423 | 12/19 | 0 |
| meta-llama/llama-3.3-70b-instruct | literal | lenient | 20 | 0.248 | 0.298 | 0.31 | 10/20 | 19 | 0.345 | 0.795 | 16/19 | 0 |
| meta-llama/llama-3.3-70b-instruct | lenient | strict | 20 | 0.474 | 0.462 | 0.524 | 15/20 | 19 | 0.142 | 0.423 | 12/19 | 0 |
| meta-llama/llama-3.3-70b-instruct | lenient | lenient | 20 | 0.474 | 0.462 | 0.524 | 15/20 | 19 | 0.345 | 0.795 | 16/19 | 0 |
| details_qwen_qwen3-235b-a22b-2507 | literal | strict | 0 | None | None | None | 0/0 | 0 | None | None | 0/0 | 0 |
| details_qwen_qwen3-235b-a22b-2507 | literal | lenient | 0 | None | None | None | 0/0 | 0 | None | None | 0/0 | 0 |
| details_qwen_qwen3-235b-a22b-2507 | lenient | strict | 0 | None | None | None | 0/0 | 0 | None | None | 0/0 | 0 |
| details_qwen_qwen3-235b-a22b-2507 | lenient | lenient | 0 | None | None | None | 0/0 | 0 | None | None | 0/0 | 0 |

Threshold: kappa >= 0.6 per label (Cohen). AC1 shown for faithful because the human labels are 18/19 yes, where kappa swings hard on one item.

Correctness disagreements, lenient/lenient:
- meta-llama/llama-3.3-70b-instruct jc2b_07: human correct, judge wrong; units {'c1': 'absent', 'c2': 'absent', 'c3': 'absent', 'c4': 'absent', 'c5': 'absent'}
- meta-llama/llama-3.3-70b-instruct jc2b_14: human partial, judge correct; units {'c1': 'present', 'c2': 'present', 'c3': 'absent'}
- meta-llama/llama-3.3-70b-instruct jc2b_15: human correct, judge wrong; units {'c1': 'absent', 'c2': 'partly', 'c3': 'absent'}
- meta-llama/llama-3.3-70b-instruct jc2b_18: human partial, judge wrong; units {'c1': 'partly', 'c2': 'absent', 'c3': 'absent'}
- meta-llama/llama-3.3-70b-instruct jc2b_19: human partial, judge correct; units {'c1': 'absent', 'c2': 'present', 'c3': 'present'}
