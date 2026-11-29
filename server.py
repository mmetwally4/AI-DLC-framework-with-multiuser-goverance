from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse,parse_qs
from functools import wraps
from uuid import uuid4
import json,re,webbrowser,threading,sys,shutil,time,datetime,hashlib,tempfile
import base64
import binascii

R=Path(__file__).resolve().parent; U=R/'ui'; D=R/'data/projects'; P=R/'projects'
D.mkdir(parents=True,exist_ok=True); P.mkdir(parents=True,exist_ok=True)
L=json.loads((R/'framework/lifecycle.json').read_text()); REG=json.loads((R/'framework/registry.json').read_text())
PROFILES=json.loads((R/'framework/workflow-profiles.json').read_text())
UF=R/'data/users.json'; AF=R/'data/audit.json'
cfg={'host':'127.0.0.1','port':8766,'open_browser':True}; cp=R/'config.json'
if cp.exists(): cfg.update(json.loads(cp.read_text()))
HOST=str(cfg['host']); PORT=int(cfg['port']); URL=f'http://{HOST}:{PORT}'
FRAMEWORK_VERSION = re.search(r'\bv(\d+\.\d+\.\d+)', (R/'VERSION.txt').read_text(encoding='utf-8')).group(1)
IDE_ADAPTERS = {'kiro', 'vscode-copilot', 'vscode-codex', 'vscode-claude', 'both', 'all', 'vscode-both'}
WORKSPACE_LOCK = threading.RLock()
INTENT_ATTACHMENT_TYPES = {'.pdf', '.docx', '.pptx', '.xlsx', '.txt', '.md', '.csv'}
INTENT_ATTACHMENT_LIMIT = 10 * 1024 * 1024
INTENT_ATTACHMENT_FOLDER = 'product/intent-attachments'


def workspace_transaction(function):
    @wraps(function)
    def run(*args, **kwargs):
        with WORKSPACE_LOCK:
            return function(*args, **kwargs)
    return run
FS=['product/decisions','specifications/business','specifications/functional','specifications/non-functional','architecture/decisions','architecture/diagrams','design/api','design/events','design/data','planning','evidence/security','evidence/testing','evidence/performance','evidence/cost','evidence/release','lifecycle/approvals','lifecycle/exceptions']
ROLE_FOR_STAGE={'business-intent':'product-owner','requirements':'product-owner','architecture-hld':'architect','sast-code-quality':'security-architect','dependency-vulnerabilities':'security-architect','iac-cloud-security':'security-architect','artifact-container-scan':'security-architect','dast-pentest':'security-architect','consolidated-quality-gate':'test-quality','production-deploy':'release-manager'}
ROLE_LABEL={'product-owner':'Product Owner','architect':'Architect','security-architect':'Security Architect','test-quality':'Test / Quality','release-manager':'Release Manager'}
ROLE_FOR_STAGE['delivery-planning'] = 'test-quality'
ROLE_FOR_STAGE['detailed-design'] = 'architect'
ROLE_FOR_STAGE['code-review'] = 'project-admin'
ROLE_FOR_STAGE['code'] = 'developer'
ROLE_LABEL['developer'] = 'Developer'
TEST_STAGES = {'unit-component-test', 'integration-contract-test'}
AUTOMATED_STAGES = TEST_STAGES
CODE_SMOKE_EVIDENCE = 'evidence/code/smoke-test.md'
DEFAULT_CONNECTOR_STAGES = ('build-artifact', 'sast-code-quality')
CONNECTOR_FIELDS = ('transport', 'provider', 'connection', 'target', 'trigger', 'result', 'credentialRef', 'owner')
PLANNING_REVIEW_FILES = (
    'planning/tasks.md',
    'planning/dependencies.md',
    'planning/test-plan.md',
    'planning/test-cases/functional.md',
    'planning/test-cases/unit-component.md',
    'planning/test-cases/integration-contract.md',
)
STAGE_DOCUMENT_PATTERNS = {
    'business-intent': ('product/product-intent.md', 'product/decisions/*.md'),
    'business-reverse-engineering': ('specifications/business/current-state.md',),
    'technical-reverse-engineering': ('architecture/current-state.md', 'architecture/impact-analysis.md'),
    'retro-documentation': ('specifications/business/current-state.md', 'architecture/current-state.md'),
    'requirements': ('specifications/**/*.md', 'product/decisions/PDR-*.md'),
    'architecture-hld': ('architecture/architecture.md', 'architecture/decision-coverage.json',
                         'architecture/decisions/*.md', 'architecture/diagrams/**/*.md'),
    'detailed-design': ('design/**/*.md', 'design/diagram-coverage.json', 'design/ui/design-tokens.json'),
    'delivery-planning': ('planning/**/*.md',),
    'unit-component-test': ('evidence/testing/unit*.md',),
    'integration-contract-test': ('evidence/testing/integration*.md', 'evidence/testing/contract*.md'),
    'performance-test': ('evidence/performance/**/*.md',),
    'cost-resource-validation': ('evidence/cost/**/*.md',),
    'production-deploy': ('evidence/release/**/*.md',),
}

def now(): return datetime.datetime.now().astimezone().isoformat(timespec='seconds')
def slug(s): return re.sub(r'[^a-z0-9]+','-',s.lower()).strip('-')
def readj(f,default):
    try:return json.loads(Path(f).read_text())
    except:return default

def users(): return readj(UF,{'roles':[],'users':[]})
def save_users(x): UF.write_text(json.dumps(x,indent=2))
def audit(actor,action,project='',detail=''):
    a=readj(AF,[]); a.insert(0,{'timestamp':now(),'actor':actor or 'system','action':action,'project':project,'detail':detail}); AF.write_text(json.dumps(a[:1000],indent=2))
def roledef(rid): return next((r for r in users()['roles'] if r['id']==rid),None)
def user(uid): return next((u for u in users()['users'] if u['id']==uid and u.get('enabled',True)),None)
def global_roles(uid):
    u=user(uid); return u.get('globalRoles',[]) if u else []
def project_roles(uid,pid):
    u=user(uid); return u.get('memberships',{}).get(pid,[]) if u else []
def is_admin(uid): return 'platform-admin' in global_roles(uid)
def can_see(uid,pid): return bool(user(uid)) and (is_admin(uid) or bool(project_roles(uid,pid)))
def has_role(uid,pid,rid): return is_admin(uid) or rid in project_roles(uid,pid) or rid in global_roles(uid)
def has_perm(uid,pid,perm):
    if is_admin(uid): return True
    for rid in global_roles(uid)+project_roles(uid,pid):
        rd=roledef(rid)
        if rd and ('*' in rd.get('permissions',[]) or perm in rd.get('permissions',[])): return True
    return False

def kiro(q):
    for d in [q/'.kiro/steering',q/'.kiro/agents',q/'.kiro/skills']: d.mkdir(parents=True,exist_ok=True)
    core='# AI-DLC Core Steering\n'
    for f in sorted((R/'framework/core').glob('*.md')): core+='\n## '+f.name+'\n'+f.read_text()+'\n'
    for f in sorted((R/'framework/governance').glob('*.md')): core+='\n## '+f.name+'\n'+f.read_text()+'\n'
    core+='\n## Identity and authorization\n'+(R/'framework/identity/identity-authorization.md').read_text()
    (q/'.kiro/steering/ai-dlc-core.md').write_text(core)
    orch='# AI-DLC Orchestration Steering\n'
    for f in sorted((R/'framework/orchestration').glob('*.md')): orch+='\n## '+f.name+'\n'+f.read_text()+'\n'
    orch+='\n## Policy registry\n'+(R/'framework/policy-registry.json').read_text()
    orch+='\n\n## v0.8 approval rule\nWhen a stage requires human approval, set it to in-review and stop. Approval is authoritative only when recorded through Control Tower. Re-read lifecycle state before continuing.\n'
    (q/'.kiro/steering/ai-dlc-orchestration-policy.md').write_text(orch)
    for d in (R/'framework/agents').iterdir():
        if d.is_dir() and (d/'AGENT.md').exists(): shutil.copy2(d/'AGENT.md',q/'.kiro/agents'/(d.name+'.md'))
    for d in (R/'framework/skills').iterdir():
        if d.is_dir() and (d/'SKILL.md').exists():
            t=q/'.kiro/skills'/d.name; t.mkdir(parents=True,exist_ok=True); shutil.copy2(d/'SKILL.md',t/'SKILL.md')

def vscode(q):
    """Project-scoped Copilot projection. AI-DLC state/approvals remain Control Tower-owned."""
    gh=q/'.github'; (gh/'agents').mkdir(parents=True,exist_ok=True)
    (gh/'instructions').mkdir(parents=True,exist_ok=True)
    (gh/'prompts').mkdir(parents=True,exist_ok=True)
    (q/'.vscode').mkdir(parents=True,exist_ok=True)
    core=['# AI-DLC framework instructions (VS Code + GitHub Copilot)',
          'Use the project ai-dlc/ directory as the source of truth for lifecycle artifacts and state.',
          'The AI-DLC Control Tower is the authority for human approval and governed progression.',
          'Never mark a human approval as granted or bypass required checks.',
          'For a stage requiring approval, write evidence, mark in-review, stop, and request approval in Control Tower.',
          'After an approval, reread ai-dlc/lifecycle/lifecycle-state.json before continuing.',
          'Do not confuse generating text with verified tests, security scans or deployments.',
          'Select applicable stages from the workflow profile; do not treat all 24 as mandatory sequential steps.',
          'Use relevant instructions, agent contracts and skill documents from this project.',
          '']
    for folder in ('core','governance','identity','orchestration'):
        for f in sorted((R/'framework'/folder).glob('*.md')):
            core.extend(['## '+f.name, f.read_text(), ''])
    (gh/'copilot-instructions.md').write_text('\n'.join(core),encoding='utf-8')
    (q/'AGENTS.md').write_text('# AI-DLC project\n\nRead `.github/copilot-instructions.md` and the current `ai-dlc/lifecycle/lifecycle-state.json` before starting. Human decisions are recorded only by Control Tower.\n',encoding='utf-8')
    for d in sorted((R/'framework/agents').iterdir()):
        if not d.is_dir() or not (d/'AGENT.md').exists():continue
        content=(d/'AGENT.md').read_text()
        (gh/'agents'/(d.name+'.agent.md')).write_text('---\nname: '+d.name+'\ndescription: AI-DLC '+d.name.replace('-',' ')+' specialist; governed by project lifecycle state\n---\n\n'+content+'\n\nRead `.github/copilot-instructions.md`; do not self-approve.\n',encoding='utf-8')
    skills=q/'.github'/'skills'
    for d in sorted((R/'framework/skills').iterdir()):
        if d.is_dir() and (d/'SKILL.md').exists():
            target=skills/d.name;target.mkdir(parents=True,exist_ok=True)
            shutil.copy2(d/'SKILL.md',target/'SKILL.md')
    (gh/'prompts'/'ai-dlc-start.prompt.md').write_text('---\ndescription: Start or resume the governed AI-DLC lifecycle\n---\nRead `.github/copilot-instructions.md`, `AGENTS.md` and `ai-dlc/lifecycle/lifecycle-state.json`. Identify current applicable stage, required artifacts, specialist agent and governance gates. Ask for missing business information; do not jump to coding or self-approve.\n',encoding='utf-8')
    (q/'.vscode'/'settings.json').write_text(json.dumps({'chat.agent.enabled':True},indent=2)+'\n',encoding='utf-8')
    (q/'VSCODE-COPILOT-START.md').write_text('# Start in VS Code + GitHub Copilot\n\n1. Open this project folder in VS Code (not the framework root).\n2. Install and sign in to GitHub Copilot Chat, and select Agent mode.\n3. Use `/ai-dlc-start` if the prompt is available, or ask Copilot to read `.github/copilot-instructions.md` and `ai-dlc/lifecycle/lifecycle-state.json`.\n4. Ask Copilot to work on the current applicable stage using the appropriate `.github/agents/*.agent.md` and `.github/skills/*/SKILL.md` definitions.\n5. For human gates, stop at `in-review` and use the Control Tower. Resume only after approval and rereading state.\n\n**Prototype boundary:** Copilot reads and writes local files; this adapter does not implement autonomous multi-agent execution, secure server-side tool invocation, or automatic stage orchestration. Copilot agent/skill support depends on the installed extension version.\n',encoding='utf-8')

def project_assistant_skills(skills, instructions):
    for d in sorted((R/'framework/agents').iterdir()):
        if d.is_dir() and (d/'AGENT.md').exists():
            target=skills/('agent-'+d.name);target.mkdir(parents=True,exist_ok=True)
            content=(d/'AGENT.md').read_text(encoding='utf-8')
            (target/'SKILL.md').write_text('---\nname: agent-'+d.name+'\ndescription: AI-DLC '+d.name.replace('-',' ')+' specialist contract for governed lifecycle work\n---\n\n'+content+'\n\nRespect '+instructions+' and the Control Tower approval rules.\n',encoding='utf-8')
    for d in sorted((R/'framework/skills').iterdir()):
        if d.is_dir() and (d/'SKILL.md').exists():
            target=skills/d.name;target.mkdir(parents=True,exist_ok=True)
            shutil.copy2(d/'SKILL.md',target/'SKILL.md')

def project_framework_guidance(q):
    guide = q / 'ai-dlc/framework-guidance'
    paths = []
    for folder in ('core', 'governance', 'identity', 'orchestration'):
        for source in sorted((R / 'framework' / folder).glob('*.md')):
            target = guide / folder / source.name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            paths.append(target)
    return paths


