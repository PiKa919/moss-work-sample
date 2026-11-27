"""Compare structured results with upfront retrieval versus the hosted search tool."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import check

index = sys.argv[1]
check.token = os.environ["MOSS_PROJECT_ID"] + ":" + os.environ["MOSS_PROJECT_KEY"]
check.log = Path(__file__).parent / "results" / f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-search-format.jsonl"
schema = {"type":"object","properties":{"return_code":{"type":"string"}},"required":["return_code"],"additionalProperties":False}
fmt = {"type":"json_schema","name":"return_policy","strict":True,"schema":schema}
for path in ["/responses","/chat/completions"]:
    question = "What is the Alder kit return authorization code? Use the indexed policy."
    for tool in [False, True]:
        headers = {"X-Moss-Cache":"off"}
        body = {"model":check.MODEL}
        if path == "/responses":
            body.update(input=question,text={"format":fmt})
        else:
            body.update(messages=[{"role":"user","content":question}], response_format={"type":"json_schema","json_schema":{k:v for k,v in fmt.items() if k!="type"}})
        if tool:
            body.update(tools=[{"type":"moss_search","indexes":[index],"top_k":1}])
            body["tool_choice"] = {"type":"function","name":"moss_search"} if path=="/responses" else {"type":"function","function":{"name":"moss_search"}}
        else:
            headers["X-Moss-Indexes"]=index
        r = check.request("hosted-tool" if tool else "upfront",path,body,headers)
        data=r.get("response",{})
        if "choices" in data:
            output=data["choices"][0]["message"]["content"]
        else:
            output="".join(part["text"] for item in data.get("output",[]) for part in item.get("content",[]) if part["type"]=="output_text")
        print(path,repr(output),data.get("error"),flush=True)
