"""Compare a completed upsert against hosted retrieval and a fresh cloud document read."""
import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
from uuid import uuid4
from moss import DocumentInfo, MossClient, MutationOptions, JobStatus
import check


def utc():
    return datetime.now(timezone.utc)


def record(**fields):
    with check.log.open("a") as fp:
        fp.write(json.dumps({"utc": utc().isoformat(), **fields}, default=str) + "\n")


def answer(index, question, case, tool=False):
    prompt = {"model": check.MODEL, "instructions": "Use only the supplied policy. Return only its return code, or UNKNOWN if absent.",
              "input": question}
    headers = {"X-Moss-Cache": "off"}
    if tool:
        prompt["tools"] = [{"type": "moss_search", "indexes": [index], "top_k": 1}]
        prompt["tool_choice"] = {"type": "function", "name": "moss_search"}
    else:
        headers["X-Moss-Indexes"] = index
    row = check.request(case, "/responses", prompt, headers)
    items = row.get("response", {}).get("output", [])
    return " ".join(part.get("text", "") for item in items for part in item.get("content", []))


async def main():
    pid, key = os.environ["MOSS_PROJECT_ID"], os.environ["MOSS_PROJECT_KEY"]
    client = MossClient(pid, key)
    check.token = pid + ":" + key
    check.log = Path(__file__).parent / "results" / f"{utc():%Y%m%dT%H%M%SZ}-policy-replay.jsonl"
    question = "What is the return authorization code for the Alder kit?"
    if len(sys.argv) == 2:
        index = sys.argv[1]
        docs = await client.get_docs(index)
        record(case="existing-index", index=index, documents=[d.text for d in docs])
        answer(index, question, "follow-up")
        answer(index, question, "follow-up-tool", tool=True)
        return
    index = "review-policy-" + uuid4().hex[:8]
    old, new = ["ALD-" + uuid4().hex[:6].upper() for _ in range(2)]
    def doc(code):
        return DocumentInfo(id="returns", text=f"The Alder kit return authorization code is {code}.")
    if len(sys.argv) == 3 and sys.argv[1] == "--update-fixture":
        index = sys.argv[2]
        if not index.startswith("review-policy-"):
            raise ValueError("Expected a dedicated review-policy fixture")
        old_docs = await client.get_docs(index)
        assert len(old_docs) == 1 and old_docs[0].id == "returns"
        old = old_docs[0].text.split()[-1].rstrip(".")
    else:
        await client.create_index(index, [doc(old)], "moss-minilm")
    record(case="setup", index=index, previous=old, expected=new, reply_cache="off")
    answer(index, question, "warm-before")
    mutation = await client.add_docs(index, [doc(new)], MutationOptions(upsert=True))
    job = await client.wait_for_job(mutation.job_id)
    docs = await client.get_docs(index)
    completed = job.completed_at
    record(case="update", job=job.job_id, status=job.status.value, completed=completed,
           index_version=(await client.get_index(index)).version, documents=[d.text for d in docs])
    assert job.status.value == JobStatus.COMPLETED
    assert [d.text for d in docs] == [doc(new).text]
    for target in [0, 5, 15, 30, 60, 120]:
        t = datetime.fromisoformat(str(completed).replace("Z", "+00:00"))
        await asyncio.sleep(max(0, target - (utc() - t).total_seconds()))
        result = answer(index, question, f"post-update-{target}")
        if target == 0:
            answer(index, "Read the indexed Alder return policy. Which authorization code does it specify?", "fresh-wording")
            answer(index, question, "first-passage", tool=True)
        if new in result and old not in result:
            answer(index, question, "current-passage", tool=True)
            break


if __name__ == "__main__":
    asyncio.run(main())