def codex(q):
    """VS Code + Codex adapter: AGENTS.md and reusable Codex skills, no autonomous gate bypass."""
    skills=q/'.agents'/'skills'
    skills.mkdir(parents=True,exist_ok=True)
    core=['# AI-DLC Project — Codex Instructions',
          '', f'This repository uses AI-DLC Framework v{FRAMEWORK_VERSION}. Before making changes:',
          '1. Read `ai-dlc/lifecycle/lifecycle-state.json` and `ai-dlc/lifecycle/lifecycle-plan.json`.',
          '2. Read the applicable framework guidance in `ai-dlc/framework-guidance/`.',
          '3. Determine the current applicable stage and its expected deliverables; do not skip to coding.',
          '4. Use specialist agent contracts and skills in `.agents/skills/` as appropriate.',
          '5. Keep requirements, decisions, designs, implementation and evidence traceable.',
          '', '## Governance — mandatory',
          '- The AI-DLC Control Tower is the authoritative system for human approval.',
          '- Never grant or forge an approval, waive a gate, or claim a test/scan/deployment succeeded without evidence.',
          '- When human approval is needed, prepare evidence and request review through the Control Tower; stop.',
          '- After approval, reread the lifecycle state before proceeding.',
          '- Apply the workflow profile; all 24 reference stages are not automatically mandatory.',
          '- Do not expose credentials or run unapproved destructive operations.',
          '', '## Reference material']
    core.extend(f'- `{path.relative_to(q).as_posix()}`' for path in project_framework_guidance(q))
    project_assistant_skills(skills, 'AGENTS.md')
    existing=q/'AGENTS.md'
    if existing.exists():
        core=['# AI-DLC — Codex adapter\n\n'+ '\n'.join(core[2:])+'\n\n## Copilot coexistence\nCopilot-specific instructions remain in `.github/copilot-instructions.md`.\n']
    existing.write_text('\n'.join(core)+'\n',encoding='utf-8')
    (q/'VSCODE-CODEX-START.md').write_text("""# Start in VS Code + OpenAI Codex

1. Open this generated project folder in Visual Studio Code.
2. Install the official OpenAI Codex extension and sign in with an eligible ChatGPT account or supported API credentials, as applicable.
3. Open the Codex panel and start with: **Read `AGENTS.md`, `ai-dlc/lifecycle/lifecycle-state.json`, and the workflow plan. Read the approved `ai-dlc/product/product-intent.md` and the corresponding approval under `ai-dlc/lifecycle/approvals/` first. Identify the current stage and ask only for missing information. Do not bypass Control Tower approval gates.**
4. Codex can use the repository instructions and specialist skill documents under `.agents/skills/`.
5. For a human gate, prepare artifacts/evidence, request approval in the Control Tower, and stop. Reread state after approval.

**Scope:** This adapter provides repository instructions, skills, and lifecycle artifacts. It does not automatically connect Codex to the Control Tower API or run the full 24-stage lifecycle autonomously. Codex access and extension availability depend on your account and environment.
""",encoding='utf-8')

def claude(q):
    """Project Claude Code instructions and skills into the workspace."""
    adapter = R / 'framework/adapters/vscode-claude'
    shutil.copy2(adapter / 'CLAUDE.md', q / 'CLAUDE.md')
    shutil.copy2(adapter / 'README.md', q / 'VSCODE-CLAUDE-START.md')
    project_framework_guidance(q)
    project_assistant_skills(q / '.claude/skills', 'CLAUDE.md')


def project_adapter(q,ide):
    if ide=='kiro':kiro(q)
    elif ide=='vscode-copilot':vscode(q)
    elif ide=='vscode-codex':codex(q)
    elif ide=='vscode-claude':claude(q)
    elif ide=='both':kiro(q);vscode(q)
    elif ide=='all':kiro(q);vscode(q);codex(q)
    elif ide=='vscode-both':vscode(q);codex(q)
    else:raise ValueError('Unsupported IDE adapter')
    branding_template = q / 'ai-dlc/framework-guidance/templates/ui-branding-template.md'
    branding_template.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(R / 'framework/templates/ui-branding-template.md', branding_template)
    registry = readj(R / 'framework/policy-registry.json', {})
    guidance = q / 'ai-dlc/framework-guidance'
    for policy in registry.get('policies', []):
        source = R / policy['file']
        relative = Path(policy['file']).relative_to('framework')
        target = guidance / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        policy['file'] = target.relative_to(q).as_posix()
    replace_json(guidance / 'policy-registry.json', registry)

def profile_defaults(profile):
    p=next((x for x in PROFILES['profiles'] if x['id']==profile),None); return (p or {}).get('defaults',{})


def registration(pid):
    if not isinstance(pid, str) or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', pid):
        raise ValueError('Invalid project ID')
    file = D / f'{pid}.json'
    if not file.is_file():
        raise ValueError('Project not found')
    return readj(file, {})


def workspace_path(pid, record=None):
    record = registration(pid) if record is None else record
    path = Path(record.get('workspacePath') or P.resolve() / pid)
    if path != path.resolve():
        raise ValueError('Workspace path changed or uses a redirected folder')
    return path


def local_folder(value):
    if HOST not in ('127.0.0.1', '::1', 'localhost'):
        raise ValueError('External folders require a loopback Control Tower')
    if not isinstance(value, str) or not value.strip():
        raise ValueError('Enter an absolute folder path')
    path = Path(value.strip()).expanduser()
    if not path.is_absolute() or not path.is_dir():
        raise ValueError('Enter the absolute path of an existing folder on the Control Tower machine')
    return path.resolve()


def check_workspace_available(path):
    for file in D.glob('*.json'):
        record = readj(file, {})
        current = Path(record.get('workspacePath') or P / file.stem).resolve()
        if path == current or path.is_relative_to(current) or current.is_relative_to(path):
            raise ValueError('This folder overlaps a registered project')


def replace_file(path, content):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(content)
        for delay in (0.05, 0.15, 0.35, None):
            try:
                temporary.replace(path)
                break
            except PermissionError as error:
                if delay is None or getattr(error, 'winerror', None) not in (5, 32, 33):
                    raise
                time.sleep(delay)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def replace_json(path, data):
    replace_file(path, json.dumps(data, indent=2).encode('utf-8'))


def save_state(pid, state):
    path = workspace_path(pid, state)
    projection = {key: value for key, value in state.items()
                  if key not in ('workspacePath', 'externalWorkspace', 'importedHistory',
                                 'importedLifecycle', 'historicalApprovalIds', 'reviewRequests',
                                 'importReviewStages', 'importResumedAt', 'supersededApprovalIds',
                                 'stageConnectors', 'adrReviews', 'holdResponses', 'enterpriseStandards',
                                 'reopenedStage')}
    target = path / 'ai-dlc/lifecycle/lifecycle-state.json'
    if target.resolve() != target:
        raise ValueError('Lifecycle state uses a redirected path')
    replace_json(target, projection)
    replace_json(D / f'{pid}.json', state)


def decode_intent_attachments(attachments):
    if not isinstance(attachments, list) or len(attachments) > 5:
        raise ValueError('Select up to five Business Intent documents')
    files = []
    total = 0
    for index, attachment in enumerate(attachments, 1):
        if not isinstance(attachment, dict):
            raise ValueError('Invalid Business Intent document')
        name = attachment.get('name', '')
        payload = attachment.get('content', '')
        if not isinstance(name, str) or not isinstance(payload, str):
            raise ValueError('Invalid Business Intent document')
        suffix = Path(name).suffix.lower()
        if suffix not in INTENT_ATTACHMENT_TYPES:
            raise ValueError('Supported documents are PDF, DOCX, PPTX, XLSX, TXT, Markdown, and CSV')
        try:
            content = base64.b64decode(payload, validate=True)
        except (ValueError, binascii.Error):
            raise ValueError('Invalid Business Intent document encoding') from None
        total += len(content)
        if not content or total > INTENT_ATTACHMENT_LIMIT:
            raise ValueError('Documents must be nonempty and total at most 10 MiB')
        label = slug(Path(name).stem)[:80] or 'document'
        files.append((f'{index:02d}-{label}{suffix}', content))
    return files


@workspace_transaction
def init(name,owner='mohammad',workflow='greenfield',description='',members=None,ide='kiro',intent=None,location=None,attachments=None):
    pid=slug(name)
    if not pid: raise ValueError('Project name is required')
    if (D/f'{pid}.json').exists(): raise ValueError('Project already exists')
    if ide not in IDE_ADAPTERS: raise ValueError('Unsupported IDE adapter')
    documents = decode_intent_attachments([] if attachments is None else attachments)
    parent = local_folder(location) if location else P.resolve()
    if location and parent.is_relative_to(R.resolve()):
        raise ValueError('Choose a location outside the framework or leave the field blank')
    q = parent / pid
    if location and (q.is_relative_to(R.resolve()) or R.resolve().is_relative_to(q)):
        raise ValueError('The workspace cannot overlap the framework folder')
    check_workspace_available(q)
    q.mkdir(parents=True, exist_ok=False)
    for f in FS: (q/'ai-dlc'/f).mkdir(parents=True,exist_ok=True)
    if workflow=='auto': workflow='greenfield'
    defs=profile_defaults(workflow)
    stages={x['id']:{'status':defs.get(x['id'],'not-started'),'applicability':'not-applicable' if defs.get(x['id'])=='not-applicable' else 'required'} for x in L['stages']}
    for sid,v in defs.items():
        if v=='not-applicable': stages[sid]['reason']='Workflow baseline: no existing system/process discovery required; may be refined by Orchestrator from project context.'
    st={'projectId':pid,'name':name,'description':description,'frameworkVersion':FRAMEWORK_VERSION,'mode':'local-sandbox','ide':ide,'workflow':workflow,'currentStage':'business-intent','stages':stages,'createdAt':now(),'workspacePath':str(q),'externalWorkspace':bool(location)}
    intent=intent if isinstance(intent,dict) else {}
    fields=[('problem','Business problem or opportunity'),('outcome','Desired business outcome'),('users','Target users and stakeholders'),('scope','In scope'),('exclusions','Out of scope'),('success','Success criteria / KPIs'),('constraints','Constraints and assumptions')]
    def clean(v): return str(v or '').replace('\r','').strip()[:10000]
    body='# Product Intent\n\nStatus: draft\n\n'
    body+='\n\n'.join('## '+label+'\n\n'+(clean(intent.get(key)) or '_To be defined_') for key,label in fields)+'\n'
    if documents:
        folder = q / 'ai-dlc' / INTENT_ATTACHMENT_FOLDER
        folder.mkdir()
        for filename, content in documents:
            (folder / filename).write_bytes(content)
        body += '\n## Supporting documents\n\n'
        body += ''.join(f'- [{filename}](intent-attachments/{filename})\n' for filename, _ in documents)
        body += '\nUse these materials as drafting context and confirm proposed scope with the business owner.\n'
    (q/'ai-dlc/product/product-intent.md').write_text(body,encoding='utf-8')
    if documents or any(clean(intent.get(key)) for key,_ in fields):
        st['stages']['business-intent']['status']='in-progress'
    (q/'ai-dlc/specifications/functional/README.md').write_text('# Functional specifications\n\nWrite `functional-specification.md` here for Requirements review. Set Requirements to `in-review` and stop for Product Owner approval.\n',encoding='utf-8')
    (q/'ai-dlc/lifecycle/lifecycle-plan.json').write_text(json.dumps({'workflow':workflow,'generatedAt':now(),'stages':stages},indent=2))
    project_adapter(q,ide)
    (q/'ai-dlc/evidence/agent-activity').mkdir(parents=True,exist_ok=True)
    (q/'ai-dlc/evidence/agent-activity/README.md').write_text(
        '# Agent activity evidence\n\nRecord each agent run, including coding, in a unique JSON file as described in the common agent contract. Include provider-reported token usage when available. These records are authored by agents.\n',encoding='utf-8')
    save_state(pid, st)
    ud=users(); mem=members or []
    # sensible defaults for demo identities
    defaults={owner:['product-owner','project-admin'],'alice':['architect'],'bob':['security-architect'],'carol':['developer'],'david':['release-manager']}
    if mem:
        defaults={owner:['product-owner','project-admin']}
        for m in mem: defaults[m['userId']]=m.get('roles',[])
    for u in ud['users']:
        if u['id'] in defaults: u.setdefault('memberships',{})[pid]=defaults[u['id']]
    save_users(ud); audit(owner,'Created project',pid,f'workflow={workflow}')
    return st

@workspace_transaction
def import_workspace(location, owner):
    q = local_folder(location)
    framework = R.resolve()
    if q.is_relative_to(framework) or framework.is_relative_to(q):
        raise ValueError('Import an AI-DLC project outside the framework folder')
    check_workspace_available(q)
    source = q / 'ai-dlc/lifecycle/lifecycle-state.json'
    if source.resolve() != source:
        raise ValueError('Lifecycle state uses a redirected path')
    snapshot = readj(source, {})
    if not isinstance(snapshot, dict) or not isinstance(snapshot.get('stages'), dict):
        raise ValueError('An existing AI-DLC lifecycle-state.json is required')
    pid = snapshot.get('projectId')
    if not isinstance(pid, str) or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', pid):
        raise ValueError('The workspace has an invalid AI-DLC project ID')
    if (D / f'{pid}.json').exists():
        raise ValueError('A project with this ID is already registered')
    ide = snapshot.get('ide')
    if ide not in IDE_ADAPTERS:
        has_kiro = (q / '.kiro').is_dir()
        has_copilot = (q / '.github/copilot-instructions.md').is_file()
        has_codex = (q / 'VSCODE-CODEX-START.md').is_file()
        ide = {(True, False, False): 'kiro', (False, True, False): 'vscode-copilot',
               (False, False, True): 'vscode-codex', (True, True, False): 'both',
               (False, True, True): 'vscode-both', (True, True, True): 'all'}.get(
                   (has_kiro, has_copilot, has_codex), 'vscode-codex' if has_codex else 'kiro')
        if (q / 'VSCODE-CLAUDE-START.md').is_file():
            ide = 'vscode-claude'
    state = {key: snapshot[key] for key in ('name', 'description', 'workflow', 'frameworkVersion', 'currentStage') if key in snapshot}
    state.update(projectId=pid, workspacePath=str(q), externalWorkspace=True, importedHistory=True,
                 mode='imported-history', ide=ide,
                 stages={sid: value if isinstance(value, dict) else {'status': normalize_status(value)}
                         for sid, value in snapshot['stages'].items()})
    state.setdefault('name', q.name)
    state.setdefault('workflow', 'greenfield')
    replace_json(D / f'{pid}.json', state)
    ud = users()
    for actor in ud['users']:
        if actor['id'] == owner:
            actor.setdefault('memberships', {})[pid] = ['product-owner', 'project-admin']
    save_users(ud)
    audit(owner, 'Imported project history', pid)
    return state


