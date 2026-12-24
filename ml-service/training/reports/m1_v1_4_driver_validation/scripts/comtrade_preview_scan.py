import json, subprocess, time, sys
B="https://comtradeapi.un.org/public/v1/preview/C/M/HS"
rep={"Russia":643,"Iran":364,"Iraq":368,"Turkiye":792,"UAE":784,"Japan":392,"Azerbaijan":31,"Chile":152,"Libya":434,"Syria":760,"USA":842,"UK":826,"Pakistan":586,"Egypt":818,"Germany":276,"Saudi":682}
periods=["202001","202212","202406","202412","202506","202510"]
out={}
for n,c in rep.items():
    for p in periods:
        time.sleep(5.5)
        for attempt in range(3):
            r=subprocess.run(["curl","-sS","-m","40",f"{B}?reporterCode={c}&period={p}&partnerCode=144&cmdCode=0902&flowCode=M"],capture_output=True,text=True)
            try: j=json.loads(r.stdout); 
            except Exception: j={"error":r.stdout[:80]}
            if "429" in str(j.get("statusCode","")) : time.sleep(8); continue
            break
        d=j.get("data")
        out[(n,p)]=(None if d is None else [(x.get("netWgt"),x.get("primaryValue")) for x in d][:1] if d else [], str(j.get("error") or j.get("message") or "")[:60])
        print(n,p,out[(n,p)],flush=True)
