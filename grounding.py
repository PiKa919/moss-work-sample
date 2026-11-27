"""Compare identical prompts with and without a small, uniquely named test index."""
import asyncio
import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from moss import DocumentInfo, MossClient
import check


async def main():
    project = os.environ["MOSS_PROJECT_ID"]
    key = os.environ["MOSS_PROJECT_KEY"]
    check.token = project + ":" + key
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    check.log = Path(__file__).parent / "results" / f"{stamp}-grounding.jsonl"
    index = "review-" + uuid.uuid4().hex[:10]
    docs = [
        DocumentInfo(id="fjord", text="For the fictional Fjord kit, the return code is FIR-814 and the return window is 17 days."),
        DocumentInfo(id="dune", text="For the fictional Dune kit, the return code is DUN-227 and the return window is 34 days."),
    ]
    client = MossClient(project, key)
    build = await client.create_index(index, docs, "moss-minilm")
    print("Index build returned", type(build).__name__, flush=True)
    with check.log.open("a") as handle:
        handle.write(json.dumps({"case": "fixture", "index": index, "documents": [d.text for d in docs]}) + "\n")
    prompt = {"model": check.MODEL, "instructions": "Use only supplied reference facts. If any part is missing, reply UNKNOWN.",
              "input": "What return code and number of days apply to the fictional Fjord kit?"}
    for label, name in [("plain-before", None), ("grounded", index), ("plain-after", None),
                        ("grounded-repeat", index), ("unknown-index", index + "-absent")]:
        check.request(label, "/responses", prompt, {"X-Moss-Indexes": name} if name else {})
    # Retain the small fixture so the reviewer can open it in the portal.


if __name__ == "__main__":
    asyncio.run(main())