@workspace_transaction
def update_framework(pid, actor):
    state = registration(pid)
    q = workspace_path(pid, state)
    if state.get('externalWorkspace'):
        local_folder(str(q))
    previous = state.get('frameworkVersion', '')
    if previous not in ('0.8.0', '0.8.1', '0.8.2', '0.9.0', '0.10.0', FRAMEWORK_VERSION):
        raise ValueError('This framework version is not supported by the adapter refresh')
    lifecycle = q / 'ai-dlc/lifecycle/lifecycle-state.json'
    if lifecycle.resolve() != lifecycle:
        raise ValueError('Lifecycle state uses a redirected path')
    projection = readj(lifecycle, None)
    if not isinstance(projection, dict) or not isinstance(projection.get('stages'), dict):
        raise ValueError('Workspace lifecycle state could not be read')
    with tempfile.TemporaryDirectory() as scratch:
        generated = Path(scratch)
        project_adapter(generated, state.get('ide', 'kiro'))
        relative_paths = sorted(path.relative_to(generated) for path in generated.rglob('*') if path.is_file())
        lifecycle_relative = lifecycle.relative_to(q)
        for relative in [*relative_paths, lifecycle_relative]:
            target = q / relative
            if target.resolve() != target or (target.exists() and not target.is_file()):
                raise ValueError(f'Cannot safely refresh {relative.as_posix()}')
        backup = Path(tempfile.mkdtemp(prefix='.ai-dlc-upgrade-', dir=q))
        for relative in [*relative_paths, lifecycle_relative]:
            target = q / relative
            if target.is_file():
                saved = backup / relative
                saved.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, saved)
        changed = []
        try:
            for relative in relative_paths:
                target = q / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                changed.append(relative)
                replace_file(target, (generated / relative).read_bytes())
            projection['frameworkVersion'] = FRAMEWORK_VERSION
            changed.append(lifecycle_relative)
            replace_json(lifecycle, projection)
            state['frameworkVersion'] = FRAMEWORK_VERSION
            replace_json(D / f'{pid}.json', state)
        except OSError:
            for relative in reversed(changed):
                saved = backup / relative
                target = q / relative
                if saved.is_file():
                    replace_file(target, saved.read_bytes())
                else:
                    target.unlink(missing_ok=True)
            raise
    audit(actor, 'Refreshed framework files', pid, f'{previous} → {FRAMEWORK_VERSION}')
    return {'frameworkVersion': FRAMEWORK_VERSION, 'backup': str(backup), 'files': len(relative_paths)}


def normalize_status(v):
    if isinstance(v,dict): v=v.get('status','not-started')
    v=str(v or 'not-started').strip().lower().replace('_','-')
    return {'ready-for-review':'in-review','review':'in-review','approved':'completed','complete':'completed','done':'completed','n/a':'not-applicable','na':'not-applicable'}.get(v,v)

def test_run_state(state, stage):
    return state.setdefault('testRuns', {}).setdefault(stage, {'attempt': 1, 'repairs': 0})


def test_attempt_folder(base, stage, attempt):
    return base / 'evidence/testing' / stage / f'attempt-{attempt:04d}'


def valid_test_result(result, attempt):
    return (isinstance(result, dict) and type(result.get('attempt')) is int
            and result['attempt'] == attempt and type(result.get('exitCode')) is int
            and isinstance(result.get('command'), str) and bool(result['command'].strip()))


def record_test_attempt(base, stage, result):
    path = test_attempt_folder(base, stage, result['attempt']) / 'recorded-result.json'
    if path.resolve() != path:
        raise ValueError('Test evidence uses a redirected path')
    if path.is_file():
        recorded = readj(path, None)
        previous = recorded.get('result') if isinstance(recorded, dict) else None
        if not valid_test_result(previous, result['attempt']):
            raise ValueError('Recorded test attempt is invalid')
        return previous
    path.parent.mkdir(parents=True, exist_ok=True)
    replace_json(path, {'stage': stage, 'recordedAt': now(), 'result': result})
    return result


def process_automated_stage(pid, state, root, stage):
    entry = state['stages'][stage]
    run = test_run_state(state, stage)
    if entry['status'] == 'blocked':
        return
    entry['status'] = 'in-progress'
    base = root / 'ai-dlc'
    result_path = base / 'evidence/testing' / f'{stage}-result.json'
    result = readj(result_path, {}) if stage_file(base, result_path) else {}
    if not valid_test_result(result, run['attempt']):
        return
    result = record_test_attempt(base, stage, result)
    if result['exitCode'] == 0:
        _, errors = standard_evidence(base, state, stage)
        if errors:
            entry['reason'] = '; '.join(errors)
            return
        entry.pop('reason', None)
    if result['exitCode'] == 0:
        entry['status'] = 'completed'
        state['currentStage'] = next_required(state, stage)
        audit('system', 'Recorded passing test run', pid, f"{stage} attempt {run['attempt']}")
        return
    signature = result.get('failureSignature')
    if not isinstance(signature, str) or not signature.strip():
        signature = result['command']
    signature = signature.strip()[:500]
    repeats = run.get('repeats', 0) + 1 if signature == run.get('lastFailure') else 1
    run.update(lastFailure=signature[:500], repeats=repeats)
    if run['repairs'] >= 3 or repeats >= 2:
        entry.update(status='blocked', reason='Automatic repair limit reached. Review the test result and request a rerun.')
        audit('system', 'Test remediation blocked', pid, f"{stage} attempt {run['attempt']}")
        return
    run['repairs'] += 1
    invalidate_for_test_repair(pid, state, stage)
    audit('system', 'Returned to Code after test failure', pid, f"{stage} repair {run['repairs']}")


def invalidate_for_test_repair(pid, state, failed_stage):
    order = [item['id'] for item in L['stages']]
    affected = set(order[order.index('code'):order.index(failed_stage) + 1])
    superseded = set(state.get('supersededApprovalIds', []))
    superseded.update(row['id'] for row in approval_files(pid)
                      if row.get('stage') in affected and isinstance(row.get('id'), str))
    state['supersededApprovalIds'] = sorted(superseded)
    for sid in affected:
        entry = state['stages'][sid]
        if normalize_status(entry) in ('not-applicable', 'waived'):
            continue
        state['stages'][sid] = {**entry, 'status': 'not-started'}
        for key in ('approvalId', 'approvedBy', 'reason'):
            state['stages'][sid].pop(key, None)
        if sid in TEST_STAGES:
            test_run_state(state, sid)['attempt'] += 1
    state['currentStage'] = 'code'
    state['stages']['code'].update(status='in-progress', reason=f'Repair requested after {failed_stage} failed.')


def request_test_rerun(pid, actor):
    state = registration(pid)
    stage = state.get('currentStage')
    if (state.get('importedHistory') or stage not in TEST_STAGES or connector_required(state, stage)
            or state['stages'][stage]['status'] != 'blocked'):
        raise ValueError('Only a blocked test stage can be rerun')
    run = test_run_state(state, stage)
    run.update(attempt=run['attempt'] + 1, repairs=0, repeats=0)
    run.pop('lastFailure', None)
    state['stages'][stage].update(status='in-progress', reason='Manual test rerun requested.')
    save_state(pid, state)
    audit(actor, 'Requested test rerun', pid, f"{stage} attempt {run['attempt']}")
    return state


def connector_block(state, stage):
    config = state.get('stageConnectors', {}).get(stage, {})
    missing = [key for key in CONNECTOR_FIELDS if not config.get(key)]
    if missing:
        return 'Waiting for connector configuration: ' + ', '.join(missing)
    return 'Connector configuration saved. Waiting for a connected runner and verified result.'


def connector_required(state, stage):
    return stage in DEFAULT_CONNECTOR_STAGES or state.get('stageConnectors', {}).get(stage, {}).get('required') is True


def enforce_connector_stages(state, stage):
    order = [item['id'] for item in L['stages']]
    if stage not in order:
        return
    for sid in order:
        if order.index(sid) > order.index(stage):
            break
        if not connector_required(state, sid):
            continue
        entry = state['stages'].get(sid)
        if not entry or normalize_status(entry) in ('completed', 'not-applicable', 'waived'):
            continue
        if sid in state.get('importReviewStages', {}):
            return
        state['currentStage'] = sid
        entry.update(status='blocked', reason=connector_block(state, sid))
        return


def save_stage_connector(pid, actor, body):
    state = registration(pid)
    stage = body.get('stage')
    config = body.get('connector')
    if state.get('importedHistory') or not any(item['id'] == stage and item['order'] >= 12 for item in L['stages']):
        raise ValueError('Select an active delivery stage')
    if not isinstance(config, dict) or config.keys() - {*CONNECTOR_FIELDS, 'required'}:
        raise ValueError('Invalid stage connector configuration')
    required = config.get('required', False)
    if type(required) is not bool:
        raise ValueError('Required must be true or false')
    if any(not isinstance(value, str) or len(value) > 250 for key, value in config.items() if key != 'required'):
        raise ValueError('Connector values must be text of at most 250 characters')
    config = {key: value.strip() for key, value in config.items() if key != 'required' and value.strip()}
    if config.get('transport') not in (None, 'MCP', 'API'):
        raise ValueError('Select MCP or API')
    reference = config.get('credentialRef')
    if reference and not re.fullmatch(r'(?:env|secret|ci):[A-Za-z0-9_./-]+', reference):
        raise ValueError('Use a credential reference such as ci:SONAR_TOKEN')
    connection = config.get('connection')
    if connection and config.get('transport') == 'API':
        endpoint = urlparse(connection)
        if (endpoint.scheme not in ('http', 'https') or not endpoint.hostname
                or endpoint.username is not None or endpoint.query or endpoint.fragment):
            raise ValueError('Use an API base URL without credentials, query parameters, or fragments')
    if connection and config.get('transport') == 'MCP' and not re.fullmatch(r'[A-Za-z0-9_.:-]+', connection):
        raise ValueError('Use an MCP server identifier such as client-build')
    unblock = False
    if stage not in DEFAULT_CONNECTOR_STAGES:
        config['required'] = required
        if not required and connector_required(state, stage):
            entry = state['stages'].get(stage, {})
            if entry.get('status') == 'blocked' and entry.get('reason') == connector_block(state, stage):
                entry.update(status='not-started')
                entry.pop('reason', None)
                unblock = True
    state.setdefault('stageConnectors', {})[stage] = config
    if unblock:
        save_state(pid, state)
    else:
        replace_json(D / f'{pid}.json', state)
    audit(actor, 'Updated stage connector configuration', pid, stage)
    return workspace_state(pid)


@workspace_transaction
def workspace_state(pid):
    base=registration(pid)
    q=workspace_path(pid, base); f=q/'ai-dlc/lifecycle/lifecycle-state.json'
    base['workspacePath'] = str(q)
    if base.get('importedHistory') or not f.is_file():
        return base
    recovery = base.get('importReviewStages', {})
    if base.get('currentStage') in recovery:
        return base
    if f.resolve() != f:
        raise ValueError('Lifecycle state uses a redirected path')
    w=readj(f,{}) if f.exists() else {}
    reopened = base.get('reopenedStage')
    if reopened:
        sid = reopened['stage']
        candidate = (w.get('stages') or {}).get(sid, {})
        if normalize_status(candidate) == 'in-review':
            base['stages'][sid]['status'] = 'in-review'
        save_state(pid, base)
        return base
    prior = base.get('currentStage', 'business-intent')
    if prior in AUTOMATED_STAGES and not connector_required(base, prior):
        process_automated_stage(pid, base, q, prior)
        enforce_standard_stages(base)
        enforce_connector_stages(base, base['currentStage'])
        save_state(pid, base)
        return base
    # Workspace may report agent progress, but governed completed/N/A/waived states are preserved.
    if isinstance(w.get('stages'),dict):
        for sid,val in w['stages'].items():
            if sid in recovery: continue
            if sid in AUTOMATED_STAGES or connector_required(base, sid): continue
            incoming=normalize_status(val); existing=normalize_status(base.get('stages',{}).get(sid,{}))
            if existing in ('completed','not-applicable','waived'): continue
            if (sid in ('code', 'code-review', 'architecture-hld', 'detailed-design') or required_standards(base, sid)) and incoming in ('not-applicable', 'waived'): continue
            if sid == 'code' and incoming == 'completed':
                incoming = 'in-review'
            # A workspace agent cannot grant human approval by writing completed.
            if (sid in ROLE_FOR_STAGE or required_standards(base, sid)) and incoming=='completed': continue
            base.setdefault('stages',{}).setdefault(sid,{})['status']=incoming
    cur=w.get('currentStage') or w.get('current_stage') or base.get('currentStage','business-intent')
    # Keep the server-side current stage while a required approval is pending.
    prior=base.get('currentStage','business-intent')
    if prior in ('code', 'code-review', 'architecture-hld', 'detailed-design') and normalize_status(base['stages'].get(prior)) not in ('completed', 'not-applicable', 'waived'):
        cur = prior
    if connector_required(base, prior) and normalize_status(base['stages'].get(prior)) == 'blocked':
        cur = prior
    order = [item['id'] for item in L['stages']]
    if prior in order and cur in order and order.index(prior) <= order.index('code') < order.index(cur):
        if normalize_status(base['stages'].get('code')) not in ('completed', 'not-applicable', 'waived'):
            cur = 'code'
    if recovery and cur in order:
        first_review = next(sid for sid in order if sid in recovery)
        if order.index(cur) > order.index(first_review):
            cur = first_review
    if normalize_status(base.get('stages',{}).get(prior,{}))=='in-review': cur=prior
    base['currentStage']=cur
    enforce_standard_stages(base)
    cur=base['currentStage']
    top=w.get('status') or w.get('stageStatus') or w.get('stage_status')
    if top and cur and cur not in AUTOMATED_STAGES and not connector_required(base, cur):
        if cur == 'code' and normalize_status(top) == 'completed':
            top = 'in-review'
        existing=normalize_status(base.get('stages',{}).get(cur,{}))
        if (existing not in ('completed','not-applicable','waived')
                and not ((cur in ROLE_FOR_STAGE or required_standards(base, cur)) and normalize_status(top)=='completed')
                and not ((cur in ('code', 'code-review', 'architecture-hld', 'detailed-design') or required_standards(base, cur))
                         and normalize_status(top) in ('not-applicable','waived'))):
            base.setdefault('stages',{}).setdefault(cur,{})['status']=normalize_status(top)
    for k in ['name','description','mode','workflow','updatedAt','lastEvent']:
        if k in w: base[k]=w[k]
    enforce_connector_stages(base, cur)
    base['sync']={'source':'workspace','file':'ai-dlc/lifecycle/lifecycle-state.json','observedAt':now()}
    save_state(pid, base)
    return base

def approval_files(pid):
    out=[]; base=workspace_path(pid)/'ai-dlc'; d=base/'lifecycle/approvals'
    for f in d.glob('*.json'):
        if not stage_file(base, f): continue
        a=readj(f,None)
        if isinstance(a, dict): out.append(a)
    return out

