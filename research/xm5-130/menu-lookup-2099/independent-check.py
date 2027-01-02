import json,pathlib,subprocess,unicodedata,sys,concurrent.futures,hashlib
root=pathlib.Path(__file__).resolve().parent
catalog=root/'public-zh-Hans.json'
script=root/'native/scripts/assets/menu-messages.ts'
locale=json.loads(catalog.read_text())
def norm(s):return ''.join(c for c in unicodedata.normalize('NFKC', s).lower() if not c.isspace())
def run(query=None,source=None,missing=False):
    args=['node',str(script),str(catalog)]
    if source: args+=['--source',str(source)]
    if missing: args+=['--missing']
    if query is not None:args+=[query]
    result=subprocess.run(args,capture_output=True,text=True,timeout=10)
    source_dict=json.loads(source.read_text()) if source else None
    expect=[]
    for k in (source_dict if source_dict is not None else locale):
        tr=locale.get(k,{}).get('message')
        en=source_dict[k]['message'] if source_dict is not None else None
        if missing and tr is not None:continue
        if not any(norm(query or '') in norm(s) for s in (k,en,tr) if s):continue
        row={'key':k,'translation':tr}
        if source_dict is not None:row['english']=en
        expect.append(row)
    assert result.returncode==(0 if expect else 1),(query,result.stderr,result.returncode)
    assert result.stderr=='',(query,result.stderr)
    actual=[json.loads(line) for line in result.stdout.splitlines()]
    assert actual==expect,(query,actual,expect)
    return len(actual)
queries=list(locale)+[norm(v['message']) for v in locale.values() if '\n' in v['message']]
queries += ['取景框','ＦＲＡＭＩＮＧ－ＧＵＩＤＥＬＩＮＥ','not-a-real-menu-key-20270102']
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
    counts=list(ex.map(run,queries))
# Independently constructed subset: existing and missing keys, multiline English, duplicate labels.
selected=list(locale)[::7]
source=root/'synthetic-source.json'
source.write_text(json.dumps({**{k:{'message':'SYNTHETIC SOURCE '+k} for k in selected},'test/missing-one.label':{'message':'FILM\nSIMULATION'},'test/missing-two.label':{'message':'FOCUS MODE'}},ensure_ascii=False))
scope=[('synthetic source',False),('film simulation',False),(None,True),('film simulation',True),('not-found',True),('取景框',False)]
for q,m in scope:run(q,source,m)
print(json.dumps({'public_catalog_commit':'adb5a7ef764d27bf8642edec9625536315c9e0e0','catalog_sha256':hashlib.sha256(catalog.read_bytes()).hexdigest(),'keys':len(locale),'real_catalog_queries':len(queries),'multiline_queries':10,'synthetic_source_checks':len(scope),'matching_rows_checked':sum(counts),'result':'pass'},indent=2))
