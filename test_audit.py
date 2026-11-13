"""Exercise the CLI with a tiny synthetic SQLite ROS bag."""
import csv
from pathlib import Path
import sqlite3
import struct
import subprocess
import sys
import tempfile
import unittest


class AuditTest(unittest.TestCase):
    def test_alignment_and_stale_frame(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'bag').mkdir()
            base = 1_000_000_000
            header = bytes.fromhex('00010000') + struct.pack('<iiI', 0, 0, 1) + b'\0'
            command = header + bytes(3) + struct.pack('<fff', 0.25, 0, 0.5)
            odom = header + bytes(3) + struct.pack('<I', 1) + b'\0' + bytes(3)
            odom += bytes(43 * 8) + struct.pack('<d', -0.4)
            with sqlite3.connect(root / 'bag/bag_0.db3') as db:
                db.executescript("""
                    CREATE TABLE topics(id INTEGER, name TEXT);
                    CREATE TABLE messages(topic_id INTEGER, timestamp INTEGER, data BLOB);
                    INSERT INTO topics VALUES(1, '/ackermann_cmd'), (2, '/odom');
                """)
                db.executemany('INSERT INTO messages VALUES(?,?,?)', [
                    (1, base - 10_000_000, command), (1, base, command),
                    (2, base - 5_000_000, odom),
                ])
            (root / 'frames.csv').write_text('frame,pts_90khz,wall_time\n0,0,1.0\n1,90000,2.0\n')
            output = root / 'aligned.csv'
            subprocess.run([sys.executable, str(Path(__file__).with_name('audit_run.py')),
                            str(root), '--output', str(output)], check=True, capture_output=True)
            with output.open() as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual([row['frame'] for row in rows], ['0'])
            self.assertEqual(float(rows[0]['target_steering_rad']), 0.25)
            self.assertEqual(float(rows[0]['measured_speed_mps']), 0.4)