@workspace_transaction
def begin_import_review(pid, actor):
    state = registration(pid)
    if state.get('importResumedAt') or not (state.get('importedHistory') or state.get('importedLifecycle')):
        raise ValueError('There is no imported lifecycle to resume')
    q = workspace_path(pid, state)
    local_folder(str(q))
    base = q / 'ai-dlc'
    snapshot = state.get('importedLifecycle') or {
        'currentStage': state.get('currentStage'), 'stages': state['stages'],
    }
    records = approval_files(pid)
    by_id = {row['id']: row for row in records if isinstance(row.get('id'), str)}
    known_users = {row['id'] for row in users()['users']}
    accepted = set()
    exceptions = {}
    stages = {}
    defaults = profile_defaults(state['workflow'])
    for definition in L['stages']:
        sid = definition['id']
        status = defaults.get(sid, 'not-started')
        prior = snapshot['stages'].get(sid, {'status': status})
        active = state['stages'].get(sid, {})
        stage = dict(prior)
        status = normalize_status(stage)
        stage['status'] = status
        stage.setdefault('applicability', 'not-applicable' if status == 'not-applicable' else 'required')
        approval = by_id.get(active.get('approvalId')) if not state.get('importedHistory') else None
        if approval is None:
            approval = by_id.get(stage.get('approvalId'))
        if approval is None and status == 'completed':
            matching = [row for row in records if row.get('stage') == sid and row.get('status') == 'approved']
            approval = max(matching, key=lambda row: str(row.get('timestamp') or row.get('id') or ''), default=None)
        if approval or (status == 'completed' and sid in ROLE_FOR_STAGE):
            if (approval and approval.get('stage') == sid and approval.get('status') == 'approved'
                    and approval.get('approver') in known_users and imported_artifacts_match(base, approval)):
                accepted.add(approval['id'])
                stage.update(status='completed', approvalId=approval['id'], approvedBy=approval['approver'])
            else:
                stage.pop('approvalId', None)
                stage.pop('approvedBy', None)
                stage.update(status='in-review', applicability='required')
                exceptions[sid] = ('Original approver is unavailable or approval evidence could not be verified.')
        stages[sid] = stage
    state['historicalApprovalIds'] = sorted(set(by_id) - accepted)
    state['importedLifecycle'] = snapshot
    state['importReviewStages'] = exceptions
    state['stages'] = stages
    current = next((stage['id'] for stage in L['stages']
                    if stages[stage['id']]['status'] not in ('completed', 'not-applicable', 'waived')),
                   snapshot.get('currentStage') or 'business-intent')
    state.update(currentStage=current, importedHistory=False, mode='local-sandbox',
                 updatedAt=now(), importResumedAt=now())
    state['reviewRequests'] = {}
    if stages[current]['status'] == 'in-review':
        record_review_request(state, current, actor)
    save_state(pid, state)
    audit(actor, 'Resumed imported project', pid, f'{len(accepted)} approvals carried forward; {len(exceptions)} need review')
    return state


def imported_artifacts_match(base, approval):
    artifacts = approval.get('reviewedArtifacts') or []
    if not isinstance(artifacts, list):
        return False
    for item in artifacts:
        if not isinstance(item, dict) or not isinstance(item.get('path'), str):
            return False
        path = base / item['path']
        if not stage_file(base, path) or attachment_entry(base, path)['sha256'] != item.get('sha256'):
            return False
    return isinstance(approval.get('id'), str)


def review_title(sid):
    if sid == 'code':
        return 'Working feature smoke-test review'
    stage = next((item['name'] for item in L['stages'] if item['id'] == sid), 'Stage')
    return f'{stage} review'


def record_review_request(state, sid, actor):
    state.setdefault('reviewRequests', {})[sid] = {
        'requestId': 'REQ-' + uuid4().hex[:12],
        'requestedBy': actor,
        'requesterName': user(actor)['name'],
        'requestedAt': now(),
    }


def review_request(state, sid):
    return state.get('reviewRequests', {}).get(sid) or {
        'requestId': f'PENDING-{sid}',
        'requestedAt': state.get('updatedAt'),
        'inferred': True,
    }


def recorded_time(value):
    try:
        return datetime.datetime.fromisoformat(value.replace('Z', '+00:00')).timestamp()
    except (AttributeError, ValueError, OverflowError, OSError):
        return None


def approval_summary(record, agent_runs):
    subject = record.get('subject') or {}
    title = subject.get('title') if isinstance(subject, dict) else None
    approver = record.get('approver')
    identity = user(approver) if approver else None
    sid = record.get('stage')
    cutoff = recorded_time(record.get('timestamp') or record.get('requestedAt'))
    candidates = []
    for run in agent_runs:
        if run.get('stage') != sid or run.get('recordedBy') or not isinstance(run.get('agent'), str):
            continue
        observed = recorded_time(run.get('timestamp') or run.get('recordedAt'))
        if run['agent'].strip() and observed is not None and (
                (cutoff is not None and observed <= cutoff) or
                (cutoff is None and record.get('status') == 'pending')):
            candidates.append((observed, run['agent'].strip()))
    assigned = next((item.get('agent') for item in L['stages'] if item['id'] == sid), None)
    recorded = max(candidates, default=(0, None))[1]
    return dict(record, requestTitle=record.get('requestTitle') or title or review_title(sid),
                approverName=record.get('approverName') or (identity['name'] if identity else approver),
                recordedAgent=recorded, assignedAgent=assigned)


def approvals_for(pid=None, agent_runs=None):
    out=[]
    runs_by_project = {}
    pids=[pid] if pid else [x.stem for x in D.glob('*.json')]
    for p in pids:
        record = registration(p)
        if record.get('importedHistory'):
            out += [dict(a, project=p, status='imported-history') for a in approval_files(p)]
            continue
        existing = []
        for approval in approval_files(p):
            if approval.get('id') in record.get('supersededApprovalIds', []):
                out.append(dict(approval, project=p, status='superseded'))
            elif approval.get('id') in record.get('historicalApprovalIds', []):
                out.append(dict(approval, project=p, status='imported-history'))
            else:
                out.append(dict(approval, project=p))
                existing.append(approval)
        st=workspace_state(p)
        if not st: continue
        sid=st.get('currentStage'); ss=normalize_status(st.get('stages',{}).get(sid,{}))
        needs_human = sid not in AUTOMATED_STAGES or sid in st.get('importReviewStages', {})
        reopened = st.get('reopenedStage', {}).get('stage') == sid
        if needs_human and ss=='in-review' and (reopened or not any(a.get('stage')==sid and a.get('status') in ('pending','approved') for a in existing)):
            rid='project-admin' if sid in st.get('importReviewStages', {}) else ROLE_FOR_STAGE.get(sid,'project-admin')
            request = review_request(st, sid)
            out.append({'id':request['requestId'],'project':p,'stage':sid,'subject':{'type':'Stage Review','id':sid,'title':review_title(sid)},'requiredRole':rid,'requiredRoleLabel':ROLE_LABEL.get(rid,'Project Administrator'),'status':'pending',**request})
    for item in out:
        project = item['project']
        if project not in runs_by_project:
            runs_by_project[project] = agent_runs if agent_runs is not None and project == pid else agent_activity(project)
    return [approval_summary(item, runs_by_project[item['project']]) for item in out]

def next_required(st,current):
    ordered=sorted(L['stages'],key=lambda x:x['order']); seen=False
    for x in ordered:
        if x['id']==current: seen=True; continue
        if not seen: continue
        s=normalize_status(st['stages'].get(x['id'],{}))
        if s not in ('not-applicable','waived','completed'): return x['id']
    return current

def stage_file(base, path):
    expected_root = base.parent.parent.resolve() / base.parent.name / base.name
    return path.is_file() and path.resolve().is_relative_to(expected_root)


def artifact_entry(base, path):
    raw = path.read_bytes()
    content = raw.decode('utf-8', 'replace')
    return {
        'path': path.relative_to(base).as_posix(),
        'sha256': hashlib.sha256(raw).hexdigest(),
        'content': content[:50000],
        'truncated': len(content) > 50000,
    }


def attachment_paths(base):
    return sorted(path for path in (base / INTENT_ATTACHMENT_FOLDER).glob('*')
                  if path.suffix in INTENT_ATTACHMENT_TYPES
                  and re.fullmatch(r'[0-9]{2}-[a-z0-9-]+\.[a-z0-9]+', path.name)
                  and stage_file(base, path))


def attachment_entry(base, path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(65536), b''):
            digest.update(chunk)
    return {'path': path.relative_to(base).as_posix(), 'sha256': digest.hexdigest(), 'attachment': True}


UI_CONTEXT_ROOT = 'ai-dlc/design/ui'
UI_SOURCE_TYPES = {'markdown', 'docx', 'pdf', 'figma', 'tokens', 'documentation', 'image'}


def ui_context_paths(pid):
    root = workspace_path(pid)
    folder = root / UI_CONTEXT_ROOT
    paths = {name: folder / filename for name, filename in (
        ('context', 'context.json'), ('sources', 'sources.json'),
        ('baseline', 'branding.md'), ('tokens', 'design-tokens.json'),
    )}
    if any(path.resolve() != path for path in paths.values()):
        raise ValueError('UI design context uses a redirected path')
    return root, paths


UI_HEX_COLOR = re.compile(r'#[0-9A-Fa-f]{8}(?![0-9A-Za-z])|#[0-9A-Fa-f]{6}(?![0-9A-Za-z])'
                          r'|#[0-9A-Fa-f]{4}(?![0-9A-Za-z])|#[0-9A-Fa-f]{3}(?![0-9A-Za-z])')


def ui_palette(baseline, tokens):
    palette = {}

    def add(value, label):
        value = value.upper()
        if value not in palette and len(palette) < 100:
            palette[value] = {'hex': value, 'label': label}

    def visit(group, prefix='', depth=0):
        if not isinstance(group, dict) or depth >= 20 or len(palette) >= 100:
            return
        values = group.get('$value', group.get('value'))
        kind = group.get('$type', group.get('type'))
        if prefix and isinstance(values, str) and kind in (None, 'color') and UI_HEX_COLOR.fullmatch(values):
            add(values, prefix)
        for name, value in group.items():
            if name.startswith('$') or name in ('value', 'type'):
                continue
            label = f'{prefix}.{name}' if prefix else name
            if isinstance(value, str) and UI_HEX_COLOR.fullmatch(value):
                add(value, label)
            elif isinstance(value, dict):
                visit(value, label, depth + 1)

    visit(tokens)
    if baseline:
        for match in UI_HEX_COLOR.finditer(baseline['content']):
            add(match.group(), 'Baseline Markdown')
    return list(palette.values())


def ui_context(pid):
    root, paths = ui_context_paths(pid)
    context = readj(paths['context'], {})
    sources = readj(paths['sources'], [])
    if not isinstance(context, dict) or not isinstance(sources, list):
        raise ValueError('Invalid UI design context or source index')
    baseline = artifact_entry(root, paths['baseline']) if paths['baseline'].is_file() else None
    token_file = paths['tokens']
    tokens = readj(token_file, None) if token_file.is_file() else None
    return {
        'enabled': context.get('enabled') is True,
        'sources': sources,
        'baseline': baseline,
        'tokens': (None if not token_file.is_file() else
                   'available' if isinstance(tokens, dict) else 'invalid'),
        'palette': ui_palette(baseline, tokens),
    }


def verify_ui_source(root, source):
    if source['referenceKind'] != 'local':
        return
    path = root / source['reference']
    if not path.resolve().is_relative_to(root) or not path.is_file():
        source['accessStatus'] = 'unavailable'
        return
    try:
        if path.stat().st_size > 10 * 1024 * 1024:
            source['accessStatus'] = 'too-large'
            return
        with path.open('rb') as stream:
            content = stream.read(10 * 1024 * 1024 + 1)
        if len(content) > 10 * 1024 * 1024:
            source['accessStatus'] = 'too-large'
            return
    except OSError:
        source['accessStatus'] = 'unavailable'
        return
    source.update(accessStatus='readable', fingerprint=hashlib.sha256(content).hexdigest(),
                  lastSuccessfulReadAt=now())


def update_ui_context(pid, actor, body):
    if registration(pid).get('importedHistory'):
        raise ValueError('Resume the imported project before editing design context')
    root, paths = ui_context_paths(pid)
    action = body.get('action')
    if action == 'configure':
        enabled = body.get('enabled')
        if type(enabled) is not bool:
            raise ValueError('Choose whether UI design context applies')
        paths['context'].parent.mkdir(parents=True, exist_ok=True)
        if enabled and not paths['baseline'].exists():
            replace_file(paths['baseline'], (R / 'framework/templates/ui-branding-template.md').read_bytes())
        replace_json(paths['context'], {
            'enabled': enabled, 'scope': 'project', 'baseline': f'{UI_CONTEXT_ROOT}/branding.md',
            'sources': f'{UI_CONTEXT_ROOT}/sources.json', 'tokens': f'{UI_CONTEXT_ROOT}/design-tokens.json',
            'approvalBinding': 'not-enabled', 'updatedBy': actor, 'updatedAt': now(),
        })
    elif action in ('register', 'refresh-source', 'remove-source'):
        if not readj(paths['context'], {}).get('enabled'):
            raise ValueError('Enable UI design context first')
        sources = readj(paths['sources'], [])
        if not isinstance(sources, list) or any(not isinstance(row, dict) for row in sources):
            raise ValueError('Invalid UI design source index')
        if action == 'register':
            source_type, scope, kind = (body.get(key) for key in ('type', 'scope', 'referenceKind'))
            title, reference, version = (body.get(key, '') for key in ('title', 'reference', 'sourceVersion'))
            if (not all(isinstance(value, str) for value in (source_type, scope, kind, title, reference, version))
                    or source_type not in UI_SOURCE_TYPES or scope not in ('enterprise', 'project')
                    or kind not in ('local', 'external') or not title.strip() or not reference.strip()
                    or len(title) > 160 or len(reference) > 1000 or len(version) > 120):
                raise ValueError('Enter a valid source type, scope, reference, title, and optional version')
            reference = reference.strip()
            if kind == 'local':
                relative = Path(reference)
                if relative.anchor or '..' in relative.parts or ':' in reference or not (root / relative).resolve().is_relative_to(root):
                    raise ValueError('Use a file path relative to the project workspace')
                if source_type == 'markdown' and relative.suffix.lower() != '.md':
                    raise ValueError('A local Markdown source must use a .md file')
                reference = relative.as_posix()
            else:
                uri = urlparse(reference)
                if uri.scheme != 'https' or not uri.hostname or uri.username is not None or uri.query or uri.fragment:
                    raise ValueError('Use an HTTPS reference without credentials, query parameters, or fragments')
            if any(row['scope'] == scope and row['referenceKind'] == kind and row['reference'] == reference
                   and row['sourceVersion'] == version.strip() for row in sources):
                raise ValueError('This source version is already registered')
            source = {
                'id': 'UI-' + uuid4().hex, 'type': source_type, 'scope': scope,
                'title': title.strip(), 'referenceKind': kind, 'reference': reference,
                'sourceVersion': version.strip(), 'registrationStatus': 'registered',
                'accessStatus': 'not-checked', 'processingStatus': (
                    'manual-normalization' if source_type == 'markdown' and kind == 'local' else 'extraction-unsupported'
                ), 'registeredBy': actor, 'registeredAt': now(),
            }
            verify_ui_source(root, source)
            sources.append(source)
        else:
            source = next((row for row in sources if row['id'] == body.get('sourceId')), None)
            if source is None:
                raise ValueError('Design source not found')
            if action == 'remove-source':
                sources.remove(source)
            else:
                verify_ui_source(root, source)
        replace_json(paths['sources'], sources)
    else:
        raise ValueError('Unknown design context action')
    audit(actor, 'Updated UI design context', pid, action)
    return ui_context(pid)


