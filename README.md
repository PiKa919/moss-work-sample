# Moss product review · 26 November 2026

Five live browser tasks, synthetic policy indexes, and direct requests to the hosted Inference API. The [one-page review](field-notes.pdf) summarizes the results. Public logs use consistent substitutes for service identifiers and test index names. All times in the JSON logs are UTC. The portal uses India time.

## A completed update can still serve the previous policy

I replaced one return code in a one-document index. After the update job finished, the SDK read back the replacement. A new hosted inference request answered with the old code. Asking a different question with the reply cache off also returned the old code. Most importantly, the hosted moss_search tool returned the old document as the passage it had found. This isolates a stale retrieval result from a model misreading an up-to-date passage.

| Update to the same synthetic index | Last sampled ordinary request with old answer | First sampled ordinary request with new answer |
| --- | ---: | ---: |
| ALD-952 to ALD-6428AB | +1.9 s | +15 s |
| ALD-753D81 to ALD-22FC21 | +30 s | +60 s |

Offsets compare the service's job completion timestamp to the client's request start. They describe the sampled requests. The checks do not establish an exact refresh interval or the state of every server. Both tool replays also returned the updated passage after recovery. A preliminary run had the same stale-answer symptom. A separate fixture update stopped before its first post-update query and is excluded from the table. The replays used a single project and synthetic index. Moss describes asynchronous refresh for SDK-loaded indexes. The hosted grounding guide explains how each request retrieves passages. I found no promise of immediate hosted read-after-write consistency there.

