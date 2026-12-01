# @file test_report_upstream.py
# @brief Check upstream change issues: safe quoting of upstream text, report contents and one open issue per component.
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import patch
import report_upstream


class ReportUpstreamTest(unittest.TestCase):
    def test_fence_outlasts_backticks_inside_and_truncates(self):
        text = report_upstream.fence('@someone fixed #12 ```code```', 1000)
        self.assertTrue(text.startswith('````text\n') and text.endswith('\n````'))
        self.assertIn('…(이하 생략)', report_upstream.fence('x' * 20, 5))
        self.assertIn('(없음)', report_upstream.fence(None, 10))

    def test_release_report_has_notes_commits_and_files(self):
        calls = []
        def get(path):
            calls.append(path)
            if '/compare/' in path:
                return {'ahead_by': 2, 'commits': [{'commit': {'message': 'old\n\nbody'}}, {'commit': {'message': 'new'}}],
                        'files': [{'filename': 'Utils.js'}]}
            return {'body': 'Notes @user'}
        row = {'component': 'ivlyrics', 'latest': '7.0.19', 'url': 'https://github.com/ivLis-Studio/ivLyrics/releases/tag/v7.0.19'}
        prefix, title, text = report_upstream.report(row, {'repository': 'ivLis-Studio/ivLyrics', 'version': '7.0.18', 'revision': 'abc'}, get)
        self.assertEqual(('원본 업데이트: ivLyrics ', '원본 업데이트: ivLyrics 7.0.19'), (prefix, title))
        self.assertEqual(['ivLis-Studio/ivLyrics/compare/abc...v7.0.19', 'ivLis-Studio/ivLyrics/releases/tags/v7.0.19'], calls)
        self.assertIn('```text\nnew\nold\n```', text)
        self.assertIn('```text\nNotes @user\n```', text)
        self.assertIn('Utils.js', text)
        self.assertIn('자동 초안', text)

    def test_commit_tracked_report_uses_short_revisions(self):
        row = {'component': 'spotx', 'latest': 'c'*40, 'url': 'https://github.com/x/y/commit/'+'c'*40}
        get = lambda path: {'ahead_by': 0, 'commits': [], 'files': []}
        prefix, title, text = report_upstream.report(row, {'repository': 'x/y', 'track': 'commit', 'revision': 'a'*40}, get)
        self.assertEqual('원본 업데이트: SpotX '+'c'*7, title)
        self.assertNotIn('릴리스 노트', text)
        self.assertIn('따로 요청', text)

    def run_publish(self, issues, title='원본 업데이트: SpotX bbbbbbb'):
        calls = []
        def run(*args):
            calls.append(args[:2])
            return json.dumps(issues) if args[:2] == ('issue', 'list') else ''
        return report_upstream.publish('원본 업데이트: SpotX ', title, 'body', run), calls

    def test_publish_creates_moves_or_skips(self):
        self.assertEqual(('created', [('issue', 'list'), ('issue', 'create')]), self.run_publish([]))
        result, calls = self.run_publish([{'number': 3, 'title': '원본 업데이트: SpotX aaaaaaa', 'state': 'OPEN'}])
        self.assertEqual(('updated', [('issue', 'list'), ('issue', 'edit'), ('issue', 'comment')]), (result, calls))
        # A closed issue of the same version means the owner already saw it.
        self.assertEqual('known', self.run_publish([{'number': 2, 'title': '원본 업데이트: SpotX bbbbbbb', 'state': 'CLOSED'}])[0])
        # A closed older issue is not reopened; the new version gets its own issue.
        self.assertEqual('created', self.run_publish([{'number': 1, 'title': '원본 업데이트: SpotX aaaaaaa', 'state': 'CLOSED'}])[0])

    def test_license_blocked_report_uses_fixed_title_and_explains_limit(self):
        row = {'component': 'ivlyrics', 'status': 'license-blocked', 'current': '7.1.14', 'latest': '7.1.18',
               'max_version': '7.1.17', 'reason': 'Source-Available License 1.0',
               'url': 'https://github.com/ivLis-Studio/ivLyrics/releases/tag/v7.1.18'}
        prefix, title, text = report_upstream.report(row, {'repository': 'ivLis-Studio/ivLyrics', 'version': '7.1.14'},
                                                     get=lambda _: self.fail('no network expected'))
        expected = '라이선스 상한: ivLyrics 7.1.17 이후 버전은 반영 불가'
        self.assertEqual((expected, expected), (prefix, title))
        self.assertIn('7.1.18', text)
        self.assertIn('7.1.17', text)
        self.assertIn('Source-Available License 1.0', text)


    def test_held_report_uses_one_fixed_title_and_explains_the_hold(self):
        row = {'component': 'ivlyrics', 'status': 'held', 'current': '7.1.17', 'latest': '8.0.2', 'hold_from': '7.2.0',
               'reason': 'esbuild-built src/ tree', 'url': 'https://github.com/ivLis-Studio/ivLyrics/releases/tag/v8.0.2'}
        prefix, title, text = report_upstream.report(row, {'repository': 'ivLis-Studio/ivLyrics', 'version': '7.1.17'},
                                                     get=lambda _: self.fail('no network expected'))
        expected = '반영 보류: ivLyrics 7.2.0 이후 버전은 이식 전까지 자동 반영 안 함'
        self.assertEqual((expected, expected), (prefix, title))
        for part in ('8.0.2', '7.1.17', 'esbuild-built src/ tree', 'hold_from'): self.assertIn(part, text)
        # A later release gives the same title, so publish() reports it as known instead of opening another issue.
        self.assertEqual(title, report_upstream.report(dict(row, latest='8.1.0'), {'version': '7.1.17'})[1])

    def test_one_failed_report_does_not_stop_the_others(self):
        rows = [{'component': 'spotx', 'status': 'candidate'}, {'component': 'node', 'status': 'candidate'}]
        published = []
        def report(row, item):
            if row['component'] == 'spotx': raise OSError('compare failed')
            return 'p ', 'title '+row['component'], 'text'
        with patch.object(report_upstream, 'load', return_value={'components': {'spotx': {}, 'node': {}}}), \
                patch.object(report_upstream, 'check', return_value={'components': rows}), \
                patch.object(report_upstream, 'gh'), patch.object(report_upstream, 'report', report), \
                patch.object(report_upstream, 'publish', lambda *args: published.append(args[1]) or 'created'), \
                redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as stop: report_upstream.main()
        self.assertEqual(1, stop.exception.code)
        self.assertEqual(['title node'], published)


if __name__ == '__main__':
    unittest.main()