DESIGN_REVIEWS = {
    'architecture-hld': ('architecture/architecture.md', 'architecture/decision-coverage.json', 'architecture/diagrams'),
    'detailed-design': ('design/design.md', 'design/diagram-coverage.json', 'design/diagrams'),
}
ADR_TOPICS = ('overall-design', 'technology', 'patterns', 'build', 'deployment',
              'observability', 'operations', 'fault-tolerance')
DIAGRAM_EXTENSIONS = {'.png', '.drawio', '.mmd', '.puml', '.plantuml'}
DIAGRAM_DIRECTORIES = {
    **{stage: review[2] for stage, review in DESIGN_REVIEWS.items()},
    'requirements': 'specifications/business/diagrams',
}


def diagram_file(base, path):
    if not stage_file(base, path) or not 0 < path.stat().st_size <= 10 * 1024 * 1024:
        return False
    if path.suffix.lower() == '.png':
        with path.open('rb') as stream:
            return stream.read(8) == b'\x89PNG\r\n\x1a\n'
    return path.suffix.lower() in DIAGRAM_EXTENSIONS


def diagram_entries(base, sid):
    folder = base / DIAGRAM_DIRECTORIES[sid]
    return [dict(attachment_entry(base, path), diagram=True, image=path.suffix.lower() == '.png')
            for path in sorted(folder.rglob('*')) if path.suffix.lower() in DIAGRAM_EXTENSIONS
            and diagram_file(base, path)]


def design_review_errors(sid, documents, diagrams):
    main, manifest, folder = DESIGN_REVIEWS[sid]
    content = {item['path']: item['content'].strip() for item in documents if not item['truncated']}
    errors = [f'Missing, empty, or truncated document: {main}'] if not content.get(main) else []
    diagram_paths = {item['path'] for item in diagrams}
    try:
        coverage = json.loads(content.get(manifest, 'null'))
    except ValueError:
        coverage = None
    if not isinstance(coverage, dict):
        errors.append(f'Provide a valid coverage object in {manifest}')
        coverage = {}
    if sid == 'architecture-hld':
        for extension in ('.drawio', '.png'):
            required = f'{folder}/overall{extension}'
            if required not in diagram_paths:
                errors.append(f'Missing overall architecture diagram file: {required}')
        for topic in ADR_TOPICS:
            entry = coverage.get(topic)
            if not isinstance(entry, dict) or len(entry) != 1:
                errors.append(f'{topic}: link an ADR or standard or explain why the topic does not apply')
                continue
            kind, value = next(iter(entry.items()))
            if not isinstance(value, str) or not value.strip() or kind not in ('standard', 'rationale', 'adr'):
                errors.append(f'{topic}: specify a nonempty adr, standard, or rationale')
            elif kind == 'adr' and (not value.startswith('architecture/decisions/ADR-') or not content.get(value)):
                errors.append(f'{topic}: ADR document is missing or empty')
    else:
        for view in sorted({'sequence', 'class', 'er'} | coverage.keys()):
            entry = coverage.get(view)
            if isinstance(entry, dict) and set(entry) == {'rationale'} and isinstance(entry['rationale'], str) and entry['rationale'].strip():
                continue
            paths = [entry.get(key) for key in ('source', 'preview')] if isinstance(entry, dict) else []
            if (len(paths) != 2 or any(not isinstance(path, str) or path not in diagram_paths for path in paths)
                    or Path(paths[0]).suffix.lower() == '.png' or Path(paths[1]).suffix.lower() != '.png'):
                errors.append(f'{view}: provide editable source and PNG preview or explain why it does not apply')
    errors.extend(f'Review document exceeds 50,000 characters: {item["path"]}'
                  for item in documents if item['truncated'])
    return errors


def stage_documents(pid, sid):
    base = workspace_path(pid) / 'ai-dlc'
    patterns = (*STAGE_DOCUMENT_PATTERNS.get(sid, ()), f'evidence/{sid}/**/*.md')
    paths = sorted({path for pattern in patterns for path in base.glob(pattern)
                    if stage_file(base, path) and path.name != 'README.md'})
    record = registration(pid)
    reviewed = set() if record.get('importedHistory') else {
        (item.get('path'), item.get('sha256'))
        for approval in approval_files(pid)
        if approval.get('id') not in record.get('historicalApprovalIds', [])
        and approval.get('stage') == sid and approval.get('status') == 'approved'
        for item in (approval.get('reviewedArtifacts') or [])
        if isinstance(item, dict)
    }
    files = [artifact_entry(base, path) for path in paths]
    standard_files, standard_errors = standard_evidence(base, record, sid)
    files.extend(standard_files)
    if sid in DIAGRAM_DIRECTORIES:
        files.extend(diagram_entries(base, sid))
    if sid == 'business-intent':
        files.extend(attachment_entry(base, path) for path in attachment_paths(base))
    for item in files:
        item['matchesRecordedApproval'] = (item['path'], item['sha256']) in reviewed
    return {'files': files, 'standardErrors': standard_errors, 'holds': planning_holds(pid) if sid == 'delivery-planning' else [],
            'testRuns': test_evidence(base, sid) if sid in TEST_STAGES else []}


def test_evidence(base, stage):
    runs = []
    root = base / 'evidence/testing' / stage
    allowed = {'.md', '.txt', '.log', '.xml', '.json', '.csv'}
    for path in root.glob('attempt-*/recorded-result.json'):
        if not stage_file(base, path) or path.resolve() != path:
            continue
        record = readj(path, {})
        result = record.get('result') if isinstance(record, dict) else None
        if not isinstance(result, dict) or type(result.get('attempt')) is not int or type(result.get('exitCode')) is not int:
            continue
        files = [artifact_entry(base, item) for item in sorted(path.parent.rglob('*'))
                 if item.suffix.lower() in allowed and stage_file(base, item) and item.resolve() == item]
        runs.append({'attempt': result['attempt'], 'exitCode': result['exitCode'],
                     'command': result.get('command'), 'failureSignature': result.get('failureSignature'),
                     'recordedAt': record.get('recordedAt'), 'files': files})
    latest = base / 'evidence/testing' / f'{stage}-result.json'
    if stage_file(base, latest):
        result = readj(latest, {})
        if (isinstance(result, dict) and type(result.get('attempt')) is int
                and type(result.get('exitCode')) is int
                and not any(item['attempt'] == result['attempt'] for item in runs)):
            runs.append({'attempt': result['attempt'], 'exitCode': result['exitCode'],
                         'command': result.get('command'), 'failureSignature': result.get('failureSignature'),
                         'recordedAt': None, 'files': [artifact_entry(base, latest)]})
    return sorted(runs, key=lambda item: item['attempt'], reverse=True)


def review_bundle(pid,sid):
    base=workspace_path(pid)/'ai-dlc'
    imported_review = sid in registration(pid).get('importReviewStages', {})
    if sid=='requirements':
        candidates=sorted((base/'specifications/functional').rglob('*.md'))+sorted((base/'specifications/functional').rglob('*.json'))
        candidates+=sorted((base/'specifications/business').rglob('*.md'))
        candidates+=sorted((base/'product/decisions').glob('PDR-*.md'))
    elif sid=='business-intent':
        candidates=[base/'product/product-intent.md', *sorted((base/'product/decisions').glob('PDR-*.md'))]
    elif sid=='architecture-hld':
        candidates=[base/path for path in DESIGN_REVIEWS[sid][:2]]
        candidates+=sorted((base/'architecture/decisions').glob('ADR-*.md'))
        candidates+=sorted((base/'architecture/diagrams').rglob('*.md'))
    elif sid=='detailed-design':
        candidates=[base/DESIGN_REVIEWS[sid][1], *sorted((base/'design').rglob('*.md'))]
    elif sid=='code-review': candidates=sorted((base/'evidence/code-review').rglob('*.md'))
    elif sid=='code': candidates=sorted((base/'evidence/code').rglob('*.md'))
    elif sid=='delivery-planning': candidates=[base/path for path in PLANNING_REVIEW_FILES]
    else: candidates=[]
    if imported_review:
        candidates = sorted(set(candidates).union(
            path for pattern in (*STAGE_DOCUMENT_PATTERNS.get(sid, ()), f'evidence/{sid}/**/*.md')
            for path in base.glob(pattern)
        ))
    files=[]
    for f in candidates:
        if stage_file(base, f) and f.name!='README.md':
            files.append(artifact_entry(base, f))
    if sid == 'business-intent':
        files.extend(attachment_entry(base, path) for path in attachment_paths(base))
    errors = []
    if sid == 'code' and not imported_review and not any(
            item['path'] == CODE_SMOKE_EVIDENCE and item['content'].strip() and not item['truncated'] for item in files):
        errors.append(f'Provide the local smoke-test handoff in {CODE_SMOKE_EVIDENCE}')
    adr_reviews = []
    if sid in DESIGN_REVIEWS:
        diagrams = diagram_entries(base, sid)
        if not imported_review:
            errors = design_review_errors(sid, files, diagrams)
        record = registration(pid)
        for item in files:
            if not adr_path(item['path']):
                continue
            review = current_adr_review(record, item['path'], item['sha256'])
            if review and review['action'] in ('approve', 'exempt'):
                adr_reviews.append(review['id'])
            else:
                errors.append(f'{item["path"]}: approve or exempt this ADR individually')
        files.extend(diagrams)
    elif sid in DIAGRAM_DIRECTORIES:
        files.extend(diagram_entries(base, sid))
    standard_files, standard_errors = standard_evidence(base, registration(pid), sid)
    files.extend(standard_files)
    errors.extend(standard_errors)
    fingerprint=hashlib.sha256(json.dumps([(x['path'],x['sha256']) for x in files],sort_keys=True).encode()).hexdigest()
    return {'files':files,'fingerprint':fingerprint,'validationErrors':errors,'adrReviews':adr_reviews}

@workspace_transaction
def approve(pid,sid,uid,decision,comment='',expected_fingerprint=None):
    if registration(pid).get('importedHistory'):
        raise ValueError('Imported lifecycle history requires revalidation before a decision')
    st=workspace_state(pid)
    reopened = st.get('reopenedStage')
    if reopened and reopened['stage'] != sid:
        raise ValueError('Finish the reopened stage before making another stage decision')
    if not st: raise ValueError('Project not found')
    recovery = st.get('importReviewStages', {})
    if sid == 'code' and sid != st['currentStage']:
        raise ValueError('Code must be the current stage before reviewing the working feature')
    if required_standards(st, sid) and sid != st['currentStage']:
        raise ValueError('Review the current stage before approving a stage with enterprise standards')
    if recovery and sid != st['currentStage']:
        raise ValueError('Review the current stage before deciding on a later stage')
    imported_review = sid in recovery
    if not imported_review and (
            connector_required(st, sid) or
            connector_required(st, st['currentStage']) and st['stages'][st['currentStage']]['status'] == 'blocked'):
        raise ValueError('The CI/CD stage is waiting for connector configuration or verified evidence')
    if sid in AUTOMATED_STAGES and not imported_review:
        raise ValueError('This stage progresses from implementation or test evidence')
    rid='project-admin' if imported_review else ROLE_FOR_STAGE.get(sid,'project-admin')
    if not has_role(uid,pid,rid): raise PermissionError(f'{ROLE_LABEL.get(rid,rid)} role required')
    if normalize_status(st['stages'].get(sid,{}))!='in-review': raise ValueError('Stage is not in review')
    bundle=review_bundle(pid,sid)
    if decision == 'approve' and bundle['validationErrors']:
        raise ValueError('Review is incomplete: ' + '; '.join(bundle['validationErrors']))
    if sid == 'code' and decision == 'approve' and not imported_review and (not isinstance(comment, str) or not comment.strip()):
        raise ValueError('Describe what you verified in the local smoke test')
    if imported_review and decision == 'approve' and (
            not any(item.get('content', '').strip() for item in bundle['files'])
            or any(item.get('truncated') for item in bundle['files'])):
        raise ValueError('The administrator needs at least one readable, complete existing review document')
    if sid == 'delivery-planning' and decision == 'approve' and not imported_review:
        available = {item['path'] for item in bundle['files'] if item['content'].strip()}
        missing = [path for path in PLANNING_REVIEW_FILES if path not in available]
        if missing:
            raise ValueError('Missing or empty Delivery Planning documents: ' + ', '.join(missing))
        if any(item['truncated'] for item in bundle['files']):
            raise ValueError('Each Delivery Planning review document must be at most 50,000 characters')
    if decision=='approve' and sid=='requirements' and not any(x['path'].startswith('specifications/functional/') for x in bundle['files']):
        raise ValueError('No functional specification found in ai-dlc/specifications/functional/')
    if (imported_review or any(item['path'].startswith('standards/') for item in bundle['files'])
            or sid in ('requirements','business-intent','architecture-hld','detailed-design','delivery-planning','code')):
        if not expected_fingerprint or expected_fingerprint!=bundle['fingerprint']:
            raise ValueError('Review content changed or was not loaded; reopen the review before deciding')
    d=workspace_path(pid, st)/'ai-dlc/lifecycle/approvals'
    if d.resolve() != d: raise ValueError('Approval directory uses a redirected path')
    d.mkdir(parents=True,exist_ok=True)
    nums=[]
    for f in d.glob('APR-*.json'):
        m=re.search(r'APR-(\d+)',f.stem)
        if m: nums.append(int(m.group(1)))
    aid=f'APR-{max(nums+[0])+1:03d}'
    rec={'id':aid,'project':pid,'stage':sid,'subject':{'type':'Stage Review','id':sid},'requiredRole':rid,'status':'approved' if decision=='approve' else ('changes-requested' if decision=='changes' else 'rejected'),'decision':decision,'approver':uid,'approverName':user(uid)['name'],'comment':comment,'timestamp':now(),'frameworkVersion':FRAMEWORK_VERSION,'reviewedArtifacts':[{'path':x['path'],'sha256':x['sha256']} for x in bundle['files']],'reviewFingerprint':bundle['fingerprint']}
    rec.update(review_request(st, sid), requestTitle=review_title(sid))
    if bundle['adrReviews']:
        rec['adrReviewIds'] = bundle['adrReviews']
    rec['subject']['title'] = rec['requestTitle']
    replace_json(d / f'{aid}.json', rec)
    st.get('reviewRequests', {}).pop(sid, None)
    if decision=='approve':
        st['stages'][sid]['status']='completed'; st['stages'][sid]['approvedBy']=uid; st['stages'][sid]['approvalId']=aid
        recovery.pop(sid, None)
        if reopened:
            prior_ids = set(st.get('supersededApprovalIds', []))
            prior_ids.update(reopened['priorApprovalIds'])
            st['supersededApprovalIds'] = sorted(prior_ids)
            nxt = reopened['resumeStage']
            st.pop('reopenedStage')
            st['currentStage'] = nxt
        else:
            nxt=next_required(st,sid); st['currentStage']=nxt
            enforce_standard_stages(st)
            enforce_connector_stages(st, st['currentStage'])
        if nxt in recovery:
            record_review_request(st, nxt, uid)
    else:
        st['stages'][sid]['status']='in-review' if imported_review else 'in-progress'; st['currentStage']=sid
    st['updatedAt']=now(); save_state(pid, st)
    audit(uid,'Approved stage' if decision=='approve' else ('Requested changes' if decision=='changes' else 'Rejected stage'),pid,f'{sid} {aid}')
    return {'approval':rec,'state':st}

