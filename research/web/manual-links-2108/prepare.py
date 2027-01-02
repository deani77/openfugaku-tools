"""Extract the exact tested component and the public fixture from a local PR checkout."""
import argparse, hashlib, json, pathlib, re
a=argparse.ArgumentParser()
a.add_argument("checkout", type=pathlib.Path)
args=a.parse_args()
def read_blob(path, sha):
    raw=path.read_bytes()
    assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==sha, f"Wrong blob: {path}"
    return raw.decode()
src=read_blob(args.checkout/"apps/web/src/docs/ManualFeature.tsx","91f47b564b1d0013d4f454de1e6674ad8423a3ea")
data=read_blob(args.checkout/"apps/web/src/docs/manual.generated.json","e2fff1dc14fcf60f20fafe7a5f0abd48fca032e8")
component=re.search(r"function OtherCameras[\s\S]*?(?=export function ManualFeature)",src)[0]
old="  onSettled(() => {\n    setLinked(decodeURIComponent(location.hash.slice(1)));\n  });"
new="""  const syncLinked = () => {
    try {
      setLinked(decodeURIComponent(location.hash.slice(1)));
    } catch {
      setLinked('');
    }
  };
  onSettled(() => {
    syncLinked();
    window.addEventListener('hashchange', syncLinked);
  });
  onCleanup(() => window.removeEventListener('hashchange', syncLinked));"""
assert component.count(old)==1
pathlib.Path("baseline.txt").write_text(component)
pathlib.Path("candidate.txt").write_text(component.replace(old,new))
sections=[s for s in json.loads(data)["pages"]["grain-effect-and-clarity"]["sections"] if s["cameras"] and "X-E5" not in s["cameras"]]
assert [s["anchor"] for s in sections]==["shooting-menu--clarity"]
pathlib.Path("sections.json").write_text(json.dumps(sections))
