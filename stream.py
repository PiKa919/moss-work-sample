"""Measure request-to-first nonempty response.output_text.delta on five sequential grounded calls."""
import json
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

root = Path(__file__).parent / "results"
fixture = json.loads(sorted(root.glob("*-grounding.jsonl"))[-1].read_text().splitlines()[0])
stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
for i in range(5):
    body = {"model": "moss/fastlane-1", "stream": True,
            "input": f"Ticket {uuid.uuid4().hex[:8]}. Return only the return code for the fictional Fjord kit."}
    req = Request("https://inference.moss.dev/v1/responses", data=json.dumps(body).encode(), headers={
        "Content-Type": "application/json", "X-Moss-Indexes": fixture["index"],
        "Authorization": "Bearer " + os.environ["MOSS_PROJECT_ID"] + ":" + os.environ["MOSS_PROJECT_KEY"]})
    row = {"sample": i + 1, "input": body, "index": fixture["index"], "text": "", "events": [],
           "utc": datetime.now(timezone.utc).isoformat()}
    start = time.monotonic()
    try:
        with urlopen(req, timeout=30) as response:
            row["http"] = response.status
            for line in response:
                if not line.startswith(b"data:"):
                    continue
                data = line[5:].strip()
                if data == b"[DONE]":
                    continue
                event = json.loads(data)
                kind = event.get("type")
                row["events"].append(kind)
                if kind == "response.output_text.delta" and event.get("delta"):
                    row.setdefault("first_text_ms", round((time.monotonic() - start) * 1000))
                    row["text"] += event["delta"]
                if kind == "response.completed":
                    row["usage"] = event["response"].get("usage")
                if kind in {"error", "response.failed"}:
                    row["stream_error"] = event
    except (HTTPError, URLError, OSError, ValueError) as error:
        row["error"] = str(error)
    row["total_ms"] = round((time.monotonic() - start) * 1000)
    row["correct"] = row["text"].strip() == "FIR-814"
    with (root / f"{stamp}-stream.jsonl").open("a") as handle:
        handle.write(json.dumps(row) + "\n")
    print(row["sample"], row["text"], row.get("first_text_ms"), row["total_ms"], flush=True)