REOPENABLE_STAGES = {'requirements', 'code'}


def revise_completed_stage(pid, actor, body):
    state = registration(pid)
    stage = body.get('stage')
    if not isinstance(stage, str) or stage not in REOPENABLE_STAGES:
        raise ValueError('Choose Requirements or Code')
    if not (has_role(actor, pid, 'project-admin') or has_role(actor, pid, ROLE_FOR_STAGE[stage])):
        raise PermissionError('Project Administrator or the stage approver role required')
    if state.get('importedHistory') or state.get('importReviewStages'):
        raise ValueError('Complete imported project revalidation first')
    if body.get('action') == 'submit':
        if state.get('reopenedStage', {}).get('stage') != stage or state['stages'][stage]['status'] != 'in-progress':
            raise ValueError('This stage has no open revision to submit')
        state['stages'][stage]['status'] = 'in-review'
        record_review_request(state, stage, actor)
        action = 'Submitted reopened stage'
    elif body.get('action') == 'reopen':
        reason = body.get('reason')
        if state.get('reopenedStage'):
            raise ValueError('Finish the current stage revision first')
        if normalize_status(state.get('stages', {}).get(stage)) != 'completed':
            raise ValueError('Only completed stages can be reopened')
        if not isinstance(reason, str) or not reason.strip() or len(reason) > 3000:
            raise ValueError('Provide a revision reason of up to 3,000 characters')
        state['reopenedStage'] = {
            'stage': stage, 'resumeStage': state['currentStage'], 'reason': reason.strip(),
            'priorApprovalIds': [row['id'] for row in approval_files(pid)
                                 if row.get('stage') == stage and row.get('status') == 'approved'
                                 and isinstance(row.get('id'), str)],
        }
        state['currentStage'] = stage
        state['stages'][stage]['status'] = 'in-progress'
        action = 'Reopened completed stage'
    else:
        raise ValueError('Choose reopen or submit')
    state['updatedAt'] = now()
    save_state(pid, state)
    audit(actor, action, pid, f'{stage}: {state["reopenedStage"]["reason"]}')
    return state


def artifact(pid,sid):
    bundle=review_bundle(pid,sid)
    history = sorted((row for row in approval_files(pid) if row.get('stage') == sid),
                     key=lambda row: (recorded_time(row.get('timestamp')) or 0, str(row.get('id') or '')))
    latest = history[-1] if history else {}
    previous_files = {item['path']: item['sha256'] for item in (latest.get('reviewedArtifacts') or [])
                      if isinstance(item, dict) and isinstance(item.get('path'), str) and item.get('sha256')}
    current_files = {item['path']: item['sha256'] for item in bundle['files']}
    for item in bundle['files']:
        versions = []
        for decision in history:
            digest = next((entry.get('sha256') for entry in (decision.get('reviewedArtifacts') or [])
                           if isinstance(entry, dict) and entry.get('path') == item['path']), None)
            if digest and (not versions or versions[-1] != digest):
                versions.append(digest)
        item['reviewVersion'] = len(versions) + int(not versions or versions[-1] != item['sha256'])
        item['reviewChange'] = (
            'uncompared' if not previous_files else
            'added' if item['path'] not in previous_files else
            'unchanged' if previous_files[item['path']] == item['sha256'] else 'changed'
        )
    revision = {
        'previousFingerprint': latest.get('reviewFingerprint') if previous_files else None,
        'removed': sorted(previous_files.keys() - current_files.keys()),
        'history': [{key: row.get(key) for key in ('id', 'status', 'comment', 'timestamp', 'approverName', 'approver')}
                    for row in reversed(history[-20:])],
    }
    return {'path':', '.join(x['path'] for x in bundle['files']) or '(no review artifacts)',
            'content':'\n\n'.join('FILE: '+x['path']+'\nSHA256: '+x['sha256']+'\n\n'+x.get('content','Supporting document') for x in bundle['files']) or 'No review artifacts found yet.',
            'fingerprint':bundle['fingerprint'],'files':[{'path':x['path'],'sha256':x['sha256']} for x in bundle['files']],
            'documents':bundle['files'],'validationErrors':bundle['validationErrors'],
            'revision':revision}

def record_token_usage(pid, actor, body):
    record = registration(pid)
    if record.get('importedHistory'):
        raise ValueError('Resume the imported project before recording usage')
    stage = body.get('stage')
    if not any(item['id'] == stage for item in L['stages']):
        raise ValueError('Select a lifecycle stage')
    agent = body.get('agent')
    source = body.get('source')
    if any(not isinstance(value, str) or not value.strip() or len(value) > 120
           for value in (agent, source)):
        raise ValueError('Enter an agent name and the source of the measured count')
    counts = {key: body[key] for key in ('inputTokens', 'outputTokens', 'totalTokens') if key in body}
    if not counts or any(type(value) is not int or not 0 <= value <= 10**12 for value in counts.values()):
        raise ValueError('Enter at least one nonnegative whole token count')
    if 'totalTokens' not in counts and not {'inputTokens', 'outputTokens'} <= counts.keys():
        raise ValueError('Enter a total or both input and output counts')
    folder = workspace_path(pid, record) / 'ai-dlc/evidence/agent-activity'
    if folder.resolve() != folder:
        raise ValueError('Agent activity uses a redirected path')
    folder.mkdir(parents=True, exist_ok=True)
    run_id = 'usage-' + uuid4().hex
    entry = {
        'runId': run_id, 'stage': stage, 'agent': agent.strip(), 'timestamp': now(),
        'recordedBy': actor, 'recordedByName': user(actor)['name'],
        'summary': 'Token usage entered manually',
        'tokenUsage': {**counts, 'source': source.strip()},
    }
    replace_json(folder / f'{run_id}.json', entry)
    audit(actor, 'Recorded agent token usage', pid, f'{stage} {run_id}')
    return entry


def agent_activity(pid):
    base=workspace_path(pid)/'ai-dlc'; records=[]
    for f in sorted((base/'evidence/agent-activity').glob('*.json')):
        if not stage_file(base, f): continue
        entry=readj(f,None)
        if not isinstance(entry, dict): continue
        usage = entry.get('tokenUsage')
        counts = {key: usage[key] for key in ('inputTokens', 'outputTokens', 'totalTokens')
                  if isinstance(usage, dict) and type(usage.get(key)) is int and usage[key] >= 0}
        if 'totalTokens' not in counts and 'inputTokens' in counts and 'outputTokens' in counts:
            counts['totalTokens'] = counts['inputTokens'] + counts['outputTokens']
        if counts and isinstance(usage.get('source'), str):
            counts['source'] = usage['source']
        records.append(dict(entry, kind='agent', source=f.relative_to(base).as_posix(), tokenUsage=counts or None))
    return records


def activity(pid):
    records = agent_activity(pid)
    records.extend(dict(item, kind='approval', source='lifecycle/approvals')
                   for item in approvals_for(pid, records))
    return sorted(records, key=lambda item: str(item.get('timestamp') or item.get('recordedAt') or
                                               item.get('requestedAt') or ''), reverse=True)


ADR_DIRECTORIES = ('architecture/decisions', 'design/decisions')


def adr_path(path):
    return isinstance(path, str) and any(
        path.startswith(directory + '/') and re.fullmatch(r'ADR-[^/\\]+\.md', path[len(directory) + 1:])
        for directory in ADR_DIRECTORIES)


def current_adr_review(state, path, digest):
    reviews = state.get('adrReviews', {}).get(path, [])
    last = next((row for row in reversed(reviews) if row['action'] != 'comment'), None)
    return last if last and last['sha256'] == digest else None


def review_adr(pid, actor, body):
    state = registration(pid)
    path = body.get('path')
    if not adr_path(path):
        raise ValueError('Select an ADR')
    base = workspace_path(pid, state) / 'ai-dlc'
    file = base / path
    if not stage_file(base, file):
        raise ValueError('ADR not found')
    document = artifact_entry(base, file)
    if 'action' not in body:
        return {'document': document, 'history': state.get('adrReviews', {}).get(path, []),
                'canReview': not state.get('importedHistory') and has_role(actor, pid, 'architect'),
                'canExempt': not state.get('importedHistory') and is_admin(actor)}
    action = body['action']
    if action not in ('approve', 'reject', 'changes', 'comment', 'exempt'):
        raise ValueError('Select an ADR review action')
    if state.get('importedHistory') or not (is_admin(actor) if action == 'exempt' else has_role(actor, pid, 'architect')):
        raise PermissionError('An Architect can review an ADR. A Platform Administrator can exempt it.')
    comment = body.get('comment', '')
    if not isinstance(comment, str) or len(comment) > 3000 or (action != 'approve' and not comment.strip()):
        raise ValueError('Provide a comment or rationale of up to 3,000 characters')
    if document['sha256'] != body.get('sha256') or document['truncated']:
        raise ValueError('Reopen the ADR to review its current complete content')
    entry = {'id': 'ADR-REVIEW-' + uuid4().hex, 'action': action, 'sha256': document['sha256'],
             'actor': actor, 'actorName': user(actor)['name'], 'timestamp': now(), 'comment': comment.strip()}
    state.setdefault('adrReviews', {}).setdefault(path, []).append(entry)
    replace_json(D / f'{pid}.json', state)
    audit(actor, 'Recorded ADR review', pid, f'{path} {action} {entry["id"]}')
    return entry


HOLD_ROLES = {'architect': 'architect', 'product owner': 'product-owner'}


def planning_holds(pid):
    state = registration(pid)
    base = workspace_path(pid, state) / 'ai-dlc'
    path = base / 'planning/dependencies.md'
    if not stage_file(base, path) or path.stat().st_size > 200000:
        return []
    holds = []
    for line in path.read_text(encoding='utf-8-sig', errors='replace').splitlines():
        match = re.fullmatch(r'\s*\|\s*(H-\d+[^|]*)\|([^|]+)\|(.+)\|\s*', line)
        if not match:
            continue
        title, owner, description = (part.strip() for part in match.groups())
        roles = [HOLD_ROLES.get(role.strip().lower()) for role in owner.split('/')]
        digest = hashlib.sha256(line.strip().encode()).hexdigest()
        responses = state.get('holdResponses', {}).get(digest, [])
        latest = {row['role']: row['action'] for row in responses if row['action'] != 'comment'}
        holds.append({'id': digest, 'title': title, 'owner': owner, 'description': description,
                      'roles': roles if all(roles) else [], 'responses': responses,
                      'status': 'confirmed' if all(roles) and all(latest.get(role) == 'confirm' for role in roles) else 'open'})
    return holds


def respond_to_hold(pid, actor, body):
    state = registration(pid)
    hold = next((row for row in planning_holds(pid) if row['id'] == body.get('hold')), None)
    if not hold:
        raise ValueError('This hold changed or is no longer present. Reopen Delivery Planning.')
    role, action, comment = (body.get(key) for key in ('role', 'action', 'comment'))
    if state.get('importedHistory') or role not in hold['roles'] or not has_role(actor, pid, role):
        raise PermissionError('A designated hold owner must respond')
    if action not in ('confirm', 'changes', 'comment') or not isinstance(comment, str) or not comment.strip() or len(comment) > 3000:
        raise ValueError('Choose a response and provide a note of up to 3,000 characters')
    entry = {'role': role, 'action': action, 'actorName': user(actor)['name'],
             'actor': actor, 'comment': comment.strip(), 'timestamp': now()}
    state.setdefault('holdResponses', {}).setdefault(hold['id'], []).append(entry)
    replace_json(D / f'{pid}.json', state)
    audit(actor, 'Responded to Delivery Planning hold', pid, f'{hold["title"]}: {action}')
    return entry


