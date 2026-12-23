# @file auto_draft.py
# @brief Turn new stable Spicetify/ivLyrics releases into a tested draft release the owner installs before publishing.
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from dependencies import ROOT, load
from upstream_updates import check, stage, promote

# Only these have an immutable stage step; SpotX, Node and Spotify still change by hand.
STAGEABLE = {'spicetify': 'Spicetify', 'ivlyrics': 'ivLyrics'}
CANDIDATE = ROOT / 'work/candidate-components.json'
REPORT = ROOT / 'work/compatibility-candidate.json'
# What the read-only build job hands to the job that may push: these files, the installer, the notes and meta.json.
HANDOFF = ROOT / 'work/draft-handoff'
CHANGED = ('components.json', 'release.json', 'bridge.py', 'hangul-lyrics.js', 'README.md', 'README.en.md')
REPO = os.environ.get('GITHUB_REPOSITORY', 'ForUltraplayer/SPOTIFY_PC')


def run(*command):
    subprocess.run(command, cwd=ROOT, check=True)


def output(*command):
    return subprocess.run(command, cwd=ROOT, check=True, capture_output=True, text=True, encoding='utf-8').stdout


def candidates(status):
    """(component, upstream tag, version) for each stageable component with a newer stable release."""
    return [(row['component'], row['url'].rsplit('/', 1)[1], row['latest']) for row in status['components']
            if row['component'] in STAGEABLE and row['status'] == 'candidate']


def edit(path, replacements):
    """Replace each (old, new) pair; a pattern that is missing means the file changed shape, so stop."""
    with open(ROOT / path, encoding='utf-8', newline='') as file: text = file.read()
    for old, new in replacements:
        if old not in text: raise ValueError(path+': '+old+' not found')
        text = text.replace(old, new)
    with open(ROOT / path, 'w', encoding='utf-8', newline='') as file: file.write(text)


def add_history(path, line):
    """Insert [line] before the first "- `x.y.z`: " entry of the newest-first README history."""
    with open(ROOT / path, encoding='utf-8', newline='') as file: text = file.read()
    newline = '\r\n' if '\r\n' in text else '\n'
    lines = text.split(newline)
    first = next((i for i, row in enumerate(lines) if re.match(r'- `\d+\.\d+\.\d+`: ', row)), None)
    if first is None: raise ValueError(path+': changelog entry not found')
    lines.insert(first, line)
    with open(ROOT / path, 'w', encoding='utf-8', newline='') as file: file.write(newline.join(lines))


def bump(old, new, changes):
    edit('bridge.py', [('VERSION = "'+old+'"', 'VERSION = "'+new+'"')])
    edit('hangul-lyrics.js', [("version: '"+old+"',", "version: '"+new+"',")])
    edit('release.json', [('"version": "'+old+'"', '"version": "'+new+'"'), ('"helper_version": "'+old+'"', '"helper_version": "'+new+'"')])
    # The READMEs name the public version, which stays behind release.json while a pre-release is out.
    with open(ROOT / 'README.md', encoding='utf-8') as file:
        found = re.search(r'공개 버전은 \*\*`(\d+\.\d+\.\d+)`\*\*입니다', file.read())
    if not found: raise ValueError('README.md: the public version sentence not found')
    public = found.group(1)
    links = [('/tag/v'+public, '/tag/v'+new), ('SpotifyHangul-'+public+'-Setup.exe', 'SpotifyHangul-'+new+'-Setup.exe'),
             (' \u2013 '+public+')</strong></summary>', ' \u2013 '+new+')</strong></summary>')]
    edit('README.md', [('공개 버전은 **`'+public+'`**입니다', '공개 버전은 **`'+new+'`**입니다')] + links)
    edit('README.en.md', [('Current public version: **`'+public+'`**.', 'Current public version: **`'+new+'`**.')] + links)
    add_history('README.md', '- `'+new+'`: '+', '.join(changes)+' 적용')
    add_history('README.en.md', '- `'+new+'`: '+', '.join(changes))


def notes(old, new, rows, previous):
    """Release page text: the changes, then the install and known-issue sections of the last release."""
    sections = {}
    for part in previous.replace('\r\n', '\n').split('### ')[1:]:
        title, _, body = part.partition('\n')
        sections[title.strip()] = body.strip().replace('SpotifyHangul-'+old+'-Setup', 'SpotifyHangul-'+new+'-Setup')
    repository = lambda c: load()['components'][c]['repository']
    text = '### 변경 사항\n\n'+'\n'.join('- '+STAGEABLE[c]+' '+v+' 적용 ([원본 릴리스](https://github.com/'+repository(c)+'/releases/tag/'+t+'))' for c, t, v in rows)+'\n'
    for title in ('설치와 업데이트', '알려진 문제'):
        if sections.get(title): text += '\n### '+title+'\n\n'+sections[title]+'\n'
    english = '\n'.join('- '+STAGEABLE[c]+' '+v+'.' for c, t, v in rows)
    install = sections.get('English', '').partition('**Install:**')
    return text+'\n### English\n\n'+english+('\n\n**Install:**'+install[2] if install[1] else '')+'\n'


def next_version():
    """(current version, next patch version) from release.json."""
    old = json.loads((ROOT / 'release.json').read_text(encoding='utf-8'))['version']
    major, minor, patch = map(int, old.split('.'))
    return old, f'{major}.{minor}.{patch + 1}'


