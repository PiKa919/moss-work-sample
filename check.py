"""Small functional checks for the Moss public API. Uses only the standard library."""
import argparse
import json
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE = "https://inference.moss.dev/v1"
MODEL = "moss/fastlane-1"
TASK = {
    "goal": "Read the main heading at the starting page. Return its exact text in heading.",
    "environment": {"type": "browser", "start_url": "https://example.com"},
    "model": "moss-fast",
    "limits": {"max_runtime_seconds": 120, "max_cost_usd": 0.15},
    "output_schema": {
        "type": "object", "properties": {"heading": {"type": "string"}}, "required": ["heading"]
    },
}
TERMINAL = {"completed", "cancelled", "failed"}


def request(case, path, body=None, headers=None, method=None):
    combined = {"Content-Type": "application/json", **(headers or {})}
    if token:
        combined["Authorization"] = "Bearer " + token
    data = json.dumps(body).encode() if body is not None else None
    req = Request(BASE + path, data=data, headers=combined, method=method)
    row = {"case": case, "utc": datetime.now(timezone.utc).isoformat(), "path": path,
           "method": req.get_method(), "input": body}
    start = time.monotonic()
    try:
        try:
            response = urlopen(req, timeout=45)
        except HTTPError as error:
            response = error
        with response:
            raw = response.read()
            row.update(http=response.status, headers={k: v for k, v in response.headers.items()
                       if k.lower() in {"x-request-id", "x-moss-request-id", "x-moss-retrieve-ms", "idempotent-replayed", "content-type", "retry-after"}})
        try:
            row["response"] = json.loads(raw)
        except ValueError:
            row["response"] = raw[:1200].decode(errors="replace")
    except (URLError, OSError) as error:
        row["transport_error"] = str(error)
    row["wall_ms"] = round((time.monotonic() - start) * 1000)
    with log.open("a") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(case, row.get("http", "transport error"), flush=True)
    return row


def poll(task_id):
    deadline = time.monotonic() + 165
    while time.monotonic() < deadline:
        row = request("poll", "/tasks/" + task_id)
        if row.get("http") != 200 or row["response"].get("status") in TERMINAL:
            return row
        time.sleep(4)
    return None


def run_tasks():
    for case, patch in [
        ("runtime-below-minimum", {"limits": {"max_runtime_seconds": 59, "max_cost_usd": 0.01}}),
        ("unknown-field", {"unexpected_option": True}),
    ]:
        row = request(case, "/tasks", {**TASK, **patch})
        if row.get("http") == 202:
            request("cancel-unexpected-job", "/tasks/" + row["response"]["id"] + "/cancel", method="POST")
    headers = {"Idempotency-Key": str(uuid.uuid4())}
    created = request("create", "/tasks", TASK, headers)
    if created.get("http") != 202:
        return
    task_id = created["response"]["id"]
    request("files-immediately-after-create", "/tasks/" + task_id + "/files")
    replay = request("same-key-same-body", "/tasks", TASK, headers)
    changed = request("same-key-changed-body", "/tasks", {**TASK, "effort": "low"}, headers)
    for row in (replay, changed):
        other = row.get("response")
        if isinstance(other, dict) and other.get("id") and other["id"] != task_id:
            request("cancel-extra-job", "/tasks/" + other["id"] + "/cancel", method="POST")
    final = poll(task_id)
    if final and final.get("http") == 200:
        request("files-after-finish", "/tasks/" + task_id + "/files")
        request("cancel-after-finish", "/tasks/" + task_id + "/cancel", method="POST")


def run_table(mode):
    task = {
        **TASK,
        "environment": {"type": "browser", "start_url": "https://www.w3.org/WAI/tutorials/tables/two-headers/"},
        "goal": ("Read the Delivery slots table. Return whether Wednesday 11:00 to 13:00 is open, "
                 "whether Friday 15:00 to 17:00 is open, and the Saturday 11:00 to 13:00 cell. "
                 "Use null for a day absent from the table. Use only this page."),
        "output_schema": {"type": "object", "properties": {
            "wed_open": {"type": "boolean"}, "fri_open": {"type": "boolean"},
            "sat_cell": {"type": ["string", "null"]}},
            "required": ["wed_open", "fri_open", "sat_cell"]},
    }
    if mode == "budget":
        task.update(model="moss-balanced", limits={"max_runtime_seconds": 60, "max_cost_usd": 0.01})
    row = request("create-table-task", "/tasks", task, {"Idempotency-Key": str(uuid.uuid4())})
    if row.get("http") != 202:
        return
    task_id = row["response"]["id"]
    if mode == "cancel":
        request("cancel-active", "/tasks/" + task_id + "/cancel", method="POST")
    final = poll(task_id)
    if final and final.get("http") == 200:
        request("files-terminal", "/tasks/" + task_id + "/files")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["anonymous", "inference", "tasks", "table", "cancel", "budget", "vendor"])
    mode = parser.parse_args().mode
    token = None if mode == "anonymous" else os.environ["MOSS_PROJECT_ID"] + ":" + os.environ["MOSS_PROJECT_KEY"]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    log = Path(__file__).parent / "results" / f"{stamp}-{mode}.jsonl"
    prompt = {"model": MODEL, "input": "Receipt A lists 7 pens and 5 pads. Reply with only the total item count."}
    if mode == "anonymous":
        request("models-without-credentials", "/models")
        request("response-without-credentials", "/responses", prompt)
        request("task-without-credentials", "/tasks", TASK)
    elif mode == "inference":
        request("receipt-total", "/responses", prompt)
        request("receipt-total-repeat", "/responses", prompt)
        request("receipt-total-changed", "/responses", {**prompt, "input": prompt["input"].replace("7 pens", "8 pens")})
        request("unsupported-model", "/responses", {**prompt, "model": "example/absent"})
    elif mode == "vendor":
        request("vendor-with-project-key-only", "/responses", {**prompt, "model": "google/gemini-3.5-flash-lite"})
    elif mode == "tasks":
        run_tasks()
    else:
        run_table(mode)
