import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from engine import Engine, Problem, volume_bytes, parts_for
from languages import LANGUAGES, KEYS

class StudioTests(unittest.TestCase):
    def test_language_keys(self):
        self.assertGreaterEqual(len(LANGUAGES), 30)
        for name, labels in LANGUAGES.items():
            self.assertEqual(set(labels), set(KEYS), name)
            self.assertTrue(all(labels.values()), name)

    def test_volume_bytes(self):
        self.assertEqual(volume_bytes("45"), 45_000_000_000)
        self.assertEqual(volume_bytes("44.5"), 44_500_000_000)
        self.assertEqual(volume_bytes("44,5"), 44_500_000_000)
        for text in ("0", "-2", "", "NaN", "Infinity", "garbage", "0.00000000001"):
            with self.assertRaises(Problem):
                volume_bytes(text)

    def test_progress_parser_and_exit(self):
        events=[]
        engine=Engine(lambda a,b:events.append((a,b)))
        engine.run([sys.executable,"-c","print('12% 1 + file', flush=True); print('Everything is Ok')"],"testing")
        self.assertIn(("progress",12),events)
        self.assertIn(("log","Everything is Ok"),events)
        self.assertIn(("log","7-Zip exit code: 0"),events)
        self.assertIsNone(engine.pid())
        with self.assertRaises(Problem):
            engine.run([sys.executable,"-c","print('CRC Failed'); raise SystemExit(2)"],"testing")
        self.assertIn(("log","CRC Failed"),events)
        self.assertIsNone(engine.pid())

    def test_split_command_and_auto_test(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); source=root/"Test [1].pkg"; source.write_bytes(b"1234")
            out=root/"out";out.mkdir()
            engine=Engine(lambda *_:None)
            cmds=[]
            def fake_run(cmd, phase, cwd=None):
                cmds.append((cmd,phase,cwd))
                if phase=="splitting":
                    (out/(source.name+".7z.001")).write_bytes(b"fake")
            with patch.object(engine,"run",side_effect=fake_run):
                result=engine.split("7z",str(source),str(out),45_000_000_000,True)
                self.assertEqual(result.name,source.name+".7z.001")
                self.assertIn("-v45000000000b",cmds[0][0])
                self.assertIn("-mx=0",cmds[0][0])
                self.assertIn("-spd",cmds[0][0])
                self.assertEqual(cmds[0][0][-1],"." + os.sep + source.name)
                self.assertEqual(cmds[1][1],"testing")
                self.assertEqual(cmds[1][0][1],"t")
                with self.assertRaises(Problem) as e:
                    engine.split("7z",str(source),str(out),1,False)
                self.assertEqual(e.exception.key,"existing")
            self.assertEqual(source.read_bytes(),b"1234")

    def test_source_folder_output_inside_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/"out").mkdir()
            with self.assertRaises(Problem):
                Engine(lambda *_:None).split("7z",str(p),str(p/"out"),123,True)

    def test_missing_part(self):
        with tempfile.TemporaryDirectory() as d:
            a=Path(d)/"X.7z.001";a.touch();(Path(d)/"X.7z.003").touch()
            self.assertEqual(len(parts_for(Path(d)/"X.7z")),2)
            with self.assertRaises(Problem) as e:
                Engine(lambda *_:None).verify("7z",a)
            self.assertIn("002",e.exception.detail)

    def test_canceled(self):
        e=Engine(lambda *_:None);e.stop()
        with self.assertRaises(Problem) as error:
            e.run([sys.executable,"-c","raise Exception('should not start')"],"testing")
        self.assertEqual(error.exception.key,"canceled")

if __name__=="__main__":
    unittest.main()
