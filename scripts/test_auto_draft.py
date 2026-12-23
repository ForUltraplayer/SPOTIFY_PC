# @file test_auto_draft.py
# @brief Check the automatic draft's candidate choice, version bump and release notes without network or Git.
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import re
import shutil
import tempfile
import unittest
from unittest.mock import patch
import auto_draft
from dependencies import ROOT

FILES = ('bridge.py', 'hangul-lyrics.js', 'release.json', 'README.md', 'README.en.md')


class AutoDraftTest(unittest.TestCase):
    def setUp(self):
        self.area = Path(tempfile.mkdtemp())
        for name in FILES: shutil.copyfile(ROOT / name, self.area / name)
        self.root = patch.object(auto_draft, 'ROOT', self.area)
        self.root.start()
        self.old = __import__('json').loads((ROOT / 'release.json').read_text(encoding='utf-8'))['version']

    def tearDown(self):
        self.root.stop()
        shutil.rmtree(self.area)

    def read(self, name):
        return (self.area / name).read_bytes().decode('utf-8')

    def test_candidates_keep_stageable_newer_releases_with_their_tag(self):
        status = {'components': [
            {'component': 'ivlyrics', 'status': 'candidate', 'latest': '7.0.19', 'url': 'https://github.com/a/b/releases/tag/v7.0.19'},
            {'component': 'spicetify', 'status': 'current', 'latest': '2.46.4', 'url': 'https://github.com/c/d/releases/tag/v2.46.4'},
            {'component': 'node', 'status': 'candidate', 'latest': '26.13.0', 'url': 'https://github.com/nodejs/node/releases/tag/v26.13.0'},
            {'component': 'spotify', 'status': 'candidate', 'bytes': 1}]}
        self.assertEqual([('ivlyrics', 'v7.0.19', '7.0.19')], auto_draft.candidates(status))

    def test_bump_moves_every_version_but_keeps_history(self):
        before = {name: self.read(name) for name in FILES}
        auto_draft.bump(self.old, '9.9.9', ['ivLyrics 7.0.19'])
        self.assertIn('VERSION = "9.9.9"', self.read('bridge.py'))
        self.assertIn("version: '9.9.9',", self.read('hangul-lyrics.js'))
        self.assertEqual(2, self.read('release.json').count('"9.9.9"'))
        for name, sentence in (('README.md', '공개 버전은 **`{}`**입니다'),
                               ('README.en.md', 'Current public version: **`{}`**.')):
            text = self.read(name)
            self.assertIn(sentence.format('9.9.9'), text)
            self.assertNotIn(sentence.format(self.old), text)
            self.assertIn('/tag/v9.9.9', text)
            self.assertNotIn('/tag/v'+self.old, text)
            self.assertEqual(before[name].count('SpotifyHangul-'+self.old+'-Setup.exe'),
                             text.count('SpotifyHangul-9.9.9-Setup.exe'))
            self.assertGreaterEqual(text.count('SpotifyHangul-9.9.9-Setup.exe'), 2)
            self.assertNotIn('SpotifyHangul-'+self.old+'-Setup.exe', text)
            self.assertIn(' \u2013 9.9.9)</strong></summary>', text)
            self.assertNotIn(' \u2013 '+self.old+')</strong></summary>', text)
            # History entries and "from x.y.z" sentences still name the version that shipped them.
            old_entry = '- `'+self.old+'`: '
            self.assertGreater(before[name].count(old_entry), 0)
            self.assertEqual(before[name].count(old_entry), text.count(old_entry))
            history = [row.rstrip('\r') for row in text.split('\n') if re.match(r'- `\d+\.\d+\.\d+`: ', row)]
            self.assertEqual('- `9.9.9`: ivLyrics 7.0.19'+(' 적용' if name == 'README.md' else ''), history[0])
            self.assertTrue(history[1].startswith(old_entry))
            self.assertEqual('\r\n' in before[name], '\r\n' in text)

    def test_bump_after_a_pre_release_moves_the_readmes_from_the_public_version(self):
        # A pre-release moves release.json on and leaves the READMEs on the public version.
        auto_draft.bump(self.old, '9.9.8', ['ivLyrics 7.0.19'])
        for name in ('README.md', 'README.en.md'):
            path = self.area / name
            text = path.read_text(encoding='utf-8')
            path.write_text(text.replace('9.9.8', self.old), encoding='utf-8')
        auto_draft.bump('9.9.8', '9.9.9', ['ivLyrics 7.0.19'])
        self.assertIn('"version": "9.9.9"', self.read('release.json'))
        self.assertIn('공개 버전은 **`9.9.9`**입니다', self.read('README.md'))
        self.assertIn('Current public version: **`9.9.9`**.', self.read('README.en.md'))
        for name in ('README.md', 'README.en.md'):
            text = self.read(name)
            self.assertIn('/tag/v9.9.9', text)
            self.assertIn('SpotifyHangul-9.9.9-Setup.exe', text)
            self.assertIn(' \u2013 9.9.9)</strong></summary>', text)

    def test_bump_stops_when_a_file_changed_shape(self):
        original = {name: (self.area / name).read_bytes() for name in FILES}
        ko = self.read('README.md')
        cases = (
            ('missing README.md public version', 'README.md', 'no version here', 'public version sentence not found'),
            ('missing README.en.md public version', 'README.en.md', 'no version here', 'Current public version'),
            ('missing changelog summary range', 'README.md', ko.replace(' \u2013 '+self.old+')</strong></summary>', ')</strong></summary>'), '</strong></summary>'),
            ('missing changelog entries', 'README.md', re.sub(r'(?m)^- `\d+\.\d+\.\d+`: .*$', '', ko), 'changelog entry not found'),
        )
        for label, target, content, expected in cases:
            with self.subTest(label):
                for name, raw in original.items(): (self.area / name).write_bytes(raw)
                (self.area / target).write_text(content, encoding='utf-8')
                with self.assertRaisesRegex(ValueError, expected):
                    auto_draft.bump(self.old, '9.9.9', ['ivLyrics 7.0.19'])

    def test_notes_carry_install_and_known_issues_to_the_new_setup(self):
        previous = ('### 변경 사항\r\n\r\n- old change\r\n\r\n### 설치와 업데이트\r\n\r\n- run `SpotifyHangul-0.7.11-Setup.exe`\r\n\r\n'
                    '### 알려진 문제\r\n\r\n- unsigned\r\n\r\n### English\r\n\r\n- old.\r\n\r\n**Install:** run `SpotifyHangul-0.7.11-Setup.exe`.\r\n')
        text = auto_draft.notes('0.7.11', '0.7.12', [('ivlyrics', 'v7.0.19', '7.0.19')], previous)
        self.assertIn('- ivLyrics 7.0.19 적용 ([원본 릴리스](https://github.com/ivLis-Studio/ivLyrics/releases/tag/v7.0.19))', text)
        self.assertIn('- run `SpotifyHangul-0.7.12-Setup.exe`', text)
        self.assertIn('- unsigned', text)
        self.assertIn('- ivLyrics 7.0.19.\n\n**Install:** run `SpotifyHangul-0.7.12-Setup.exe`.', text)
        self.assertNotIn('old change', text)
        self.assertNotIn('0.7.11', text)

    def outputs(self, call):
        """The GitHub step outputs [call] writes."""
        path = self.area / 'github-output'
        path.write_text('', encoding='utf-8')
        with patch.dict('os.environ', {'GITHUB_OUTPUT': str(path)}), redirect_stdout(io.StringIO()): call()
        return path.read_text(encoding='utf-8')

    def test_gate_stops_while_the_next_version_waits_as_a_draft(self):
        major, minor, patch_ = map(int, self.old.split('.'))
        tags = []
        with patch.object(auto_draft, 'drafted', lambda tag: tags.append(tag) or True):
            self.assertEqual('proceed=false\n', self.outputs(lambda: auto_draft.gate(False)))
            self.assertEqual('proceed=true\n', self.outputs(lambda: auto_draft.gate(True)))
        self.assertEqual([f'v{major}.{minor}.{patch_ + 1}'], tags, 'a dry run does not ask')
        with patch.object(auto_draft, 'drafted', lambda tag: False):
            self.assertEqual('proceed=true\n', self.outputs(lambda: auto_draft.gate(False)))

    def test_build_without_a_candidate_hands_nothing_over(self):
        with patch.object(auto_draft, 'check', lambda data: {'components': []}), patch.object(auto_draft, 'load', dict), \
                patch.object(auto_draft, 'run', lambda *a: self.fail('nothing to build')):
            self.assertEqual('draft=false\n', self.outputs(lambda: auto_draft.build(False)))

    def handoff(self, version):
        handoff = self.area / 'handoff'
        handoff.mkdir()
        for name in auto_draft.CHANGED: (handoff / name).write_text('handed '+name, encoding='utf-8')
        (handoff / 'release.json').write_text(json.dumps({'version': version}), encoding='utf-8')
        (handoff / ('SpotifyHangul-'+version+'-Setup.exe')).write_bytes(b'MZ')
        (handoff / 'release-notes.md').write_text('notes', encoding='utf-8')
        (handoff / 'meta.json').write_text(json.dumps({'version': version, 'message': 'Release '+version}), encoding='utf-8')
        return patch.object(auto_draft, 'HANDOFF', handoff)

    def test_publish_pushes_only_the_listed_files_of_the_next_version(self):
        major, minor, patch_ = map(int, self.old.split('.'))
        new = f'{major}.{minor}.{patch_ + 1}'
        (self.area / 'components.json').write_text('{}', encoding='utf-8')
        commands = []
        with self.handoff(new), patch.object(auto_draft, 'drafted', lambda tag: False), \
                patch.object(auto_draft, 'run', lambda *a: commands.append(a)), redirect_stdout(io.StringIO()):
            auto_draft.publish()
        self.assertEqual('handed bridge.py', self.read('bridge.py'))
        self.assertEqual([('git', 'switch', '-c', 'auto/v'+new), ('git', 'add', *auto_draft.CHANGED)], commands[:2])
        self.assertEqual(('git', 'push', '--force', 'origin', 'HEAD:refs/heads/auto/v'+new), commands[3])
        self.assertEqual(('gh', 'release', 'create', 'v'+new), commands[4][:4])
        self.assertIn('--draft', commands[4])

    def test_publish_refuses_another_version_and_an_existing_draft(self):
        commands = []
        with self.handoff('99.0.0'), patch.object(auto_draft, 'drafted', lambda tag: False), \
                patch.object(auto_draft, 'run', lambda *a: commands.append(a)):
            with self.assertRaisesRegex(ValueError, 'is not'): auto_draft.publish()
        shutil.rmtree(self.area / 'handoff')
        major, minor, patch_ = map(int, self.old.split('.'))
        with self.handoff(f'{major}.{minor}.{patch_ + 1}'), patch.object(auto_draft, 'drafted', lambda tag: True), \
                patch.object(auto_draft, 'run', lambda *a: commands.append(a)), redirect_stdout(io.StringIO()):
            auto_draft.publish()
        self.assertEqual([], commands)
        self.assertNotEqual('handed bridge.py', self.read('bridge.py'))


if __name__ == '__main__':
    unittest.main()
