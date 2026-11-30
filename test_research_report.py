import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from research_report import make_report, verify_run

class ResearchReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.folder = Path(cls.tmp.name)
        prices = cls.folder / 'prices.csv'
        with prices.open('w', newline='') as f:
            writer = csv.writer(f); writer.writerow(['date','close'])
            writer.writerows([(date(2020, 1, 1)+timedelta(days=i)).isoformat(), 100+i+(i%7)] for i in range(40))
        cls.prefix = cls.folder / 'run'
        env = dict(os.environ, MPLCONFIGDIR='/private/tmp/backtest-mpl')
        subprocess.run([sys.executable, 'walk_forward.py', str(prices), '--short-windows','1,2','--long-windows','3,5','--train-size','10','--test-size','6','--regime-trend-window','3','--regime-vol-window','3','--prefix',str(cls.prefix)], check=True, env=env, capture_output=True)

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def test_report_creation_and_expected_data(self):
        summary, folds, daily, grid, groups = verify_run(self.prefix)
        self.assertEqual(len(folds), summary['fold_count'])
        output = self.folder / 'report.pdf'
        make_report(self.prefix, output, 'Example')
        self.assertTrue(output.read_bytes().startswith(b'%PDF-'))
        self.assertGreater(output.stat().st_size, 5000)

    def test_detect_changed_snapshot(self):
        path = Path(str(self.prefix) + '_prices.csv')
        original = path.read_bytes()
        try:
            path.write_bytes(original + b'\n')
            with self.assertRaisesRegex(ValueError, 'hash does not match'): verify_run(self.prefix)
        finally: path.write_bytes(original)

    def test_detect_changed_return(self):
        path = Path(str(self.prefix) + '_report.json')
        original = path.read_text()
        try:
            report = json.loads(original); report['aggregate']['strategy_return_pct'] += 1
            path.write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, 'do not match reported returns'): verify_run(self.prefix)
        finally: path.write_text(original)

if __name__ == '__main__': unittest.main()
