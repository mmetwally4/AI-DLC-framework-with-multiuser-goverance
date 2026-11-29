import argparse,json,re,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parent
L=json.loads((ROOT/"framework/lifecycle.json").read_text())
F=["product/decisions","specifications/business","specifications/functional","specifications/non-functional","architecture/decisions","architecture/diagrams","design/api","design/events","design/data","planning","evidence/security","evidence/testing","evidence/performance","evidence/cost","evidence/release","lifecycle/approvals"]
def init(path,name=None,ide="kiro"):
 from server import FRAMEWORK_VERSION, project_adapter
 p=Path(path).resolve(); p.mkdir(parents=True,exist_ok=True)
 for f in F:(p/"ai-dlc"/f).mkdir(parents=True,exist_ok=True)
 sf=p/"ai-dlc/lifecycle/lifecycle-state.json"
 if not sf.exists():
  st={"projectId":re.sub(r"[^a-z0-9]+","-", (name or p.name).lower()).strip("-"),"name":name or p.name,"frameworkVersion":FRAMEWORK_VERSION,"mode":"local-sandbox","currentStage":"business-intent","stages":{x["id"]:{"status":"not-started"} for x in L["stages"]}}
  sf.write_text(json.dumps(st,indent=2))
 project_adapter(p,ide)
 print("AI-DLC initialized:",p)
ap=argparse.ArgumentParser();sub=ap.add_subparsers(dest="cmd",required=True);i=sub.add_parser("init");i.add_argument("folder");i.add_argument("--name");i.add_argument("--ide",choices=["kiro","vscode-copilot","vscode-codex","vscode-both","both","all"],default="kiro");a=ap.parse_args()
if a.cmd=="init":init(a.folder,a.name,a.ide)