def fm(f,typ,proj,base):
    text = f.read_text(encoding='utf-8-sig', errors='replace')
    metadata = {}
    fields = {'id': 'id', 'title': 'title', 'status': 'status', 'owner': 'owner',
              'decision owner': 'owner', 'ownertype': 'ownerType', 'owner type': 'ownerType',
              'agent': 'agent', 'approvers': 'approvers'}
    front = re.match(r'\A---[ \t]*\n(.*?)\n---[ \t]*(?:\n|\Z)', text, re.S)
    if front:
        for line in front[1].splitlines():
            key, sep, value = line.partition(':')
            field = fields.get(key.strip().lower())
            value = value.strip()
            if value.startswith('"'):
                try:
                    decoded = json.loads(value)
                    if isinstance(decoded, str):
                        value = decoded
                except ValueError:
                    value = value.strip('"')
            else:
                value = value.strip("'")
            value = value.strip()
            if sep and field and value:
                metadata[field] = value
        text = text[front.end():]

    fallback = {}
    for line in text.splitlines():
        match = re.fullmatch(r'[ \t]*(?:[-*][ \t]+)?(?:\*\*|__)?'
                             r'(id|title|status|owner|decision owner|owner type|agent|approvers)(?::(?:\*\*|__)?[ \t]*'
                             r'|(?:\*\*|__)?[ \t]*(?::|—|–|[ \t]-)[ \t]*)(.+)', line, re.I)
        table = re.fullmatch(r'[ \t]*\|[ \t]*(id|title|status|owner|decision owner|approvers)'
                             r'[ \t]*\|[ \t]*([^|]+)[ \t]*\|', line, re.I)
        item = match or table
        if item:
            fallback.setdefault(fields[item[1].lower()], item[2].strip().strip('*_').strip())
    for section in re.finditer(r'^#{2,6}[ \t]+(status|owner|decision owner)[ \t]*\n'
                               r'(?:[ \t]*\n)*[ \t]*([^#\n][^\n]*)', text, re.I | re.M):
        fallback.setdefault(fields[section[1].lower()], section[2].strip().strip('*_').strip())
    fallback.update(metadata)
    decision_id = fallback.get('id') or f.stem
    heading = re.search(r'^#[ \t]+(.+)$', text, re.M)
    inferred_title = heading[1].strip() if heading else ''
    inferred_title = re.sub(r'^' + re.escape(decision_id) + r'\s*(?:[:—–-]\s*|$)', '', inferred_title, flags=re.I)
    return {'project': proj, 'type': typ, 'id': decision_id,
            'title': fallback.get('title') or inferred_title or decision_id,
            'status': re.sub(r'[\s_]+', '-', fallback.get('status') or 'unknown').lower(),
            'owner': fallback.get('owner') or fallback.get('agent') or 'Unrecorded',
            'ownerType': fallback.get('ownerType', '').lower() or ('agent' if fallback.get('agent') and not fallback.get('owner') else ''),
            'path': f.relative_to(base).as_posix(),
            'approvers': [part.strip() for part in fallback.get('approvers', '').strip('[]').split(',') if part.strip()]}


def add_human_decision(pid, actor, body):
    record = registration(pid)
    if record.get('importedHistory'):
        raise ValueError('Resume the imported project before adding a decision')
    kind = body.get('type')
    if kind not in ('ADR', 'PDR'):
        raise ValueError('Select ADR or PDR')
    role = 'architect' if kind == 'ADR' else 'product-owner'
    if not can_see(actor, pid) or not has_role(actor, pid, role):
        raise PermissionError(f'{ROLE_LABEL[role]} role required')
    title, content = body.get('title'), body.get('content')
    if (not isinstance(title, str) or not title.strip() or len(title) > 200
            or any(char in title for char in ('\n', '\r'))
            or not isinstance(content, str) or not content.strip() or len(content) > 48000):
        raise ValueError('Enter a title and Markdown decision document of up to 48,000 characters')
    root = workspace_path(pid, record) / 'ai-dlc'
    folder = root / ('architecture' if kind == 'ADR' else 'product') / 'decisions'
    if folder.resolve() != folder:
        raise ValueError('Decision directory uses a redirected path')
    folder.mkdir(parents=True, exist_ok=True)
    decision_folders = [root / directory for directory in ADR_DIRECTORIES] if kind == 'ADR' else [folder]
    ids = [int(match[1]) for directory in decision_folders for path in directory.glob(f'{kind}-*.md')
           if (match := re.fullmatch(rf'{kind}-(\d+)', path.stem))]
    decision_id = f'{kind}-{max(ids, default=0) + 1:03d}'
    path = folder / f'{decision_id}.md'
    content = content.removeprefix('\ufeff').replace('\r\n', '\n').replace('\r', '\n')
    front = re.match(r'\A---[ \t]*\n(.*?)\n---[ \t]*(?:\n|\Z)', content, re.S)
    kept = []
    if front:
        managed = {'id', 'title', 'status', 'owner', 'ownertype', 'owner type', 'decision owner', 'agent'}
        kept = [line for line in front[1].splitlines() if line.partition(':')[0].strip().lower() not in managed]
        content = content[front.end():]
    metadata = {'id': decision_id, 'title': title.strip(), 'status': 'proposed',
                'owner': user(actor)['name'], 'ownerType': 'human'}
    header = '\n'.join(f'{key}: {json.dumps(value, ensure_ascii=False)}' for key, value in metadata.items())
    with path.open('x', encoding='utf-8') as stream:
        stream.write('\n'.join(['---', header, *kept, '---', '', content.lstrip('\n')]))
    audit(actor, 'Added proposed decision', pid, decision_id)
    return fm(path, kind, pid, root)

FOUNDATION_CATEGORIES = ('business-domain', 'architecture', 'engineering', 'delivery', 'agent-governance', 'knowledge')


def enterprise_catalog():
    return readj(D.parent / 'enterprise-standards.json', [])


def publish_standard(actor, body):
    if not is_admin(actor):
        raise PermissionError('Platform Administrator required')
    keys = ('id', 'version', 'title', 'owner', 'category', 'content')
    if any(not isinstance(body.get(key), str) or not body[key].strip() for key in keys):
        raise ValueError('Provide an ID, version, title, owner, foundation, and Markdown text')
    standard = {key: body[key].strip() for key in keys}
    if not re.fullmatch(r'[A-Z][A-Z0-9-]{1,39}', standard['id']) or not re.fullmatch(r'[0-9][0-9A-Za-z.-]{0,39}', standard['version']):
        raise ValueError('Use a stable uppercase ID and a version beginning with a number')
    stages = body.get('stages')
    mandatory = body.get('mandatory')
    known = [item['id'] for item in L['stages']]
    if (standard['category'] not in FOUNDATION_CATEGORIES or len(standard['title']) > 160
            or len(standard['owner']) > 120 or len(standard['content']) > 40000
            or type(mandatory) is not bool or not isinstance(stages, list)
            or any(stage not in known for stage in stages) or (mandatory and not stages)):
        raise ValueError('Provide valid foundation metadata and select stages for mandatory evidence')
    catalog = enterprise_catalog()
    if any(row['id'] == standard['id'] and row['version'] == standard['version'] for row in catalog):
        raise ValueError('This standard version already exists. Publish a new version.')
    standard.update(mandatory=mandatory, stages=[stage for stage in known if stage in stages],
                    publishedBy=actor, publishedAt=now(),
                    sha256=hashlib.sha256(standard['content'].encode()).hexdigest())
    replace_json(D.parent / 'enterprise-standards.json', [*catalog, standard])
    audit(actor, 'Published enterprise standard', '', f'{standard["id"]}@{standard["version"]}')
    return standard


def pin_standard(pid, actor, body):
    state = registration(pid)
    if state.get('importedHistory'):
        raise ValueError('Resume the project before pinning standards')
    standard = next((row for row in enterprise_catalog()
                     if row['id'] == body.get('id') and row['version'] == body.get('version')), None)
    if not standard:
        raise ValueError('Published standard version not found')
    pins = state.setdefault('enterpriseStandards', {})
    prior = pins.get(standard['id'], {})
    if prior.get('mandatory') and prior.get('version') != standard['version'] and not is_admin(actor):
        raise PermissionError('Platform Administrator required to change a mandatory pin')
    root = workspace_path(pid, state) / 'ai-dlc'
    relative = f'standards/enterprise/{standard["id"]}/{standard["version"]}.md'
    path = root / relative
    manifest = root / 'standards/enterprise.json'
    if path.resolve() != path or manifest.resolve() != manifest:
        raise ValueError('Standards use a redirected path')
    path.parent.mkdir(parents=True, exist_ok=True)
    replace_file(path, standard['content'].encode())
    pins[standard['id']] = {key: value for key, value in standard.items() if key != 'content'}
    pins[standard['id']].update(path=relative, pinnedBy=actor, pinnedAt=now())
    replace_json(manifest, list(pins.values()))
    replace_json(D / f'{pid}.json', state)
    audit(actor, 'Pinned enterprise standard', pid, f'{standard["id"]}@{standard["version"]}')
    return list(pins.values())


def required_standards(state, stage):
    return [row for row in state.get('enterpriseStandards', {}).values()
            if row['mandatory'] and stage in row['stages']]


def enforce_standard_stages(state):
    target = state.get('currentStage')
    order = [item['id'] for item in L['stages']]
    if target not in order:
        return
    for sid in order[:order.index(target)]:
        if required_standards(state, sid) and normalize_status(state['stages'].get(sid)) not in (
                'completed', 'not-applicable', 'waived'):
            state['currentStage'] = sid
            return


def standard_evidence(base, state, stage):
    files, errors = [], []
    for standard in required_standards(state, stage):
        reference = f'{standard["id"]}@{standard["version"]}'
        source = base / standard['path']
        evidence = base / 'standards/evidence' / stage / (standard['id'] + '.md')
        if not stage_file(base, source) or attachment_entry(base, source)['sha256'] != standard['sha256']:
            errors.append(f'Restore the pinned standard {reference} in Project Settings')
            continue
        files.append(artifact_entry(base, source))
        if stage_file(base, evidence):
            report = artifact_entry(base, evidence)
            files.append(report)
            header, _, detail = report['content'].partition('\n')
            if not report['truncated'] and header.strip() == f'Standard: {reference}' and detail.strip():
                continue
        errors.append(f'Provide evidence for {reference} in {evidence.relative_to(base).as_posix()}')
    return files, errors


def framework_policy_entries():
    registered = readj(R / 'framework/policy-registry.json', {}).get('policies', [])
    guidance = [
        ('BUS-GUIDANCE', 'Business and Solution Boundary', 'business', 'framework/core/business-solution-boundary.md'),
        ('ARCH-PRINCIPLES', 'Framework Operating Principles', 'architecture', 'framework/core/operating-principles.md'),
        ('RETRY-GUIDANCE', 'Retry and Remediation', 'delivery', 'framework/orchestration/retry-policy.md'),
        ('APPLICABILITY', 'Lifecycle Applicability', 'governance', 'framework/governance/lifecycle-applicability.md'),
        ('IDENTITY', 'Identity and Authorization', 'governance', 'framework/identity/identity-authorization.md'),
    ]
    return [*registered, *(dict(id=sid, name=name, category=category, file=file)
                           for sid, name, category, file in guidance)]


def intent_submission_block(state, actor):
    if state.get('importedHistory'):
        return 'Resume the imported project before submitting Business Intent.'
    status = normalize_status(state.get('stages', {}).get('business-intent'))
    if status == 'completed':
        return 'Business Intent is already approved.'
    if status == 'in-review':
        return 'Business Intent is already awaiting review.'
    if state.get('currentStage') != 'business-intent' or status not in ('not-started', 'in-progress'):
        return 'Business Intent submission is unavailable at the current stage.'
    if not has_role(actor, state['projectId'], 'product-owner'):
        return 'A Product Owner can submit Business Intent for this project.'
    return ''


