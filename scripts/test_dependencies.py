# @file test_dependencies.py
# @brief Check manifest integrity and ensure detection failures cannot become successful promotions.
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from dependencies import load, fingerprint, verify
from upstream_updates import check, promote, stage


class DependenciesTest(unittest.TestCase):
    def test_manifest_rejects_artifact_traversal(self):
        data = copy.deepcopy(load())
        data['artifacts']['../outside.zip'] = next(iter(data['artifacts'].values()))
        with tempfile.TemporaryDirectory() as area:
            path = Path(area, 'components.json')
            path.write_text(json.dumps(data))
            with self.assertRaises(ValueError): load(path)

    def test_digest_and_size_are_both_checked(self):
        with tempfile.TemporaryDirectory() as area:
            path = Path(area, 'source.zip'); path.write_bytes(b'changed')
            with self.assertRaises(ValueError): verify(path, {'bytes': 7, 'sha256': '0'*64})

    def test_outage_is_not_reported_as_current(self):
        data = {'components': {'ivlyrics': {'repository': 'a/b', 'version': '1.0.0'}}}
        result = check(data, get=lambda _: (_ for _ in ()).throw(OSError()))
        self.assertEqual('unavailable', result['components'][0]['status'])

    def test_commit_tracking_does_not_follow_old_release_tags(self):
        data = {'components': {'spotx': {'repository': 'a/b', 'revision': 'old', 'track': 'commit'}}}
        result = check(data, get=lambda url: [{'sha': 'new'}])
        self.assertEqual('candidate', result['components'][0]['status'])
        self.assertEqual('new', result['components'][0]['latest'])

    def test_unchanged_size_is_not_claimed_as_verified(self):
        result = check({'components': {'spotify': {'url': 'https://example.com', 'bytes': 10}}}, head=lambda _: 10)
        self.assertEqual('size-unchanged', result['components'][0]['status'])

    def test_failed_or_stale_proof_cannot_promote(self):
        with tempfile.TemporaryDirectory() as area:
            candidate = Path(area, 'candidate.json'); candidate.write_text(json.dumps(load()))
            report = Path(area, 'report.json')
            for proof in ({'result': 'failed'}, {'result': 'passed', 'manifest': fingerprint(load()), 'baseline': 'old'}):
                report.write_text(json.dumps(proof))
                with self.assertRaises(ValueError): promote(candidate, report)

    def test_older_candidate_is_rejected_before_network_access(self):
        with patch('upstream_updates.api') as api:
            with self.assertRaises(ValueError): stage('spicetify', 'v0.0.1', Path('unused'))
            api.assert_not_called()

    def test_manifest_enforces_max_version(self):
        data = copy.deepcopy(load())
        data['components']['ivlyrics']['max_version'] = '7.1.17'
        with tempfile.TemporaryDirectory() as area:
            path = Path(area, 'components.json')
            data['components']['ivlyrics']['version'] = '7.1.18'
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, 'license limit'): load(path)
            data['components']['ivlyrics']['version'] = '7.1.17'
            path.write_text(json.dumps(data))
            self.assertEqual('7.1.17', load(path)['components']['ivlyrics']['version'])

    def test_check_blocks_release_above_max_version(self):
        data = {'components': {'ivlyrics': {'repository': 'a/b', 'version': '7.1.14', 'max_version': '7.1.17', 'max_version_reason': 'r'}}}
        blocked = check(data, get=lambda _: {'tag_name': 'v7.1.18', 'html_url': 'u'})['components'][0]
        self.assertEqual('license-blocked', blocked['status'])
        self.assertEqual('7.1.17', blocked['max_version'])
        self.assertEqual('r', blocked['reason'])
        allowed = check(data, get=lambda _: {'tag_name': 'v7.1.17', 'html_url': 'u'})['components'][0]
        self.assertEqual('candidate', allowed['status'])
        self.assertNotIn('max_version', allowed)

    def test_license_blocked_candidate_is_rejected_before_network_access(self):
        data = copy.deepcopy(load())
        data['components']['ivlyrics']['max_version'] = '7.1.17'
        with patch('upstream_updates.api') as api, patch('upstream_updates.load', return_value=data):
            with self.assertRaisesRegex(ValueError, 'license limit'): stage('ivlyrics', 'v7.1.18', Path('unused'))
            api.assert_not_called()


    def test_held_release_is_not_a_candidate_while_others_still_are(self):
        # The real manifest holds ivLyrics from 7.2.0; Spicetify in the same check stays an ordinary candidate.
        real = load()['components']
        data = {'components': {name: real[name] for name in ('ivlyrics', 'spicetify')}}
        tags = {real['ivlyrics']['repository']: 'v8.0.2', real['spicetify']['repository']: 'v9.0.0'}
        get = lambda path: {'tag_name': tags[path.rsplit('/releases/', 1)[0]], 'html_url': 'https://github.com/x/releases/tag/'+tags[path.rsplit('/releases/', 1)[0]]}
        rows = {row['component']: row for row in check(data, get=get)['components']}
        self.assertEqual('held', rows['ivlyrics']['status'])
        self.assertEqual('7.2.0', rows['ivlyrics']['hold_from'])
        self.assertTrue(rows['ivlyrics']['reason'])
        self.assertEqual('candidate', rows['spicetify']['status'])
        import auto_draft
        self.assertEqual([('spicetify', 'v9.0.0', '9.0.0')], auto_draft.candidates(check(data, get=get)))

    def test_hold_starts_at_its_version(self):
        data = {'components': {'ivlyrics': {'repository': 'a/b', 'version': '7.1.17', 'hold_from': '7.2.0', 'hold_reason': 'r'}}}
        below = check(data, get=lambda _: {'tag_name': 'v7.1.18', 'html_url': 'u'})['components'][0]
        self.assertEqual('candidate', below['status'])
        self.assertNotIn('hold_from', below)
        at = check(data, get=lambda _: {'tag_name': 'v7.2.0', 'html_url': 'u'})['components'][0]
        self.assertEqual(('held', 'r'), (at['status'], at['reason']))

    def test_held_candidate_is_rejected_before_network_access(self):
        with patch('upstream_updates.api') as api:
            with self.assertRaisesRegex(ValueError, 'held until ported'): stage('ivlyrics', 'v8.0.2', Path('unused'))
            api.assert_not_called()


if __name__ == '__main__': unittest.main()
