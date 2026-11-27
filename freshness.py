"""Check a synthetic policy before and after an in-place document update."""
import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from uuid import uuid4
from moss import DocumentInfo, MossClient, MutationOptions
import check


async def main():
    pid, key = os.environ["MOSS_PROJECT_ID"], os.environ["MOSS_PROJECT_KEY"]
    client = MossClient(pid, key)
    check.token = pid + ":" + key
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    check.log = Path(__file__).parent / "results" / f"{stamp}-freshness.jsonl"
    index = "review-policy-" + uuid4().hex[:8]
    def doc(code):
        return DocumentInfo(id="returns", text=f"The Alder kit return authorization code is {code}.")
    await client.create_index(index, [doc("ALD-731")], "moss-minilm")
    for phase in ["before", "after"]:
        if phase == "after":
            await client.add_docs(index, [doc("ALD-952")], MutationOptions(upsert=True))
        docs = await client.get_docs(index)
        with check.log.open("a") as fp:
            fp.write(json.dumps({"phase":phase,"index":index,"stored":[d.text for d in docs]}) + "\n")
        prompt = {"model":check.MODEL, "input":"What is the Alder kit return authorization code? Reply with the code only."}
        check.request(phase, "/responses", prompt, {"X-Moss-Indexes":index})

if __name__ == "__main__":
    asyncio.run(main())