For an app publishing a corrected support policy, return a served index revision with the answer so it can check that the correction is live. A ready-for-inference indication would let the app decide when to publish. [Update 1 and retrieved passages](results/20261126T114753Z-policy-replay.jsonl) · [Update 2 and retrieved passages](results/20261126T115029Z-policy-replay.jsonl) · [Reproduction script](policy_replay.py) · [Moss grounding guide](https://docs.moss.dev/docs/inference/retrieval) · [Moss index refresh guide](https://docs.moss.dev/docs/build/data-hydration-sync)

## Portal

Configure created a project key in place. The Playground answered 17 for 11 pens and 6 pads. Its response included a request ID, a token count and timings. The same ID appeared in Logs & Traces, making it possible to follow a successful call between the two screens. The Playground displayed 72 ms to first token for this request and the trace displayed 46 ms. The two screens could label their timing boundaries.

The error path was harder to follow. The API returned a request ID for both a 400 unknown-model response and a 403 index-name error. The project view showed 29 requests and 0% errors, and the Error filter showed no requests in the last 24 hours. A successful vendor request sent after both errors was already visible. This observation applies to these two rejected inputs at the time of inspection. Showing rejected requests, or explicitly stating when a request is excluded, would help a developer debug from the portal. [Request list](results/portal-requests.txt) · [Error filter](results/portal-errors.txt) · [400 receipt](results/20261126T113422Z-inference.jsonl) · [403 receipt](results/20261126T113653Z-grounding.jsonl)

## Inference API

- **Grounding.** Two fictional products had different return codes and return windows. With identical instructions and question, Fastlane returned UNKNOWN without an index, FIR-814 and 17 days with it, and UNKNOWN again after removing it. The grounded repeat returned the same facts. The repeated plain request reported zero input tokens and the portal labelled it a cache hit. [Fixtures and responses](results/20261126T113653Z-grounding.jsonl)
- **Streaming.** Five unique, sequential prompts against the two-document index produced the exact expected code and a completed event. Client time to first nonempty text delta was 161, 120, 116, 121 and 123 ms in run order. Median 121 ms. Each call used a fresh urllib request and timed from before opening the connection. The portal recorded one retrieval for each and zero reply-cache hits across the five rows. This measures one client, model, tiny index and workload. It establishes neither a production percentile nor the provider's internal latency. [Stream events and usage](results/20261126T113737Z-stream.jsonl) · [Portal traces](results/portal-requests.txt)
- **Model selection.** An unknown model returned a 400 whose recovery text directed the caller to Fastlane or a vendor model with their own key. Google Gemini 3.5 Flash Lite returned the correct answer, 12, with just the Moss project credentials. Include the model-list endpoint and the Moss-credit option in that error. [Model error](results/20261126T113422Z-inference.jsonl) · [Vendor control](results/20261126T113823Z-vendor.jsonl) · [Pricing](https://docs.moss.dev/docs/inference/pricing)

## Tasks API

| Experiment | Observed result |
| --- | --- |
| Same task and idempotency key | HTTP 202, same task ID and replay header. A changed body with that key returned 422. |
| Invalid inputs | A 59-second runtime returned 400 with the 60–7,200-second range. An unknown field returned 400 and named that field. |
| File lifecycle | Listing files immediately after create returned 409. After completion the list returned 200. The downloaded runner PNG matched the listed byte count. |
| Cancellation | The active task first reported running with cancellation requested, then cancelled. Cancelling an already completed task preserved its result. |
| Table extraction | Moss Fast correctly read Wednesday 11:00–13:00 as closed, Friday 15:00–17:00 as open, and returned null for Saturday, which is absent. |
| Missing heading | A required string field and no missing-value instruction led the agent to return the first paragraph. The inspected page contained zero heading elements or ARIA headings. The run completed and passed schema verification. The screenshot shows why the prominent first paragraph was a plausible visual guess. This is an extraction failure under ambiguous instructions. Schema verification checked the declared type as documented. |
| One-cent model budget | Two independent Moss Balanced runs on the same W3C table stopped with budget_exceeded. Model charges alone were $0.024601 and $0.024709. With browser time the recorded totals were $0.024934 and $0.025042. Traffic was still null. The new-task form labelled the field “Spend limit”. Explain in that form that the final in-flight model call can take the total above the entered amount, and that browser costs are separate. |

[Lifecycle requests](results/20261126T113434Z-tasks.jsonl) · [Source DOM](results/example-dom.json) · [Runner screenshot](results/20261126T113434Z-tasks-runner.png) · [Task detail](results/task-detail.txt) · [W3C reference cells](results/w3c-dom.json) · [Table run](results/20261126T113609Z-table.jsonl) · [Cancellation](results/20261126T113618Z-cancel.jsonl) · [Budget run 1](results/20261126T113949Z-budget.jsonl) · [Budget run 2](results/20261126T114047Z-budget.jsonl) · [New-task form](results/portal-new-task.json) · [Spend detail](results/portal-budget.txt) · [Moss limit semantics](https://docs.moss.dev/docs/inference/tasks#set-limits)

The five terminal task records reported **$0.064840 combined** at inspection. Traffic can settle later. This sum covers browser tasks only. The [final portal list](results/portal-tasks-final.txt) showed the same five runs and rounded aggregate spend to $0.06.

## Reproduce

Set MOSS_PROJECT_ID and MOSS_PROJECT_KEY in your environment. The scripts log request bodies, selected response headers and response bodies. They omit authorization headers. Anonymous checks run without credentials. Live runs consume project credits. Each invocation writes a timestamped result in results/.

```sh
python3 check.py anonymous
python3 check.py inference
python3 check.py vendor
python3 check.py tasks
python3 check.py table
python3 check.py cancel
python3 check.py budget
uv run --with 'moss==1.26.0' grounding.py
python3 stream.py
uv run --with 'moss==1.26.0' policy_replay.py
```

The grounding script leaves its two-document index in the project. The stream script uses the most recent index created by that script. The captured index is named review-60423fcd80. For the heading case, inspect the current source and its accessibility headings before scoring a future run. Public page content can change.

The saved runner screenshot is in results/. For a new run, pass its tasks JSONL file to task_screenshot.py during the retention period. The public sample logs contain substituted task IDs.
