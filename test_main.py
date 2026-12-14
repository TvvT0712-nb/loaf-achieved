import os, struct, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))

class TestEntry(unittest.TestCase):
    def test_writes_valid_png_1024_under_1mib(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "entry.png")
            env = dict(os.environ, ENTRY_OUTPUT=out)
            r = subprocess.run([sys.executable, "-P", "-s", os.path.join(HERE, "main.py")],
                               env=env, capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr)
            data = open(out, "rb").read()
            self.assertLessEqual(len(data), 1048576)
            self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
            w, h = struct.unpack(">II", data[16:24])
            self.assertEqual((w, h), (1024, 1024))

if __name__ == "__main__":
    unittest.main()