class H(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header('Cache-Control','no-store, max-age=0')
        super().end_headers()
    def translate_path(self,path): return str(U/(urlparse(path).path.lstrip('/') or 'index.html'))
    def j(self,o,c=200):
        b=json.dumps(o).encode(); self.send_response(c); self.send_header('Content-Type','application/json'); self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
    def body(self):
        n=int(self.headers.get('Content-Length','0'))
        if not 0 <= n <= 15 * 1024 * 1024:
            raise ValueError('Request exceeds the 15 MiB limit')
        data = json.loads(self.rfile.read(n) or b'{}')
        if not isinstance(data, dict):
            raise ValueError('Expected a JSON object')
        return data
    def uid(self): return self.headers.get('X-AIDLC-User','')
    def do_GET(self):
        p=urlparse(self.path).path; qs=parse_qs(urlparse(self.path).query); uid=self.uid()
        if p == '/api/ui-design-context':
            pid = qs.get('project', [''])[0]
            if not can_see(uid, pid):
                return self.j({'error':'Project membership required'}, 403)
            try:
                return self.j(ui_context(pid))
            except (OSError, ValueError) as error:
                return self.j({'error':str(error)}, 400)
        if p=='/api/runtime': return self.j({'version':FRAMEWORK_VERSION,'applicationFolder':str(R),'uiFolder':str(U),'serverFile':str(Path(__file__).resolve())})
        if p=='/api/lifecycle': return self.j(L)
        if p=='/api/registry': return self.j(REG)
        if p=='/api/framework-policies':
            if not user(uid):
                return self.j({'error':'Sign in to view framework policies'},403)
            entries = framework_policy_entries()
            policy_id = qs.get('id', [''])[0]
            if not policy_id:
                return self.j(entries)
            policy = next((item for item in entries if item['id'] == policy_id), None)
            if policy:
                path = (R / policy['file']).resolve()
                if path.is_relative_to((R / 'framework').resolve()) and path.is_file():
                    return self.j(dict(policy, content=path.read_text(encoding='utf-8')))
            return self.j({'error':'Policy document not found'},404)
        if p=='/api/enterprise-standards':
            if not user(uid):
                return self.j({'error':'Sign in to view Enterprise Foundations'},403)
            return self.j(enterprise_catalog())
        if p=='/api/profiles': return self.j(PROFILES)
        if p=='/api/users': return self.j(users())
        if p=='/api/me': return self.j(user(uid) or {})
        if p=='/api/projects':
            states = [workspace_state(x.stem) for x in D.glob('*.json') if can_see(uid,x.stem)]
            return self.j([dict(state, intentSubmissionBlock=intent_submission_block(state, uid)) for state in states])
        if p.startswith('/api/projects/'):
            pid=p.split('/')[3] if len(p.split('/'))>3 else ''
            if not can_see(uid,pid): return self.j({'error':'forbidden'},403)
            if p.endswith('/members'):
                ud=users(); return self.j([{'id':u['id'],'name':u['name'],'roles':u.get('memberships',{}).get(pid,[])} for u in ud['users'] if pid in u.get('memberships',{})])
            if not (D / f'{pid}.json').is_file():
                return self.j({'error':'not found'},404)
            return self.j(workspace_state(pid))
        if p=='/api/approvals': return self.j([a for a in approvals_for() if can_see(uid,a['project'])])
        if p=='/api/activity':
            pid=parse_qs(urlparse(self.path).query).get('project',[''])[0]
            return self.j(activity(pid) if can_see(uid,pid) else {'error':'forbidden'},200 if can_see(uid,pid) else 403)
        if p=='/api/intent/attachment':
            pid=qs.get('project',[''])[0]; filename=qs.get('file',[''])[0]
            if not can_see(uid,pid):
                return self.j({'error':'forbidden'},403)
            try:
                base = workspace_path(pid) / 'ai-dlc'
            except ValueError:
                return self.j({'error':'Project not found'},404)
            path = next((item for item in attachment_paths(base) if item.name == filename), None)
            if path is None:
                return self.j({'error':'Supporting document not found'},404)
            with path.open('rb') as stream:
                self.send_response(200)
                self.send_header('Content-Type', 'application/octet-stream')
                self.send_header('Content-Disposition', f'attachment; filename="{path.name}"')
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.end_headers()
                shutil.copyfileobj(stream, self.wfile)
            return
        if p=='/api/artifact':
            pid=qs.get('project',[''])[0]; sid=qs.get('stage',[''])[0]
            return self.j(artifact(pid,sid) if can_see(uid,pid) else {'error':'forbidden'},200 if can_see(uid,pid) else 403)
        if p=='/api/design-diagram':
            pid=qs.get('project',[''])[0]; relative=qs.get('file',[''])[0]
            if not can_see(uid,pid):
                return self.j({'error':'forbidden'},403)
            try:
                base = workspace_path(pid) / 'ai-dlc'
                path = base / relative
                in_diagrams = any(path.resolve().is_relative_to(base / folder)
                                  for folder in DIAGRAM_DIRECTORIES.values())
                if not in_diagrams or not diagram_file(base, path):
                    return self.j({'error':'Diagram not found'},404)
                data = path.read_bytes()
            except (OSError, ValueError):
                return self.j({'error':'Diagram not found'},404)
            if hashlib.sha256(data).hexdigest() != qs.get('sha256',[''])[0]:
                return self.j({'error':'Diagram changed. Reopen the review.'},409)
            self.send_response(200)
            self.send_header('Content-Type', 'image/png' if path.suffix.lower() == '.png' else 'application/octet-stream')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if p=='/api/stage-documents':
            pid=qs.get('project',[''])[0]
            sid=qs.get('stage',[''])[0]
            if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', pid) or not any(stage['id']==sid for stage in L['stages']):
                return self.j({'error':'Unknown project or stage'},404)
            if not can_see(uid,pid):
                return self.j({'error':'forbidden'},403)
            return self.j(stage_documents(pid,sid))
        if p=='/api/audit':
            rows=readj(AF,[]); return self.j([x for x in rows if not x.get('project') or can_see(uid,x.get('project')) or is_admin(uid)])
        if p=='/api/decisions/review':
            pid = qs.get('project', [''])[0]
            if not can_see(uid, pid):
                return self.j({'error':'Project membership required'},403)
            try:
                return self.j(review_adr(pid, uid, {'path':qs.get('path', [''])[0]}))
            except ValueError as error:
                return self.j({'error':str(error)},400)
        if p=='/api/decisions':
            o=[]
            for file in D.glob('*.json'):
                pid = file.stem
                if not can_see(uid,pid): continue
                base = workspace_path(pid) / 'ai-dlc'
                for typ,sub in [*(('ADR', directory) for directory in ADR_DIRECTORIES), ('PDR','product/decisions')]:
                    for f in (base/sub).glob('*.md'):
                        if not stage_file(base, f):
                            continue
                        row = fm(f,typ,pid,base)
                        if adr_path(row['path']):
                            digest = attachment_entry(base, f)['sha256']
                            row['adrReview'] = current_adr_review(registration(pid), row['path'], digest)
                        o.append(row)
            return self.j(o)
        return super().do_GET()
    @workspace_transaction
    def do_POST(self):
        p=urlparse(self.path).path; uid=self.uid()
        try:
            b=self.body()
            if p == '/api/projects/stage-revision':
                pid = b.get('project')
                if not isinstance(pid, str) or not can_see(uid, pid):
                    return self.j({'error':'Project membership required'},403)
                return self.j(revise_completed_stage(pid, uid, b))
            if p == '/api/enterprise-standards':
                return self.j(publish_standard(uid, b),201)
            if p == '/api/projects/enterprise-standards':
                pid = b.get('project')
                if not isinstance(pid, str) or not can_see(uid,pid) or not has_role(uid,pid,'project-admin'):
                    return self.j({'error':'Project Administrator required'},403)
                return self.j(pin_standard(pid, uid, b))
            if p in ('/api/decisions/review', '/api/planning/holds'):
                pid = b.get('project')
                if not isinstance(pid, str) or not can_see(uid, pid):
                    return self.j({'error':'Project membership required'},403)
                action = review_adr if p.endswith('/review') else respond_to_hold
                return self.j(action(pid, uid, b),201)
            if p == '/api/decisions':
                pid = b.get('project')
                if not isinstance(pid, str) or not can_see(uid, pid):
                    return self.j({'error':'Project membership required'}, 403)
                return self.j(add_human_decision(pid, uid, b), 201)
            if p == '/api/ui-design-context':
                pid = b.get('project')
                if not isinstance(pid, str) or not has_role(uid, pid, 'project-admin'):
                    return self.j({'error':'Project Administrator required'}, 403)
                return self.j(update_ui_context(pid, uid, b))
            if p=='/api/activity/token-usage':
                pid = b.get('project')
                if not isinstance(pid, str) or not can_see(uid, pid):
                    return self.j({'error':'Project membership required'},403)
                return self.j(record_token_usage(pid, uid, b),201)
            if p=='/api/projects':
                if not (is_admin(uid) or 'project-creator' in global_roles(uid)): return self.j({'error':'project.create permission required'},403)
                return self.j(init(b.get('name',''),b.get('owner') or uid,b.get('workflow','greenfield'),b.get('description',''),b.get('members'),b.get('ide','kiro'),b.get('intent'),b.get('location'),b.get('attachments')),201)
            if p=='/api/projects/import':
                if not (is_admin(uid) or 'project-creator' in global_roles(uid)):
                    return self.j({'error':'project.create permission required'},403)
                return self.j(import_workspace(b.get('location'), uid),201)
            if p=='/api/tests/rerun':
                pid = b.get('project')
                if not isinstance(pid, str) or not has_role(uid,pid,'project-admin'):
                    return self.j({'error':'Project Administrator required'},403)
                return self.j(request_test_rerun(pid, uid))
            if p=='/api/projects/stage-connector':
                pid = b.get('project')
                if not isinstance(pid, str) or not has_role(uid,pid,'project-admin'):
                    return self.j({'error':'Project Administrator required'},403)
                return self.j(save_stage_connector(pid, uid, b))
            if p in ('/api/projects/review-import', '/api/projects/update-framework'):
                pid = b.get('project')
                if not isinstance(pid, str) or not has_role(uid,pid,'project-admin'):
                    return self.j({'error':'Project Administrator required'},403)
                action = begin_import_review if p.endswith('/review-import') else update_framework
                return self.j(action(pid, uid))
            if p=='/api/intent/submit':
                pid=b.get('project','')
                if not isinstance(pid, str) or not can_see(uid,pid) or not has_role(uid,pid,'product-owner'):
                    return self.j({'error':'Product Owner role required'},403)
                reason = intent_submission_block(registration(pid), uid)
                if reason:
                    return self.j({'error':reason},400)
                st=workspace_state(pid)
                reason = intent_submission_block(st, uid)
                if reason:
                    return self.j({'error':reason},400)
                base=workspace_path(pid, st)/'ai-dlc'
                f=base/'product/product-intent.md'
                if not stage_file(base, f) or not f.read_text(encoding='utf-8').strip(): return self.j({'error':'Business intent is empty'},400)
                st['stages']['business-intent']['status']='in-review';st['updatedAt']=now()
                if 'business-intent' not in st.get('reviewRequests', {}):
                    record_review_request(st, 'business-intent', uid)
                save_state(pid, st)
                audit(uid,'Submitted Business Intent for review',pid)
                return self.j(st)
            if p=='/api/approvals/decision': return self.j(approve(b['project'],b['stage'],uid,b['decision'],b.get('comment',''),b.get('fingerprint')))
            if p=='/api/users':
                if not is_admin(uid): return self.j({'error':'Platform Administrator required'},403)
                ud=users(); nid=slug(b.get('name','user')); base=nid; i=2
                while any(x['id']==nid for x in ud['users']): nid=f'{base}-{i}'; i+=1
                ud['users'].append({'id':nid,'name':b.get('name','New User'),'enabled':True,'globalRoles':b.get('globalRoles',[]),'memberships':{}}); save_users(ud); audit(uid,'Created test user','',nid); return self.j(ud,201)
            if p=='/api/reset-project':
                pid=b['project']
                if not has_role(uid,pid,'project-admin'): return self.j({'error':'Project Administrator required'},403)
                old=registration(pid)
                if old.get('externalWorkspace') or workspace_path(pid, old) != P.resolve() / pid:
                    return self.j({'error':'Reset is available only for internal demo workspaces'},400)
                name=old['name']; desc=old.get('description',''); wf=old.get('workflow','greenfield'); ide=old.get('ide','kiro')
                # preserve memberships, recreate workspace and state without changing user map
                if (P/pid).exists(): shutil.rmtree(P/pid)
                if (D/f'{pid}.json').exists(): (D/f'{pid}.json').unlink()
                for f in FS: (P/pid/'ai-dlc'/f).mkdir(parents=True,exist_ok=True)
                defs=profile_defaults(wf); stages={x['id']:{'status':defs.get(x['id'],'not-started'),'applicability':'not-applicable' if defs.get(x['id'])=='not-applicable' else 'required'} for x in L['stages']}
                for sid,v in defs.items():
                    if v=='not-applicable': stages[sid]['reason']='Workflow baseline: no existing system/process discovery required; may be refined by Orchestrator from project context.'
                st={'projectId':pid,'name':name,'description':desc,'frameworkVersion':FRAMEWORK_VERSION,'mode':'local-sandbox','ide':ide,'workflow':wf,'currentStage':'business-intent','stages':stages,'createdAt':now()}
                (D/f'{pid}.json').write_text(json.dumps(st,indent=2)); (P/pid/'ai-dlc/lifecycle/lifecycle-state.json').write_text(json.dumps(st,indent=2)); (P/pid/'ai-dlc/product/product-intent.md').write_text('# Product Intent\n\nStatus: not-started\n\nDescribe business outcome, stakeholders, constraints and measurable success.\n'); project_adapter(P/pid,ide); audit(uid,'Reset project',pid); return self.j(st)
        except PermissionError as e:return self.j({'error':str(e)},403)
        except Exception as e:return self.j({'error':str(e)},400)
        return self.j({'error':'not found'},404)
    def do_PUT(self):
        p=urlparse(self.path).path; uid=self.uid(); b=self.body()
        if p.startswith('/api/users/'):
            if not is_admin(uid): return self.j({'error':'Platform Administrator required'},403)
            tid=p.split('/')[-1]; ud=users(); u=next((x for x in ud['users'] if x['id']==tid),None)
            if not u:return self.j({'error':'not found'},404)
            for k in ['name','enabled','globalRoles','memberships']:
                if k in b:u[k]=b[k]
            save_users(ud); audit(uid,'Updated test user','',tid); return self.j(u)
        if p.startswith('/api/projects/') and p.endswith('/members'):
            pid=p.split('/')[3]
            if not has_role(uid,pid,'project-admin'): return self.j({'error':'Project Administrator required'},403)
            ud=users(); assignments=b.get('assignments',[])
            for u in ud['users']: u.setdefault('memberships',{}).pop(pid,None)
            for a in assignments:
                u=next((x for x in ud['users'] if x['id']==a['userId']),None)
                if u:u.setdefault('memberships',{})[pid]=a.get('roles',[])
            save_users(ud); audit(uid,'Updated project members',pid); return self.j({'ok':True})
        return self.j({'error':'not found'},404)
    @workspace_transaction
    def do_DELETE(self):
        p=urlparse(self.path).path; uid=self.uid()
        if p.startswith('/api/projects/'):
            pid=p.split('/')[-1]
            if not has_role(uid,pid,'project-admin'): return self.j({'error':'Project Administrator required'},403)
            try: record = registration(pid)
            except ValueError as error: return self.j({'error':str(error)},404)
            if not record.get('externalWorkspace'):
                q = workspace_path(pid, record)
                if q != P.resolve() / pid: return self.j({'error':'Unexpected internal workspace path'},400)
                if q.exists(): shutil.rmtree(q)
            if (D/f'{pid}.json').exists(): (D/f'{pid}.json').unlink()
            ud=users()
            for u in ud['users']: u.setdefault('memberships',{}).pop(pid,None)
            save_users(ud); audit(uid,'Unregistered project' if record.get('externalWorkspace') else 'Deleted project',pid); return self.j({'ok':True})
        if p.startswith('/api/users/'):
            if not is_admin(uid): return self.j({'error':'Platform Administrator required'},403)
            tid=p.split('/')[-1]; ud=users(); ud['users']=[x for x in ud['users'] if x['id']!=tid]; save_users(ud); audit(uid,'Deleted test user','',tid); return self.j({'ok':True})
        return self.j({'error':'not found'},404)

def op():
    try:webbrowser.open(URL)
    except:pass
if __name__ == '__main__':
    print('='*68); print(f' AI-DLC Framework v{FRAMEWORK_VERSION} - Governed Multi-User AI-DLC'); print('='*68); print(' URL:',URL); print(' Local identity simulation + RBAC + approvals + applicability'); print(' Stop: Ctrl+C'); print('='*68)
    try:s=ThreadingHTTPServer((HOST,PORT),H)
    except OSError as e: print('ERROR:',e); sys.exit(1)
    if cfg.get('open_browser',True): threading.Timer(.6,op).start()
    try:s.serve_forever()
    except KeyboardInterrupt: print('\nStopping...')
    finally:s.server_close()
