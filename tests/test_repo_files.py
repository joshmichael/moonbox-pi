"""Checks that the files the setup scripts download are all in the repo.

The Pi setup downloads the TV menu's files from GitHub one by one, and the PC
setup downloads its helper and service. A file that's renamed or added without
updating those lists would only fail when someone installs, so check it here.
Runs anywhere, Windows included:  python -m unittest discover -s tests -p test_repo_files.py
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
OWNER, REPO = 'joshmichael', 'moonbox-pi'
TEXT_SUFFIXES = {'.sh', '.py', '.ps1', '.cs', '.md', '.yml'}


def read(name):
    return (ROOT / name).read_text(encoding='utf-8')


def text_files():
    for path in sorted(ROOT.rglob('*')):
        parts = path.relative_to(ROOT).parts
        if path.is_file() and path.suffix in TEXT_SUFFIXES and '.git' not in parts and '__pycache__' not in parts:
            # Join Python strings split over two lines ('...windows/'\n    'file.ps1'),
            # so a URL split that way is read whole.
            yield path.relative_to(ROOT).as_posix(), re.sub(r"'\s*\n\s*'", '', path.read_text(encoding='utf-8'))


def ps_assignments(text):
    """$Name = 'value' lines of a PowerShell script."""
    return dict(re.findall(r"^\$(\w+) = '([^']*)'", text, re.M))


class RepoFileTests(unittest.TestCase):
    def test_menu_files_match_the_menu_folder(self):
        """moonbox-pi.sh installs exactly the files in menu/: none missing, none forgotten."""
        m = re.search(r'^MENU_FILES=\(([^)]*)\)', read('moonbox-pi.sh'), re.M)
        self.assertIsNotNone(m, 'MENU_FILES not found in moonbox-pi.sh')
        listed = set(m.group(1).split())
        in_folder = {p.name for p in (ROOT / 'menu').iterdir() if p.suffix in ('.py', '.sh')}
        self.assertEqual(listed - in_folder, set(), 'in MENU_FILES but not in menu/')
        self.assertEqual(in_folder - listed, set(), 'in menu/ but not in MENU_FILES (it would not be installed)')

    def test_github_links_use_this_repo(self):
        for name, text in text_files():
            for repo in re.findall(r'github(?:usercontent)?\.com/%s/([\w.-]+)' % OWNER, text):
                with self.subTest(file=name):
                    self.assertEqual(repo, REPO)

    def test_raw_links_point_at_files(self):
        """Install commands and links in every file, README included."""
        pattern = r'raw\.githubusercontent\.com/%s/%s/main/([\w./-]+)' % (OWNER, REPO)
        found = 0
        for name, text in text_files():
            for path in re.findall(pattern, text):
                found += 1
                with self.subTest(file=name, link=path):
                    self.assertTrue((ROOT / path).is_file())
        self.assertGreater(found, 0)

    def test_pi_setup_downloads(self):
        # Whole paths only: ${RAW_URL}/menu/${f} is the menu files, checked above.
        paths = re.findall(r'\$\{RAW_URL\}/([^"\s$]+)(?=["\s])', read('moonbox-pi.sh'))
        self.assertGreater(len(paths), 0)
        for path in paths:
            with self.subTest(path=path):
                self.assertTrue((ROOT / path).is_file())

    def test_pc_setup_downloads(self):
        text = read('windows/moonbox-pc-setup.ps1')
        values = ps_assignments(text)
        paths = re.findall(r'\$RawUrl/([^"\s]+)', text)
        self.assertGreater(len(paths), 0)
        for path in paths:
            resolved = re.sub(r'\$(\w+)', lambda v: values.get(v.group(1), v.group(0)), path)
            with self.subTest(path=path):
                self.assertNotIn('$', resolved, 'unknown variable')
                self.assertTrue((ROOT / resolved).is_file(), resolved)


if __name__ == '__main__':
    unittest.main()