def drafted(tag):
    """Whether a release or draft has this tag. Drafts are listed only to a token that can push to the repository."""
    return tag in output('gh', 'api', 'repos/'+REPO+'/releases', '--paginate', '-q', '.[].tag_name').split()


def step_output(name, value):
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as file: file.write(name+'='+value+'\n')


def gate(dry_run):
    """Whether the build should run: not while this version already waits as a draft the owner has not published."""
    tag = 'v'+next_version()[1]
    proceed = dry_run or not drafted(tag)
    # An unpublished draft waits for the owner; a newer upstream release joins after it is published or deleted.
    if not proceed: print(tag+' already exists as a release or draft.')
    step_output('proceed', 'true' if proceed else 'false')


def build(dry_run):
    """Stage, check and build with no write access; leave what publish() needs in HANDOFF."""
    rows = candidates(check(load()))
    if not rows and not dry_run:
        print('No new stable Spicetify or ivLyrics release.'); step_output('draft', 'false'); return
    # Without a candidate a dry run still bumps and builds, so the pipeline can be tried on the runner.
    old, new = next_version()
    for component, upstream, version in rows:
        stage(component, upstream, CANDIDATE)
        run(sys.executable, 'scripts/check_compatibility.py', '--manifest', str(CANDIDATE), '--report', str(REPORT))
        promote(CANDIDATE, REPORT)
    bump(old, new, [STAGEABLE[c]+' '+v for c, t, v in rows] or ['dry run'])
    run(sys.executable, 'scripts/check_compatibility.py')
    out = ROOT / 'work/release-candidates' / (new+'-auto')
    run(sys.executable, 'scripts/prepare_release.py', '--output-dir', str(out))
    run(sys.executable, 'scripts/build_installer.py', '--output-dir', str(out), '--source-archive', str(out / ('SpotifyHangul-'+new+'-source-preview.zip')))
    setup = out / ('SpotifyHangul-'+new+'-Setup.exe')
    previous = '' if dry_run else output('gh', 'api', 'repos/'+REPO+'/releases/latest', '-q', '.body')
    (out / 'release-notes.md').write_text(notes(old, new, rows, previous), encoding='utf-8')
    if dry_run:
        print('Dry run: '+str(setup)); step_output('draft', 'false'); return
    if HANDOFF.exists(): shutil.rmtree(HANDOFF)
    HANDOFF.mkdir(parents=True)
    for name in CHANGED: shutil.copyfile(ROOT / name, HANDOFF / name)
    shutil.copyfile(setup, HANDOFF / setup.name)
    shutil.copyfile(out / 'release-notes.md', HANDOFF / 'release-notes.md')
    (HANDOFF / 'meta.json').write_text(json.dumps({'version': new, 'message': 'Release '+new+': '+', '.join(STAGEABLE[c]+' '+v for c, t, v in rows)+' (automatic draft)'}), encoding='utf-8')
    step_output('draft', 'true')


def publish():
    """Push the handed-over files as auto/v<version> and create the draft. Runs only git and gh: nothing from upstream."""
    meta = json.loads((HANDOFF / 'meta.json').read_text(encoding='utf-8'))
    # The version comes from this checkout, so the build job cannot choose another tag or branch.
    new = next_version()[1]
    handed = json.loads((HANDOFF / 'release.json').read_text(encoding='utf-8'))['version']
    if meta['version'] != new or handed != new: raise ValueError('Handed-over version '+meta['version']+'/'+handed+' is not '+new)
    tag, branch = 'v'+new, 'auto/v'+new
    setup = HANDOFF / ('SpotifyHangul-'+new+'-Setup.exe')
    if not setup.is_file(): raise ValueError('Handed-over installer missing: '+setup.name)
    # Checked again here: a draft may have appeared while the build ran.
    if drafted(tag):
        print(tag+' already exists as a release or draft.'); return
    for name in CHANGED: shutil.copyfile(HANDOFF / name, ROOT / name)
    bot = ['-c', 'user.name=github-actions[bot]', '-c', 'user.email=41898282+github-actions[bot]@users.noreply.github.com']
    run('git', 'switch', '-c', branch)
    run('git', 'add', *CHANGED)
    run('git', *bot, 'commit', '-m', meta['message'])
    # The branch is this job's own; a draft deleted earlier may have left one behind.
    run('git', 'push', '--force', 'origin', 'HEAD:refs/heads/'+branch)
    run('gh', 'release', 'create', tag, '--repo', REPO, '--draft', '--target', branch, '--title', tag,
        '--notes-file', str(HANDOFF / 'release-notes.md'), str(setup))
    print('Draft '+tag+' created from '+branch)


def main():
    parser = argparse.ArgumentParser()
    # gate and publish need a token that can push; build runs upstream code and gets a read-only one.
    parser.add_argument('action', choices=('gate', 'build', 'publish'))
    parser.add_argument('--dry-run', action='store_true', help='Build locally; push no branch and create no release')
    args = parser.parse_args()
    if args.action == 'gate': gate(args.dry_run)
    elif args.action == 'build': build(args.dry_run)
    else: publish()


if __name__ == '__main__':
    main()
