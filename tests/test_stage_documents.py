import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import server


class DeliveryPlanningReviewTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        users = root / 'users.json'
        users.write_text(json.dumps({'roles': [], 'users': [
            {'id': 'owner', 'name': 'Owner'},
            {'id': 'reviewer', 'name': 'Quality Reviewer'},
        ]}), encoding='utf-8')
        registrations = root / 'registrations'
        registrations.mkdir()
        overrides = patch.multiple(
            server, P=root / 'workspaces', D=registrations, UF=users, AF=root / 'audit.json',
        )
        overrides.start()
        self.addCleanup(overrides.stop)
        project = server.init('Planning Example', owner='owner', ide='vscode-codex', members=[
            {'userId': 'reviewer', 'roles': ['test-quality']},
        ])
        self.pid = project['projectId']
        self.artifacts = server.P / self.pid / 'ai-dlc'
        project['currentStage'] = 'delivery-planning'
        project['stages']['delivery-planning']['status'] = 'in-review'
        (self.artifacts / 'lifecycle/lifecycle-state.json').write_text(json.dumps(project))

    def write_document(self, relative_path, content):
        path = self.artifacts / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')

    def write_bundle(self):
        for relative_path in server.PLANNING_REVIEW_FILES:
            self.write_document(relative_path, '# Proposed coverage\n\nCase linked to REQ-01.\n')

    def review(self):
        return server.artifact(self.pid, 'delivery-planning')

    def approve(self, fingerprint, actor='reviewer'):
        return server.approve(self.pid, 'delivery-planning', actor, 'approve',
                              expected_fingerprint=fingerprint)

    def test_missing_test_cases_prevent_approval(self):
        self.write_document('planning/test-plan.md', '# Test plan')
        with self.assertRaisesRegex(ValueError, 'planning/test-cases/functional.md'):
            self.approve(self.review()['fingerprint'])

    def test_review_requires_quality_role_and_current_fingerprint(self):
        self.write_bundle()
        original = self.review()
        with self.assertRaises(PermissionError):
            self.approve(original['fingerprint'], actor='owner')
        self.write_document('planning/test-cases/functional.md', '# Updated functional cases')
        with self.assertRaisesRegex(ValueError, 'Review content changed'):
            self.approve(original['fingerprint'])
        current = self.review()
        result = self.approve(current['fingerprint'])
        self.assertEqual(result['state']['currentStage'], 'code')
        self.assertEqual(len(result['approval']['reviewedArtifacts']), 6)
        self.assertEqual(len(current['documents']), 6)

    def test_stage_documents_show_matching_approval_and_later_edit(self):
        self.write_bundle()
        self.approve(self.review()['fingerprint'])
        self.write_document('planning/test-plan.md', '# Revised plan')
        self.write_document('design/design.md', '# Detailed design')
        files = {item['path']: item for item in server.stage_documents(
            self.pid, 'delivery-planning',
        )['files']}
        self.assertFalse(files['planning/test-plan.md']['matchesRecordedApproval'])
        self.assertTrue(files['planning/test-cases/functional.md']['matchesRecordedApproval'])
        self.assertNotIn('design/design.md', files)
