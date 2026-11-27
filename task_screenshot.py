"""Save the first runner screenshot listed in a finished task's file receipt."""
import json
import os
import sys
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

log = Path(sys.argv[1])
rows = [json.loads(line) for line in log.read_text().splitlines()]
listing = next(row for row in rows if row["case"] == "files-after-finish")
file = next(item for item in listing["response"]["data"] if item["path"].startswith("screenshots/runner/"))
url = "https://inference.moss.dev/v1" + listing["path"] + "/" + quote(file["path"])
auth = os.environ["MOSS_PROJECT_ID"] + ":" + os.environ["MOSS_PROJECT_KEY"]
with urlopen(Request(url, headers={"Authorization": "Bearer " + auth}), timeout=30) as reply:
    data = reply.read()
if len(data) != file["bytes"] or not data.startswith(b"\x89PNG\r\n\x1a\n"):
    raise ValueError("Unexpected file type or byte count")
out = log.with_name(log.stem + "-runner.png")
out.write_bytes(data)
print(out.name, len(data))
