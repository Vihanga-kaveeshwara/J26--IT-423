import json, subprocess, time
B="https://comtradeapi.un.org/public/v1/preview/C/M/HS"
rep={"Turkiye":792,"Germany":276,"USA":842,"UK":826,"Japan":392,"Azerbaijan":31,"Chile":152}
for n,c in rep.items():
    for p in ["202601","202606","202609","202610","202611"]:
        time.sleep(5.5)
        for a in range(3):
            r=subprocess.run(["curl","-sS","-m","40",f"{B}?reporterCode={c}&period={p}&partnerCode=144&cmdCode=0902&flowCode=M"],capture_output=True,text=True)
            try: j=json.loads(r.stdout)
            except Exception: j={}
            if "429" in str(j.get("statusCode","")): time.sleep(8); continue
            break
        d=j.get("data"); print(n,p,("n/a" if d is None else (len(d), d[0].get("netWgt") if d else None)),flush=True)
