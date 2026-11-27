"""Check that truncation and a response schema survive a repeated request."""
from datetime import datetime, timezone
import os
from pathlib import Path
import check

check.token = os.environ["MOSS_PROJECT_ID"] + ":" + os.environ["MOSS_PROJECT_KEY"]
check.log = Path(__file__).parent / "results" / f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-formats.jsonl"
prompt = {"model":check.MODEL, "input":"List the first 15 months starting in January 2026, one per line. Include the year each time."}
for i in (1, 2):
    check.request(f"cap-repeat-{i}", "/responses", {**prompt,"max_output_tokens":3})
check.request("cap-raised", "/responses", {**prompt,"max_output_tokens":180})
prompt = {"model":check.MODEL, "input":"Order D8 was delivered. There are 23 items. Extract the number of items."}
for field in ["units_in_box","item_count","units_in_box"]:
    fmt = {"type":"json_schema","name":"order_count","strict":True,
           "schema":{"type":"object","properties":{field:{"type":"integer"}},"required":[field],"additionalProperties":False}}
    check.request("schema-"+field,"/responses",{**prompt,"text":{"format":fmt}})
