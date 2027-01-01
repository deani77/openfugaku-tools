"""Independent fixture mapping for PR #2045. Not a Rust or hardware test."""
import copy
import json
from pathlib import Path

def resolve(profile, host):
    slot = next((s for s in profile['slots'] if s['controller_id'] == host), None)
    if slot is None:
        return None
    connection = next((s for s in profile['connections'] if s['id'] == slot['detect_connection_id']), None)
    if connection is None:
        raise ValueError('missing connection')
    signals = connection['signals']
    if len(signals) != 1 or signals[0]['kind'] != 'gpio':
        raise ValueError('not one GPIO line')
    port,pin,polarity=(signals[0][key] for key in ('port','pin','active_level'))
    return dict(port=port,pin=pin,active_high=polarity)

def main():
    fixture=json.loads((Path(__file__).parent/'fixtures.json').read_text())
    assert {k:v['base'] for k,v in fixture['hosts'].items()}=={'sd-host-0':0xff9b0000,'sd-host-1':0xff9b4000}
    expected=dict(port=11,pin=12,active_high=False)
    results={}
    for name,profile in fixture['bodies'].items():
        assert profile['soc']=='xp5'
        first,second=(resolve(profile,h) for h in fixture['hosts'])
        assert first==(None if name=='xh2-before' else expected)
        assert second is None
        results[name]=[first,second]
    assert results['xm5']==results['fork-xm5']
    xh2=fixture['bodies']['xh2-after']
    assert [s['label'] for s in xh2['storage_slots'] if s['id']=='sd_card']==['2']
    # Physical slot 2, first emulated SD host, not a CFexpress model.
    assert xh2['slots']==[dict(controller_id='sd-host-0',detect_connection_id='sd-card-detect')]
    malformed=0
    for mod in ('missing','empty','adc','two'):
        p=copy.deepcopy(fixture['bodies']['xm5'])
        c=p['connections'][0]
        if mod=='missing': p['connections'].clear()
        elif mod=='empty': c['signals'].clear()
        elif mod=='adc': c['signals']=[dict(kind='adc',channel=0)]
        elif mod=='two': c['signals']*=2
        try: resolve(p,'sd-host-0')
        except ValueError: malformed+=1
        else: raise AssertionError(mod)
        assert resolve(p,'sd-host-1') is None
    p=copy.deepcopy(fixture['bodies']['xm5']);p['slots'].clear()
    assert all(resolve(p,h) is None for h in fixture['hosts'])
    p=copy.deepcopy(fixture['bodies']['xm5']);p['slots'][0]['controller_id']='sd-host-1'
    assert resolve(p,'sd-host-0') is None and resolve(p,'sd-host-1')==expected
    p=copy.deepcopy(fixture['bodies']['xm5']);p['connections'][0]['signals'][0]['active_level']=True
    assert resolve(p,'sd-host-0')==dict(port=11,pin=12,active_high=True)
    print(json.dumps(dict(profile_host_checks=2*len(results),profiles=results,malformed_connection_rejections=malformed,additional_cases=['no slot','host reassignment','active-high passthrough'],native_rust_test=False),indent=2))
if __name__=='__main__':main()
