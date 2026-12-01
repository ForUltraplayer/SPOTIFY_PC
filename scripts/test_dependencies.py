# @file test_dependencies.py
# @brief Check manifest integrity and ensure detection failures cannot become successful promotions.
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from dependencies import load, fingerprint, verify
from upstream_updates import check, compare, promote, stage, version_key


def releases(*tags, prerelease=()):
    """A GitHub release listing, in the order given."""
    return lambda _: [{'tag_name': t, 'html_url': 'https://github.com/a/b/releases/tag/'+t, 'draft': False,
                       'prerelease': t in prerelease} for t in tags]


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
        blocked = check(data, get=releases('v7.1.18'))['components'][0]
        self.assertEqual('license-blocked', blocked['status'])
        self.assertEqual('7.1.17', blocked['max_version'])
        self.assertEqual('r', blocked['reason'])
        allowed = check(data, get=releases('v7.1.17'))['components'][0]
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
        release = lambda tag: {'tag_name': tag, 'html_url': 'https://github.com/x/releases/tag/'+tag, 'draft': False, 'prerelease': False}
        get = lambda path: release(tags[path.rsplit('/releases/', 1)[0]]) if path.endswith('/releases/latest') \
            else [release(tags[path.rsplit('/releases', 1)[0]])]
        rows = {row['component']: row for row in check(data, get=get)['components']}
        self.assertEqual('held', rows['ivlyrics']['status'])
        self.assertEqual('7.2.0', rows['ivlyrics']['hold_from'])
        self.assertTrue(rows['ivlyrics']['reason'])
        self.assertEqual('candidate', rows['spicetify']['status'])
        import auto_draft
        self.assertEqual([('spicetify', 'v9.0.0', '9.0.0')], auto_draft.candidates(check(data, get=get)))

    def test_hold_starts_at_its_version(self):
        data = {'components': {'ivlyrics': {'repository': 'a/b', 'version': '7.1.17', 'hold_from': '7.2.0', 'hold_reason': 'r'}}}
        below = check(data, get=releases('v7.1.18'))['components'][0]
        self.assertEqual('candidate', below['status'])
        self.assertNotIn('hold_from', below)
        at = check(data, get=releases('v7.2.0'))['components'][0]
        self.assertEqual(('held', 'r'), (at['status'], at['reason']))

    def test_a_patch_below_the_hold_is_still_found_behind_newer_releases(self):
        data = {'components': {'ivlyrics': {'repository': 'a/b', 'version': '7.1.17', 'hold_from': '7.2.0', 'hold_reason': 'r'}}}
        row = check(data, get=releases('v8.0.2', 'v8.0.1', 'v7.1.18', 'v7.2.0', 'v7.1.17'))['components'][0]
        self.assertEqual(('candidate', '7.1.18'), (row['status'], row['latest']))
        self.assertTrue(row['url'].endswith('/v7.1.18'), 'auto_draft and report_upstream take the tag from the url')
        self.assertNotIn('hold_from', row)
        # Without one, the newest release keeps the fixed held report.
        row = check(data, get=releases('v8.0.2', 'v7.2.0', 'v7.1.17'))['components'][0]
        self.assertEqual(('held', '8.0.2'), (row['status'], row['latest']))

    def test_node_follows_its_release_line_and_skips_suffixed_tags(self):
        # The 2026-12-01 listing: GitHub's "latest" was v27.0.0-alpha.0.2.0, marked as a full release.
        listing = releases('v26.14.0', 'v24.23.0', 'v27.0.0-alpha.0.2.0', 'v27.0.0-alpha.0.1.1', 'v27.0.0-alpha.0.1.0',
                           'v26.13.1', 'v24.22.3', 'v22.23.5', prerelease=('v27.0.0-alpha.0.1.0',))
        data = {'components': {'node': {'repository': 'nodejs/node', 'version': '24.22.3', 'track': 'release', 'release_line': '24-lts'}}}
        row = check(data, get=listing)['components'][0]
        self.assertEqual(('candidate', '24.23.0'), (row['status'], row['latest']))
        data['components']['node']['version'] = '24.23.0'
        self.assertEqual('current', check(data, get=listing)['components'][0]['status'])
        for line in ('30-lts', 'lts'):
            data['components']['node']['release_line'] = line
            self.assertEqual('unavailable', check(data, get=listing)['components'][0]['status'], line)

    def test_only_a_newer_release_is_a_candidate(self):
        data = {'components': {'yt_dlp': {'repository': 'a/b', 'version': '2026.11.23'}}}
        latest = lambda tag: (lambda _: {'tag_name': tag, 'html_url': 'u'})
        self.assertEqual('candidate', check(data, get=latest('2026.12.01'))['components'][0]['status'])
        self.assertEqual('current', check(data, get=latest('2026.11.23'))['components'][0]['status'])
        self.assertEqual('not-newer', check(data, get=latest('2026.10.26'))['components'][0]['status'])

    def test_versions_with_suffixes_are_ordered_not_failed(self):
        for older, newer in (('jdk-21.0.13+9', 'jdk-21.0.13.1+2'), ('jdk-21.0.12.1+1', 'jdk-21.0.13+9'),
                             ('2.3.0-hangul.3', '2.3.0-hangul.10'), ('2.3.0-hangul.10', '2.4.1-hangul.4'),
                             ('2026.03.17', '2026.11.23'), ('27.0.0-alpha.0.2.0', '27.0.0'), ('7.1.9', '7.1.17')):
            with self.subTest(older=older, newer=newer):
                self.assertLess(version_key(older), version_key(newer))
                self.assertEqual('candidate', compare(newer, older))
        self.assertEqual('current', compare('jdk-21.0.13.1+2', 'jdk-21.0.13.1+2'))
        with self.assertRaises(ValueError): version_key('nightly')
        # A suffixed tag on a held component is skipped, not a failure, and the other components are still checked.
        data = {'components': {'ivlyrics': {'repository': 'a/b', 'version': '7.1.17', 'hold_from': '7.2.0'},
                               'extensions_pc': {'repository': 'c/d', 'version': '2.3.0-hangul.3'}}}
        get = lambda path: releases('v8.1.0-beta', 'v7.1.17')(path) if path.startswith('a/b') else {'tag_name': 'v2.4.1-hangul.4', 'html_url': 'u'}
        rows = {row['component']: row['status'] for row in check(data, get=get)['components']}
        self.assertEqual({'ivlyrics': 'current', 'extensions_pc': 'candidate'}, rows)

    def test_held_candidate_is_rejected_before_network_access(self):
        with patch('upstream_updates.api') as api:
            with self.assertRaisesRegex(ValueError, 'held until ported'): stage('ivlyrics', 'v8.0.2', Path('unused'))
            api.assert_not_called()


if __name__ == '__main__': unittest.main()
