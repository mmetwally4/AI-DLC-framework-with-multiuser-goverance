import base64
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import server


class ExternalWorkspaceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.external = root / 'external'
        registrations = root / 'registrations'
        self.external.mkdir()
        registrations.mkdir()
        users = root / 'users.json'
        users.write_text(json.dumps({'roles': [], 'users': [
            {'id': 'creator', 'name': 'Creator', 'globalRoles': ['project-creator']},
            {'id': 'viewer', 'name': 'Viewer'},
            {'id': 'platform', 'name': 'Platform', 'globalRoles': ['platform-admin']},
        ]}), encoding='utf-8')
        overrides = patch.multiple(
            server, P=root / 'internal', D=registrations,
            UF=users, AF=root / 'audit.json', HOST='127.0.0.1',
        )
        overrides.start()
        self.addCleanup(overrides.stop)
        http = server.ThreadingHTTPServer(('127.0.0.1', 0), server.H)
        thread = threading.Thread(target=http.serve_forever)
        thread.start()
        self.addCleanup(http.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(http.shutdown)
        self.url = f'http://127.0.0.1:{http.server_port}'

    def api(self, route, body=None, method=None, actor='creator'):
        request = Request(
            self.url + '/api/' + route,
            data=json.dumps(body).encode() if body is not None else None,
            headers={'Content-Type': 'application/json', 'X-AIDLC-User': actor},
            method=method,
        )
        try:
            with urlopen(request, timeout=10) as response:
                return response.status, json.load(response)
        except HTTPError as error:
            with error:
                return error.code, json.load(error)

    def test_external_creation_artifacts_and_unregistration(self):
        status, project = self.api('projects', {
            'name': 'External Example', 'ide': 'vscode-codex',
            'location': str(self.external), 'intent': {'problem': 'Manual intake'},
        })
        self.assertEqual(status, 201, project)
        workspace = self.external / 'external-example'
        self.assertEqual(project['workspacePath'], str(workspace))
        intent = workspace / 'ai-dlc/product/product-intent.md'
        route = 'stage-documents?project=external-example&stage=business-intent'
        self.assertIn('Manual intake', self.api(route)[1]['files'][0]['content'])
        self.assertEqual(self.api(route, actor='viewer')[0], 403)
        self.assertEqual(self.api('reset-project', {'project': 'external-example'})[0], 400)
        self.assertEqual(self.api('projects/external-example', method='DELETE')[0], 200)
        self.assertTrue(intent.is_file())
        self.assertEqual(self.api('projects')[1], [])

    def test_claude_adapter_creation_import_and_refresh(self):
        status, project = self.api('projects', {
            'name': 'Claude Example', 'ide': 'vscode-claude',
            'location': str(self.external),
        })
        self.assertEqual(status, 201, project)
        self.assertEqual(project['ide'], 'vscode-claude')
        workspace = self.external / 'claude-example'
        instructions = workspace / 'CLAUDE.md'
        self.assertIn('Control Tower owns human approvals', instructions.read_text(encoding='utf-8'))
        skill = workspace / '.claude/skills/agent-requirements-agent/SKILL.md'
        self.assertIn('Respect CLAUDE.md', skill.read_text(encoding='utf-8'))
        self.assertTrue((workspace / '.claude/skills/business-process-modeling/SKILL.md').is_file())

        self.assertEqual(self.api('projects/claude-example', method='DELETE')[0], 200)
        lifecycle = workspace / 'ai-dlc/lifecycle/lifecycle-state.json'
        snapshot = json.loads(lifecycle.read_text(encoding='utf-8'))
        del snapshot['ide']
        lifecycle.write_text(json.dumps(snapshot), encoding='utf-8')
        status, imported = self.api('projects/import', {'location': str(workspace)})
        self.assertEqual(status, 201, imported)
        self.assertEqual(imported['ide'], 'vscode-claude')

        skill.unlink()
        status, update = self.api('projects/update-framework', {'project': 'claude-example'})
        self.assertEqual(status, 200, update)
        self.assertTrue(skill.is_file())
        self.assertEqual(json.loads(lifecycle.read_text(encoding='utf-8')), snapshot)

    def test_import_refresh_and_re_review(self):
        workspace = self.external / 'legacy'
        lifecycle = workspace / 'ai-dlc/lifecycle/lifecycle-state.json'
        lifecycle.parent.mkdir(parents=True)
        original = {
            'projectId': 'legacy', 'frameworkVersion': '0.8.2', 'ide': 'vscode-codex',
            'currentStage': 'code', 'stages': {'business-intent': {'status': 'completed'}},
        }
        lifecycle.write_text(json.dumps(original))
        agents = workspace / 'AGENTS.md'
        agents.write_text('Previous instructions')
        intent = workspace / 'ai-dlc/product/product-intent.md'
        intent.parent.mkdir()
        intent.write_text('# Existing Business Intent')
        approvals = lifecycle.parent / 'approvals'
        approvals.mkdir()
        old_approval = approvals / 'APR-001.json'
        old_approval.write_text(json.dumps({
            'id': 'APR-001', 'stage': 'business-intent', 'status': 'approved',
        }))
        approval_bytes = old_approval.read_bytes()
        status, imported = self.api('projects/import', {'location': str(workspace)})
        self.assertEqual(status, 201, imported)
        self.assertTrue(imported['importedHistory'])
        self.assertEqual(json.loads(lifecycle.read_text()), original)
        self.assertEqual(self.api('projects/import', {'location': str(workspace)})[0], 400)
        self.assertEqual(self.api('approvals')[1][0]['status'], 'imported-history')
        self.assertEqual(self.api('intent/submit', {'project': 'legacy'})[0], 400)

        status, update = self.api('projects/update-framework', {'project': 'legacy'})
        self.assertEqual(status, 200, update)
        self.assertEqual(update['frameworkVersion'], server.FRAMEWORK_VERSION)
        self.assertEqual((Path(update['backup']) / 'AGENTS.md').read_text(), 'Previous instructions')
        self.assertIn('Control Tower', agents.read_text(encoding='utf-8'))
        migrated = json.loads(lifecycle.read_text())
        self.assertEqual(migrated, {**original, 'frameworkVersion': server.FRAMEWORK_VERSION})
        self.assertEqual(old_approval.read_bytes(), approval_bytes)
        self.assertEqual(intent.read_text(), '# Existing Business Intent')

        status, active = self.api('projects/review-import', {'project': 'legacy'})
        self.assertEqual(status, 200, active)
        self.assertEqual(active['currentStage'], 'business-intent')
        self.assertEqual(active['importedLifecycle']['currentStage'], 'code')
        self.assertEqual([item['status'] for item in self.api('approvals')[1]],
                         ['imported-history', 'pending'])
        reviewed = self.api('artifact?project=legacy&stage=business-intent')[1]
        status, decision = self.api('approvals/decision', {
            'project': 'legacy', 'stage': 'business-intent', 'decision': 'approve',
            'fingerprint': reviewed['fingerprint'],
        })
        self.assertEqual(status, 200, decision)
        self.assertEqual(decision['state']['currentStage'], 'requirements')
        self.assertEqual(old_approval.read_bytes(), approval_bytes)

    def test_import_rejects_plain_folder(self):
        self.assertEqual(self.api('projects/import', {'location': str(self.external)})[0], 400)

    def test_reopen_completed_requirements_and_code_preserves_downstream_state(self):
        pid = 'stage-revision'
        self.assertEqual(self.api('projects', {'name': 'Stage Revision',
                         'location': str(self.external)})[0], 201)
        state = server.registration(pid)
        state['currentStage'] = 'code-review'
        for sid in ('requirements', 'code', 'unit-component-test'):
            state['stages'][sid]['status'] = 'completed'
        server.save_state(pid, state)
        base = self.external / pid / 'ai-dlc'
        docs = {'requirements': 'specifications/functional/requirements.md',
                'code': 'evidence/code/smoke-test.md'}
        for i, (sid, relative) in enumerate(docs.items(), 1):
            with self.subTest(stage=sid):
                path = base / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('# Revised work\n\nReview the updated walkthrough.')
                aid = f'APR-{i * 100:03d}'
                record = base / 'lifecycle/approvals' / f'{aid}.json'
                record.write_text(json.dumps({'id': aid, 'stage': sid, 'status': 'approved'}))
                original = record.read_bytes()
                request = {'project': pid, 'stage': sid}
                status, reopened = self.api('projects/stage-revision', {
                    **request, 'action': 'reopen', 'reason': 'Enrich the demonstration',
                })
                self.assertEqual(status, 200, reopened)
                self.assertEqual(reopened['currentStage'], sid)
                self.assertEqual(reopened['stages']['unit-component-test']['status'], 'completed')
                self.assertEqual(self.api('projects/stage-revision', {**request, 'action': 'submit'})[0], 200)
                pending, = [row for row in self.api('approvals')[1] if row['status'] == 'pending']
                self.assertEqual(pending['stage'], sid)
                artifact = self.api(f'artifact?project={pid}&stage={sid}')[1]
                status, approved = self.api('approvals/decision', {
                    **request, 'decision': 'approve', 'fingerprint': artifact['fingerprint'],
                    'comment': 'Verified revised work locally',
                }, actor='platform')
                self.assertEqual(status, 200, approved)
                self.assertEqual(approved['state']['currentStage'], 'code-review')
                self.assertNotIn('reopenedStage', approved['state'])
                self.assertEqual(record.read_bytes(), original)
                self.assertIn(aid, approved['state']['supersededApprovalIds'])

    def test_update_v0100_preserves_project_progress_and_approvals(self):
        pid = 'upgrade-v0100'
        self.assertEqual(self.api('projects', {'name': 'Upgrade v0100',
                         'location': str(self.external), 'ide': 'vscode-codex'})[0], 201)
        root = self.external / pid
        state = server.registration(pid)
        state.update(frameworkVersion='0.10.0', currentStage='code')
        state['stages']['business-intent'].update(status='completed', approvalId='APR-001')
        server.save_state(pid, state)
        approval = root / 'ai-dlc/lifecycle/approvals/APR-001.json'
        approval.write_text(json.dumps({'id': 'APR-001', 'stage': 'business-intent', 'status': 'approved'}))
        approval_bytes = approval.read_bytes()
        projection = root / 'ai-dlc/lifecycle/lifecycle-state.json'
        before = json.loads(projection.read_text())
        status, upgraded = self.api('projects/update-framework', {'project': pid})
        self.assertEqual(status, 200, upgraded)
        self.assertEqual(upgraded['frameworkVersion'], server.FRAMEWORK_VERSION)
        self.assertEqual(json.loads(projection.read_text()),
                         {**before, 'frameworkVersion': server.FRAMEWORK_VERSION})
        self.assertEqual(approval.read_bytes(), approval_bytes)
        self.assertTrue((root / 'ai-dlc/framework-guidance/policy-registry.json').is_file())
        self.assertTrue((root / '.agents/skills/business-process-modeling/SKILL.md').is_file())
        self.assertIn('standards/enterprise.json',
                      (root / 'ai-dlc/framework-guidance/core/agent-contract.md').read_text(encoding='utf-8'))

    def test_enterprise_standard_pins_gate_review_and_code(self):
        pid = 'enterprise-example'
        self.assertEqual(self.api('projects', {'name': 'Enterprise Example',
                         'location': str(self.external), 'ide': 'all'})[0], 201)
        standard = {'id': 'ARCH-001', 'version': '1.0', 'title': 'Service boundaries',
                    'owner': 'Architecture team', 'category': 'architecture', 'mandatory': True,
                    'stages': ['business-intent', 'code'], 'content': '# Standard\n\nDocument service ownership.'}
        self.assertEqual(self.api('enterprise-standards', standard)[0], 403)
        self.assertEqual(self.api('enterprise-standards', standard, actor='platform')[0], 201)
        self.assertEqual(self.api('enterprise-standards', standard, actor='platform')[0], 400)
        pin = {'project': pid, 'id': standard['id'], 'version': '1.0'}
        self.assertEqual(self.api('projects/enterprise-standards', pin)[0], 200)
        self.assertEqual(self.api('enterprise-standards', {**standard, 'version':'2.0'}, actor='platform')[0], 201)
        self.assertEqual(self.api('projects/enterprise-standards', {**pin, 'version':'2.0'})[0], 403)
        base = self.external / pid / 'ai-dlc'
        context = json.loads((base / 'standards/enterprise.json').read_text())
        self.assertEqual(context[0]['version'], '1.0')
        self.assertTrue((base / context[0]['path']).is_file())
        policy_index = json.loads((base / 'framework-guidance/policy-registry.json').read_text())
        self.assertTrue(all((base.parent / row['file']).is_file() for row in policy_index['policies']))

        route = f'artifact?project={pid}&stage=business-intent'
        self.assertEqual(self.api('intent/submit', {'project': pid})[0], 200)
        pending = self.api(route)[1]
        self.assertIn('Provide evidence for ARCH-001@1.0', pending['validationErrors'][0])
        decision = {'project': pid, 'stage': 'business-intent', 'decision': 'approve'}
        self.assertEqual(self.api('approvals/decision', {**decision, 'fingerprint': pending['fingerprint']})[0], 400)

        def evidence(stage):
            path = base / f'standards/evidence/{stage}/ARCH-001.md'
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('Standard: ARCH-001@1.0\n\nOwnership assigned to the case team.')

        evidence('business-intent')
        ready = self.api(route)[1]
        self.assertEqual(ready['validationErrors'], [])
        self.assertEqual(self.api('approvals/decision', {**decision, 'fingerprint': ready['fingerprint']})[0], 200)
        state = server.registration(pid)
        state['currentStage'] = 'code'
        server.save_state(pid, state)
        projection = base / 'lifecycle/lifecycle-state.json'

        def complete_code():
            workspace = json.loads(projection.read_text())
            workspace['stages']['code']['status'] = 'completed'
            projection.write_text(json.dumps(workspace))
            return self.api(f'projects/{pid}')[1]

        smoke = base / 'evidence/code/smoke-test.md'
        smoke.parent.mkdir(parents=True)
        smoke.write_text('# Local smoke test\nStart the service and submit a case.')
        self.assertEqual(complete_code()['currentStage'], 'code')
        code_review = f'artifact?project={pid}&stage=code'
        ready = self.api(code_review)[1]
        self.assertIn('Provide evidence for ARCH-001@1.0', ' '.join(ready['validationErrors']))
        evidence('code')
        ready = self.api(code_review)[1]
        status, approval = self.api('approvals/decision', {
            **decision, 'stage': 'code', 'fingerprint': ready['fingerprint'],
            'comment': 'Submitted a local case and verified its receipt.',
        }, actor='platform')
        self.assertEqual(status, 200, approval)
        self.assertEqual(approval['state']['currentStage'], 'unit-component-test')

    def test_framework_policy_library_reads_only_registered_guidance(self):
        self.assertEqual(self.api('framework-policies', actor='')[0], 403)
        status, catalog = self.api('framework-policies')
        self.assertEqual(status, 200)
        self.assertTrue({'business', 'security', 'architecture', 'delivery'} <=
                        {policy['category'] for policy in catalog})
        status, retry = self.api('framework-policies?id=RETRY-GUIDANCE')
        self.assertEqual(status, 200)
        self.assertIn('retry-policy.md', retry['file'])
        self.assertIn('Remediation Policy', retry['content'])
        self.assertEqual(self.api('framework-policies?id=../data/users.json')[0], 404)

    def test_review_revisions_show_changes_and_previous_reviewer_comment(self):
        pid = 'revised-intent'
        self.assertEqual(self.api('projects', {
            'name': 'Revised Intent', 'location': str(self.external), 'intent': {'problem': 'Manual intake'},
        })[0], 201)
        request = {'project': pid, 'stage': 'business-intent'}
        route = f'artifact?project={pid}&stage=business-intent'
        self.assertEqual(self.api('intent/submit', request)[0], 200)
        self.assertEqual(self.api('intent/submit', request)[0], 400)
        self.assertIn('awaiting review', self.api('projects')[1][0]['intentSubmissionBlock'])
        first = self.api(route)[1]
        self.assertEqual(first['documents'][0]['reviewVersion'], 1)
        self.assertEqual(self.api('approvals/decision', {
            **request, 'decision': 'changes', 'comment': 'Clarify the success measure',
            'fingerprint': first['fingerprint'],
        })[0], 200)
        self.assertEqual(self.api(route)[1]['documents'][0]['reviewChange'], 'unchanged')
        intent = self.external / pid / 'ai-dlc/product/product-intent.md'
        intent.write_text('# Revised intent\n\nReduce waiting by 20 percent.', encoding='utf-8')
        self.assertEqual(self.api('intent/submit', request)[0], 200)
        revised = self.api(route)[1]
        self.assertEqual(revised['documents'][0]['reviewVersion'], 2)
        self.assertEqual(revised['documents'][0]['reviewChange'], 'changed')
        self.assertEqual(revised['revision']['previousFingerprint'], first['fingerprint'])
        self.assertEqual(revised['revision']['history'][0]['comment'], 'Clarify the success measure')
        self.assertEqual(self.api('approvals/decision', {
            **request, 'decision': 'approve', 'fingerprint': revised['fingerprint'],
        })[0], 200)
        projection = intent.parent.parent / 'lifecycle/lifecycle-state.json'
        approved_state = projection.read_bytes()
        self.assertEqual(self.api('intent/submit', request)[0], 400)
        self.assertEqual(projection.read_bytes(), approved_state)
        project, = self.api('projects')[1]
        self.assertEqual(project['currentStage'], 'requirements')
        self.assertIn('already approved', project['intentSubmissionBlock'])

    def test_decision_listing_reads_front_matter_and_markdown_metadata(self):
        self.assertEqual(self.api('projects', {'name': 'Decisions',
                         'location': str(self.external)})[0], 201)
        base = self.external / 'decisions/ai-dlc'
        (base / 'architecture/decisions/ADR-001.md').write_text(
            '# ADR-001 — Shared case store\n\n**Status** — In Review\n**Decision Owner:** Platform Team\n',
            encoding='utf-8',
        )
        (base / 'architecture/decisions/ADR-002.md').write_text(
            '# ADR-002 — Local deployment\n\n**Status** — Proposed\n', encoding='utf-8',
        )
        detailed = base / 'design/decisions/ADR-005.md'
        detailed.parent.mkdir(parents=True)
        detailed.write_text('# ADR-005 — API retry behavior\n\n**Status** — Proposed\n', encoding='utf-8')
        (base / 'product/decisions/PDR-001.md').write_text(
            '---\ntitle: "Keep mobile intake"\nowner: Product Team\nstatus: approved\n---\n\n'
            '# PDR-001 — Old title\n\n**Status** — Proposed\n', encoding='utf-8-sig',
        )
        status, result = self.api('decisions')
        self.assertEqual(status, 200)
        by_id = {row['id']: (row['title'], row['owner'], row['status']) for row in result}
        self.assertEqual(by_id['ADR-001'], ('Shared case store', 'Platform Team', 'in-review'))
        self.assertEqual(by_id['ADR-002'], ('Local deployment', 'Unrecorded', 'proposed'))
        self.assertEqual(by_id['PDR-001'], ('Keep mobile intake', 'Product Team', 'approved'))
        self.assertEqual(by_id['ADR-005'], ('API retry behavior', 'Unrecorded', 'proposed'))
        path = 'design/decisions/ADR-005.md'
        self.assertEqual(next(row['path'] for row in result if row['id'] == 'ADR-005'), path)
        review = self.api('artifact?project=decisions&stage=detailed-design')[1]
        self.assertIn(path, {item['path'] for item in review['documents']})

    def test_human_decision_upload_and_agent_ownership(self):
        self.assertEqual(self.api('projects', {'name': 'Decision Intake',
                         'location': str(self.external)})[0], 201)
        pid = 'decision-intake'
        content = '---\nowner: Claimed owner\nstatus: approved\n---\n# Existing source decision\n'
        request = {'project': pid, 'type': 'PDR', 'title': 'Keep "mobile first"', 'content': content}
        self.assertEqual(self.api('decisions', request, actor='viewer')[0], 403)
        self.assertEqual(self.api('decisions', {**request, 'type': 'ADR'})[0], 403)
        self.assertEqual(self.api(f'projects/{pid}/members', {'assignments': [
            {'userId': 'creator', 'roles': ['project-admin', 'product-owner', 'architect']},
        ]}, method='PUT')[0], 200)
        status, pdr = self.api('decisions', request)
        self.assertEqual(status, 201, pdr)
        self.assertEqual((pdr['owner'], pdr['ownerType'], pdr['status'], pdr['title']),
                         ('Creator', 'human', 'proposed', 'Keep "mobile first"'))
        status, adr = self.api('decisions', {**request, 'type': 'ADR'})
        self.assertEqual(status, 201, adr)
        base = self.external / pid / 'ai-dlc'
        (base / 'architecture/decisions/ADR-002.md').write_text(
            '---\nowner: Architecture Agent\nownerType: agent\nstatus: proposed\n---\n# ADR-002 — Agent decision\n',
            encoding='utf-8',
        )
        agent = next(row for row in self.api('decisions')[1] if row['id'] == 'ADR-002')
        self.assertEqual((agent['owner'], agent['ownerType']), ('Architecture Agent', 'agent'))
        for stage, path in (('architecture-hld', adr['path']), ('requirements', pdr['path']),
                            ('business-intent', pdr['path'])):
            review = self.api(f'artifact?project={pid}&stage={stage}')[1]
            self.assertIn(path, {item['path'] for item in review['documents']})

    def test_optional_ui_context_registers_sources_and_preserves_baseline(self):
        self.assertEqual(self.api('projects', {'name': 'Design Context',
                         'location': str(self.external), 'ide': 'all'})[0], 201)
        pid = 'design-context'
        root = self.external / pid
        route = f'ui-design-context?project={pid}'
        ui_folder = root / 'ai-dlc/design/ui'
        state_path = root / 'ai-dlc/lifecycle/lifecycle-state.json'
        lifecycle = state_path.read_bytes()

        def change(action, **fields):
            return self.api('ui-design-context', {'project': pid, 'action': action, **fields})

        self.assertEqual(self.api(route)[1], {'enabled': False, 'sources': [], 'baseline': None, 'tokens': None, 'palette': []})
        self.assertFalse(ui_folder.exists())
        self.assertEqual(self.api(route, actor='viewer')[0], 403)
        status, enabled = change('configure', enabled=True)
        self.assertEqual(status, 200, enabled)
        self.assertIn('Sources and scope', enabled['baseline']['content'])
        for projected in ('ai-dlc/framework-guidance/core/agent-contract.md',
                          '.github/copilot-instructions.md', '.kiro/steering/ai-dlc-core.md'):
            self.assertIn('ai-dlc/design/ui/context.json', (root / projected).read_text(encoding='utf-8'))
        branding = ui_folder / 'branding.md'
        branding_text = '# Project-owned baseline\n\nUse #FFFFFF for surfaces and #202124 for text.'
        branding.write_text(branding_text, encoding='utf-8')
        (ui_folder / 'design-tokens.json').write_text(json.dumps({
            'brand': {'primary': {'$type': 'color', '$value': '#8a1538'},
                      'surface': '#ffffff', 'spacing': {'$type': 'dimension', '$value': '16px'}},
        }))
        palette = self.api(route)[1]['palette']
        self.assertEqual(palette, [{'hex': '#8A1538', 'label': 'brand.primary'},
                                   {'hex': '#FFFFFF', 'label': 'brand.surface'},
                                   {'hex': '#202124', 'label': 'Baseline Markdown'}])
        local = root / 'reference.md'
        local.write_text('# Source guidance')
        markdown = {'title': 'Style source', 'type': 'markdown', 'scope': 'project',
                    'referenceKind': 'local', 'reference': 'reference.md'}
        status, data = change('register', **markdown)
        self.assertEqual(status, 200, data)
        source = data['sources'][0]
        self.assertEqual(source['accessStatus'], 'readable')
        self.assertEqual(source['processingStatus'], 'manual-normalization')
        self.assertTrue(source['fingerprint'])
        local.unlink()
        status, data = change('refresh-source', sourceId=source['id'])
        self.assertEqual(status, 200, data)
        self.assertEqual(data['sources'][0]['accessStatus'], 'unavailable')
        self.assertEqual(data['sources'][0]['fingerprint'], source['fingerprint'])
        self.assertEqual(change('register', **{**markdown, 'reference': '../outside.md'})[0], 400)
        external = {'title': 'Enterprise design', 'type': 'figma', 'scope': 'enterprise',
                    'referenceKind': 'external', 'sourceVersion': 'v1'}
        self.assertEqual(change('register', **external, reference='https://example.test/file?token=secret')[0], 400)
        status, data = change('register', **external, reference='https://example.test/design')
        self.assertEqual(status, 200, data)
        self.assertEqual(data['sources'][1]['processingStatus'], 'extraction-unsupported')
        self.assertEqual(data['sources'][1]['accessStatus'], 'not-checked')
        self.assertEqual(change('configure', enabled=False)[0], 200)
        self.assertEqual(change('configure', enabled=True)[0], 200)
        self.assertEqual(branding.read_text(encoding='utf-8'), branding_text)
        self.assertEqual(state_path.read_bytes(), lifecycle)

    def test_design_approvals_bind_diagrams_and_decision_coverage(self):
        status, _ = self.api('projects', {
            'name': 'Design Review', 'location': str(self.external), 'ide': 'vscode-codex',
        })
        self.assertEqual(status, 201)
        pid = 'design-review'
        self.assertEqual(self.api(f'projects/{pid}/members', {'assignments': [
            {'userId': 'creator', 'roles': ['project-admin', 'architect']},
        ]}, method='PUT')[0], 200)
        base = self.external / pid / 'ai-dlc'
        state = server.registration(pid)
        state['currentStage'] = 'architecture-hld'
        state['stages']['architecture-hld']['status'] = 'in-review'
        server.save_state(pid, state)
        png = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a6MsAAAAASUVORK5CYII=')

        def review(stage):
            return self.api(f'artifact?project={pid}&stage={stage}')[1]

        def approve(stage, fingerprint):
            return self.api('approvals/decision', {'project': pid, 'stage': stage,
                            'decision': 'approve', 'fingerprint': fingerprint})

        hld = 'architecture-hld'
        (base / 'architecture/architecture.md').write_text('# HLD\n\n![Overview](diagrams/overall.png)')
        incomplete = review(hld)
        self.assertTrue(incomplete['validationErrors'])
        self.assertEqual(approve(hld, incomplete['fingerprint'])[0], 400)
        overall = base / 'architecture/diagrams/overall.drawio'
        overall.write_text('<mxfile><diagram name="Overview"/></mxfile>')
        (overall.parent / 'overall.png').write_bytes(png)
        adr = 'architecture/decisions/ADR-001.md'
        (base / adr).write_text('# Overall design decision')
        topics = {topic: {'standard': 'Enterprise architecture guidance v1'} for topic in server.ADR_TOPICS}
        topics['overall-design'] = {'adr': adr}
        (base / 'architecture/decision-coverage.json').write_text(json.dumps(topics))
        pending = review(hld)
        self.assertIn(f'{adr}: approve or exempt this ADR individually', pending['validationErrors'])
        self.assertEqual(approve(hld, pending['fingerprint'])[0], 400)
        adr_document = self.api(f'decisions/review?project={pid}&path={adr}')[1]['document']
        status, adr_review = self.api('decisions/review', {
            'project': pid, 'path': adr, 'sha256': adr_document['sha256'],
            'action': 'approve', 'comment': 'Reviewed independently',
        })
        self.assertEqual(status, 201, adr_review)
        self.assertEqual(adr_review['actorName'], 'Creator')
        complete = review(hld)
        self.assertEqual(complete['validationErrors'], [])
        preview = next(item for item in complete['documents'] if item.get('image'))
        route = f"design-diagram?project={pid}&file={preview['path']}&sha256={preview['sha256']}"
        self.assertEqual(self.api(route, actor='viewer')[0], 403)
        req = Request(self.url + '/api/' + route, headers={'X-AIDLC-User': 'creator'})
        with urlopen(req, timeout=10) as response:
            self.assertEqual(response.read(), png)
            self.assertEqual(response.headers['Content-Type'], 'image/png')
        overall.write_text('<mxfile><diagram name="Revised"/></mxfile>')
        self.assertEqual(approve(hld, complete['fingerprint'])[0], 400)
        status, approved = approve(hld, review(hld)['fingerprint'])
        self.assertEqual(status, 200, approved)
        self.assertEqual(approved['state']['currentStage'], 'detailed-design')
        self.assertIn(adr, {item['path'] for item in approved['approval']['reviewedArtifacts']})
        self.assertEqual(approved['approval']['adrReviewIds'], [adr_review['id']])

        lld = 'detailed-design'
        projection = base / 'lifecycle/lifecycle-state.json'
        workspace = json.loads(projection.read_text())
        workspace['stages'][lld]['status'] = 'in-review'
        projection.write_text(json.dumps(workspace))
        (base / 'design/design.md').write_text('# LLD')
        manifest = base / 'design/diagram-coverage.json'
        manifest.write_text(json.dumps({'class': {'rationale': 'Stateless functions'}}))
        self.assertEqual(approve(lld, review(lld)['fingerprint'])[0], 400)
        diagrams = base / 'design/diagrams'
        diagrams.mkdir()
        (diagrams / 'intake.mmd').write_text('sequenceDiagram')
        (diagrams / 'intake.png').write_bytes(png)
        manifest.write_text(json.dumps({
            'sequence': {'source': 'design/diagrams/intake.mmd', 'preview': 'design/diagrams/intake.png'},
            'class': {'rationale': 'Stateless functions'}, 'er': {'rationale': 'No persistence change'},
        }))
        status, approved = approve(lld, review(lld)['fingerprint'])
        self.assertEqual(status, 200, approved)
        self.assertEqual(approved['state']['currentStage'], 'delivery-planning')

    def test_planning_hold_requires_all_owners_and_preserves_plan_status(self):
        self.assertEqual(self.api('projects', {'name': 'Hold Example',
                         'location': str(self.external)})[0], 201)
        pid = 'hold-example'
        state = server.registration(pid)
        state['stages']['delivery-planning']['status'] = 'completed'
        server.save_state(pid, state)
        self.assertEqual(self.api(f'projects/{pid}/members', {'assignments': [
            {'userId': 'creator', 'roles': ['project-admin', 'product-owner']},
            {'userId': 'viewer', 'roles': ['architect']},
        ]}, method='PUT')[0], 200)
        path = self.external / pid / 'ai-dlc/planning/dependencies.md'
        path.write_text('| H-03 Access policy | Product Owner / Architect | Confirm visibility |')
        route = f'stage-documents?project={pid}&stage=delivery-planning'
        hold, = self.api(route)[1]['holds']
        response = {'project': pid, 'hold': hold['id'], 'role': 'product-owner',
                    'action': 'confirm', 'comment': 'Limit the visible fields'}
        self.assertEqual(self.api('planning/holds', response)[0], 201)
        self.assertEqual(self.api(route)[1]['holds'][0]['status'], 'open')
        response['role'] = 'architect'
        self.assertEqual(self.api('planning/holds', response)[0], 403)
        self.assertEqual(self.api('planning/holds', response, actor='viewer')[0], 201)
        self.assertEqual(self.api(route)[1]['holds'][0]['status'], 'confirmed')
        self.assertEqual(server.registration(pid)['stages']['delivery-planning']['status'], 'completed')
        path.write_text('| H-03 Access policy | Product Owner / Architect | Confirm revised visibility |')
        self.assertEqual(self.api(route)[1]['holds'][0]['status'], 'open')

    def test_cicd_stage_waits_for_configuration_and_verified_result(self):
        self.assertEqual(self.api('projects', {
            'name': 'Connector Example', 'location': str(self.external),
        })[0], 201)
        pid = 'connector-example'
        stage = 'build-artifact'
        state = server.registration(pid)
        state['currentStage'] = stage
        server.save_state(pid, state)
        projection = self.external / pid / 'ai-dlc/lifecycle/lifecycle-state.json'
        workspace = json.loads(projection.read_text())
        workspace['currentStage'] = 'dependency-vulnerabilities'
        workspace['stages'][stage]['status'] = 'completed'
        workspace['stages']['sast-code-quality']['status'] = 'waived'
        projection.write_text(json.dumps(workspace))
        _, blocked = self.api(f'projects/{pid}')
        self.assertEqual(blocked['currentStage'], stage)
        self.assertEqual(blocked['stages'][stage]['status'], 'blocked')
        self.assertIn('Waiting for connector configuration', blocked['stages'][stage]['reason'])
        self.assertEqual(blocked['stages']['sast-code-quality']['status'], 'not-started')
        config = {'transport': 'API', 'provider': 'Nexus', 'connection': 'https://artifacts.example.test',
                  'target': 'release repository',
                  'trigger': 'build workflow', 'result': 'workflow run', 'credentialRef': 'ci:BUILD_TOKEN',
                  'owner': 'Build team'}
        body = {'project': pid, 'stage': stage, 'connector': config}
        self.assertEqual(self.api('projects/stage-connector', body, actor='viewer')[0], 403)
        status, configured = self.api('projects/stage-connector', body)
        self.assertEqual(status, 200, configured)
        self.assertEqual(configured['stageConnectors'][stage], config)
        self.assertIn('verified result', configured['stages'][stage]['reason'])
        self.assertNotIn('stageConnectors', json.loads(projection.read_text()))

        configured['stages'][stage]['status'] = 'completed'
        configured['currentStage'] = 'sast-code-quality'
        server.save_state(pid, configured)
        _, sast = self.api(f'projects/{pid}')
        self.assertEqual(sast['stages'][stage]['status'], 'completed')
        self.assertEqual(sast['stages']['sast-code-quality']['status'], 'blocked')

    def test_optional_delivery_connector_is_project_scoped(self):
        for name in ('Client One', 'Client Two'):
            self.assertEqual(self.api('projects', {'name': name, 'location': str(self.external)})[0], 201)
        for pid in ('client-one', 'client-two'):
            state = server.registration(pid)
            for upstream in ('build-artifact', 'sast-code-quality'):
                state['stages'][upstream]['status'] = 'completed'
            state['currentStage'] = 'deploy-test'
            server.save_state(pid, state)
        body = {'project': 'client-one', 'stage': 'deploy-test', 'connector': {
            'transport': 'MCP', 'connection': 'client-one-deploy', 'required': True,
        }}
        status, first = self.api('projects/stage-connector', body)
        self.assertEqual(status, 200, first)
        self.assertEqual(first['stages']['deploy-test']['status'], 'blocked')
        _, second = self.api('projects/client-two')
        self.assertEqual(second['stages']['deploy-test']['status'], 'not-started')
        self.assertNotIn('stageConnectors', second)
        body['connector']['required'] = False
        status, first = self.api('projects/stage-connector', body)
        self.assertEqual(status, 200, first)
        self.assertEqual(first['stages']['deploy-test']['status'], 'not-started')

    def test_manual_token_usage_is_stored_and_project_scoped(self):
        self.assertEqual(self.api('projects', {
            'name': 'Usage Example', 'location': str(self.external),
        })[0], 201)
        report = {'project': 'usage-example', 'stage': 'code', 'agent': 'Codex',
                  'source': 'IDE usage report', 'totalTokens': 425}
        self.assertEqual(self.api('activity/token-usage', report, actor='viewer')[0], 403)
        self.assertEqual(self.api('activity/token-usage', {**report, 'totalTokens': -1})[0], 400)
        status, saved = self.api('activity/token-usage', report)
        self.assertEqual(status, 201, saved)
        rows = self.api('activity?project=usage-example')[1]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['runId'], saved['runId'])
        self.assertEqual(rows[0]['stage'], 'code')
        self.assertEqual(rows[0]['tokenUsage'], {'totalTokens': 425, 'source': 'IDE usage report'})
        self.assertEqual(rows[0]['recordedByName'], 'Creator')

    def test_local_test_repair_loop_and_rerun(self):
        self.assertEqual(self.api('projects', {
            'name': 'Test Loop', 'location': str(self.external), 'ide': 'vscode-codex',
        })[0], 201)
        pid = 'test-loop'
        self.assertEqual(self.api(f'projects/{pid}/members', {'assignments': [
            {'userId': 'creator', 'roles': ['project-admin', 'product-owner', 'developer']},
        ]}, method='PUT')[0], 200)
        stage = 'unit-component-test'
        state = server.registration(pid)
        state['currentStage'] = 'code'
        state['stages']['code']['status'] = 'in-review'
        server.save_state(pid, state)
        base = self.external / pid / 'ai-dlc'
        projection = base / 'lifecycle/lifecycle-state.json'
        result = base / 'evidence/testing/unit-component-test-result.json'
        output = base / 'evidence/testing/unit-component-test/attempt-0001/runner.log'
        output.parent.mkdir(parents=True)
        output.write_text('First attempt runner output')

        def report_completion():
            workspace = json.loads(projection.read_text())
            workspace['stages']['code']['status'] = 'completed'
            workspace['currentStage'] = stage
            projection.write_text(json.dumps(workspace))
            self.assertEqual(self.api(f'projects/{pid}')[1]['currentStage'], 'code')
            pending, = [item for item in self.api('approvals')[1] if item['status'] == 'pending']
            self.assertEqual(pending['requiredRole'], 'developer')
            smoke = base / 'evidence/code/smoke-test.md'
            smoke.parent.mkdir(exist_ok=True)
            smoke.write_text('# Local smoke-test handoff\nOpen the case and verify the expected status.')
            review = self.api(f'artifact?project={pid}&stage=code')[1]
            body = {'project': pid, 'stage': 'code', 'decision': 'approve', 'fingerprint': review['fingerprint']}
            self.assertEqual(self.api('approvals/decision', body)[0], 400)
            status, checked = self.api('approvals/decision', {
                **body, 'comment': 'Opened the running feature and verified its expected status.',
            })
            self.assertEqual(status, 200, checked)
            self.assertEqual(checked['state']['currentStage'], stage)

        def report_test(attempt, exit_code):
            result.write_text(json.dumps({
                'attempt': attempt, 'command': 'python -m unittest',
                'exitCode': exit_code, 'failureSignature': 'same test failure',
            }))
            return self.api(f'projects/{pid}')[1]

        report_completion()
        failed = report_test(1, 1)
        self.assertEqual(failed['currentStage'], 'code')
        self.assertEqual(failed['testRuns'][stage]['attempt'], 2)
        report_completion()
        waiting = self.api(f'projects/{pid}')[1]
        self.assertEqual(waiting['stages'][stage]['status'], 'in-progress')
        blocked = report_test(2, 1)
        self.assertEqual(blocked['stages'][stage]['status'], 'blocked')
        self.assertFalse(any(item['status'] == 'pending' for item in self.api('approvals')[1]))
        self.assertEqual(self.api('tests/rerun', {'project': pid}, actor='viewer')[0], 403)
        self.assertEqual(self.api('tests/rerun', {'project': pid})[0], 200)
        passed = report_test(3, 0)
        self.assertEqual(passed['currentStage'], 'code-review')
        self.assertEqual(passed['stages'][stage]['status'], 'completed')
        runs = self.api(f'stage-documents?project={pid}&stage={stage}')[1]['testRuns']
        self.assertEqual([(run['attempt'], run['exitCode']) for run in runs], [(3, 0), (2, 1), (1, 1)])
        self.assertTrue(all(run['recordedAt'] for run in runs))
        self.assertIn('First attempt runner output', [file['content'] for file in runs[2]['files']])

    def test_integration_repair_reopens_code_review_and_preserves_history(self):
        self.assertEqual(self.api('projects', {
            'name': 'Integration Loop', 'location': str(self.external),
        })[0], 201)
        pid = 'integration-loop'
        state = server.registration(pid)
        stage = 'integration-contract-test'
        state['currentStage'] = stage
        for entry in ('code', 'unit-component-test', 'code-review', 'build-artifact'):
            state['stages'][entry]['status'] = 'completed'
        server.save_state(pid, state)
        base = self.external / pid / 'ai-dlc'
        (base / 'lifecycle/approvals/APR-001.json').write_text(json.dumps({
            'id': 'APR-001', 'stage': 'code-review', 'status': 'approved',
        }))
        (base / 'evidence/testing/integration-contract-test-result.json').write_text(json.dumps({
            'attempt': 1, 'command': 'integration test command', 'exitCode': 1,
        }))
        repaired = self.api(f'projects/{pid}')[1]
        self.assertEqual(repaired['currentStage'], 'code')
        self.assertEqual(repaired['stages']['code-review']['status'], 'not-started')
        self.assertEqual(repaired['testRuns']['unit-component-test']['attempt'], 2)
        self.assertEqual(self.api('approvals')[1][0]['status'], 'superseded')
        runs = self.api(f'stage-documents?project={pid}&stage={stage}')[1]['testRuns']
        self.assertEqual([(run['attempt'], run['exitCode']) for run in runs], [(1, 1)])

    def test_resume_keeps_legacy_approval_and_reviews_missing_approver(self):
        workspace = self.external / 'resume'
        base = workspace / 'ai-dlc'
        lifecycle = base / 'lifecycle'
        approvals = lifecycle / 'approvals'
        approvals.mkdir(parents=True)
        stages = {'business-intent': {'status': 'completed', 'approvalId': 'APR-001'},
                  'requirements': {'status': 'completed', 'approvalId': 'APR-002'},
                  'architecture-hld': {'status': 'in-review'}}
        (lifecycle / 'lifecycle-state.json').write_text(json.dumps({
            'projectId': 'resume', 'currentStage': 'architecture-hld', 'stages': stages,
        }))
        for index, stage, approver in ((1, 'business-intent', 'creator'), (2, 'requirements', 'former-user')):
            aid = f'APR-{index:03}'
            (approvals / f'{aid}.json').write_text(json.dumps({
                'id': aid, 'stage': stage, 'approver': approver, 'status': 'approved',
            }))
        spec = base / 'specifications/functional/functional-specification.md'
        spec.parent.mkdir(parents=True)
        spec.write_text('# Existing specification')
        original = spec.read_bytes()
        self.assertEqual(self.api('projects/import', {'location': str(workspace)})[0], 201)
        status, resumed = self.api('projects/review-import', {'project': 'resume'})
        self.assertEqual(status, 200, resumed)
        self.assertEqual(resumed['stages']['business-intent']['approvalId'], 'APR-001')
        self.assertEqual(resumed['currentStage'], 'requirements')
        pending, = [row for row in self.api('approvals')[1] if row['status'] == 'pending']
        self.assertEqual(pending['requiredRole'], 'project-admin')
        review = self.api('artifact?project=resume&stage=requirements')[1]
        self.assertIn('Existing specification', review['content'])
        status, decision = self.api('approvals/decision', {
            'project': 'resume', 'stage': 'requirements', 'decision': 'approve',
            'fingerprint': review['fingerprint'],
        })
        self.assertEqual(status, 200, decision)
        self.assertEqual(decision['state']['currentStage'], 'architecture-hld')
        self.assertEqual(spec.read_bytes(), original)

    def test_intent_upload_is_project_scoped_and_bound_to_review(self):
        content = b'Existing process notes'
        project = {'project': 'intent-example'}
        body = {'name': 'Intent Example', 'location': str(self.external), 'ide': 'vscode-codex'}
        status, _ = self.api('projects', {
            **body, 'attachments': [{'name': 'bad.exe', 'content': 'AAAA'}],
        })
        self.assertEqual(status, 400)
        upload = {'name': 'Process Notes.txt', 'content': base64.b64encode(content).decode()}
        self.assertEqual(self.api('projects', {**body, 'attachments': [upload]})[0], 201)
        self.assertEqual(self.api('intent/submit', project)[0], 200)
        artifact = self.api('artifact?project=intent-example&stage=business-intent')[1]
        attachment, = [file for file in artifact['documents'] if file.get('attachment')]
        filename = Path(attachment['path']).name
        route = 'intent/attachment?project=intent-example&file=' + filename
        self.assertEqual(self.api(route, actor='viewer')[0], 403)
        request = Request(self.url + '/api/' + route, headers={'X-AIDLC-User': 'creator'})
        with urlopen(request, timeout=10) as response:
            self.assertEqual(response.read(), content)
            self.assertEqual(response.headers['Content-Disposition'], f'attachment; filename="{filename}"')
        path = self.external / 'intent-example/ai-dlc' / attachment['path']
        path.write_bytes(b'Revised process notes')
        status, result = self.api('approvals/decision', {
            **project, 'stage': 'business-intent', 'decision': 'approve', 'fingerprint': artifact['fingerprint'],
        })
        self.assertEqual(status, 400)
        self.assertIn('Review content changed', result['error'])

    def test_traceability_links_review_and_autonomous_coding_evidence(self):
        status, _ = self.api('projects', {
            'name': 'Trace Example', 'location': str(self.external),
            'ide': 'vscode-codex', 'intent': {'problem': 'Manual intake'},
        })
        self.assertEqual(status, 201)
        project = {'project': 'trace-example'}
        self.assertEqual(self.api('projects/trace-example/members', {'assignments': [
            {'userId': 'creator', 'roles': ['project-admin', 'product-owner']},
            {'userId': 'viewer', 'roles': ['product-owner']},
        ]}, method='PUT')[0], 200)
        self.assertEqual(self.api('intent/submit', project)[0], 200)
        pending, = self.api('approvals')[1]
        self.assertEqual(pending['requesterName'], 'Creator')
        self.assertEqual(pending['requestTitle'], 'Business Intent review')
        fingerprint = self.api('artifact?project=trace-example&stage=business-intent')[1]['fingerprint']
        status, _ = self.api('approvals/decision', {
            **project, 'stage': 'business-intent', 'decision': 'approve', 'fingerprint': fingerprint,
        }, actor='viewer')
        self.assertEqual(status, 200)
        evidence = self.external / 'trace-example/ai-dlc/evidence/agent-activity'
        for name, timestamp in (('Intent Agent', '2020-01-01T00:00:00+00:00'),
                                ('Later Agent', '2099-01-01T00:00:00+00:00')):
            (evidence / f'{name}.json').write_text(json.dumps({
                'agent': name, 'stage': 'business-intent', 'timestamp': timestamp,
            }))
        (evidence / 'code-run.json').write_text(json.dumps({
            'agent': 'Coding Agent', 'stage': 'code', 'runId': 'code-run',
            'status': 'READY', 'tokenUsage': {'inputTokens': 100, 'outputTokens': 30, 'source': 'IDE report'},
        }), encoding='utf-8')
        (evidence / 'design-run.json').write_text(json.dumps({
            'agent': 'Design Agent', 'stage': 'detailed-design', 'tokenUsage': {'totalTokens': -1},
        }), encoding='utf-8')
        rows = self.api('activity?project=trace-example')[1]
        approval = next(item for item in rows if item['kind'] == 'approval')
        self.assertEqual(approval['requestId'], pending['requestId'])
        self.assertEqual(approval['requesterName'], 'Creator')
        self.assertEqual(approval['approverName'], 'Viewer')
        self.assertEqual(approval['recordedAgent'], 'Intent Agent')
        self.assertTrue(approval['assignedAgent'])
        coding = next(item for item in rows if item['stage'] == 'code')
        self.assertEqual(coding['tokenUsage']['totalTokens'], 130)
        self.assertEqual(coding['tokenUsage']['source'], 'IDE report')
        design = next(item for item in rows if item['stage'] == 'detailed-design')
        self.assertIsNone(design['tokenUsage'])
