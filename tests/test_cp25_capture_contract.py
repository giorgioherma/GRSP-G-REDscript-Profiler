"""Synthetic fixtures only: exercise the offline validator, not the game VM."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("validator", ROOT / "tools/validate_cp25_capture.py")
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)


def fixture():
    return {
        "GRSP_Summary.csv": "capture_id,observed_calls,duration_ms,start_unix_ms,stop_unix_ms,frame_quality,shard_merge_ok,frames,named_static_calls,unresolved_static_calls,total_exclusive_instrumented_ms,dropped_spikes,dropped_hot_paths\n1,3,1000,1,1001,GOOD,true,2,2,0,0.300000,0,0\n",
        "GCO-F11-Complete.flag": "F11_STOP\n",
        "GRSP_Markers.csv": "capture_id,event,qpc\n1,START,1\n1,STOP_REQUEST,10\n1,QUIESCENT,11\n",
        "GRSP_Status.txt": "\n".join(["Bind/source mapping hook: OK", "InvokeStatic hook: OK", "InvokeVirtual hook: OK", "Running-frame listener: OK", "Multithread shard merge: OK", "Last CSV dump: OK", "State: COMPLETE", "Capture ID: 1", "Last completed observed calls: 3", "Last completed callsite rows: 2", "Last completed frame rows: 2", "Observed Redscript hook threads: 2", "Merged thread shards: 2"]),
        "Developer/RSP_FunctionMap.csv": "stable_function_id,owner,source_path,function\nf1,probe,r6/scripts/probe/main.reds,Probe\n",
        "Developer/RSP_CallSites.csv": "capture_id,stable_function_id,stable_callsite_id,owner,source_path,source_function,call_kind,calls,exclusive_instrumented_ms\n1,f1,c1,probe,r6/scripts/probe/main.reds,Probe,static,2,0.200000\n1,f1,c2,probe,r6/scripts/probe/main.reds,Probe,virtual,1,0.100000\n",
        "GRSP_Frames.csv": "capture_id,frame_id,total_calls,exclusive_instrumented_ms\n1,0,2,0.200000\n1,1,1,0.100000\n",
        "GRSP_ByFunction.csv": "capture_id,stable_function_id,outgoing_calls,exclusive_instrumented_ms\n1,f1,3,0.300000\n",
        "GRSP_ByMod.csv": "capture_id,owner,calls,exclusive_instrumented_ms\n1,probe,3,0.300000\n",
    }


class CaptureContract(unittest.TestCase):
    def test_positive_capture(self):
        result = v.validate(fixture().__getitem__)
        self.assertEqual((result["calls"], result["static"], result["virtual"]), (3, 2, 1))
        self.assertEqual(result["result"], "POSITIVE_SMOKE")

    def test_zip_reader(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "capture.zip"
            with zipfile.ZipFile(path, "w") as archive:
                for name, value in fixture().items():
                    archive.writestr("Capture_0001/" + name, value)
            self.assertEqual(v.validate_path(path)["calls"], 3)

    def test_rejects_bad_flag(self):
        f = fixture()
        f["GCO-F11-Complete.flag"] = "SHUTDOWN"
        with self.assertRaisesRegex(ValueError, "F11"):
            v.validate(f.__getitem__)

    def test_rejects_mixed_capture(self):
        f = fixture()
        f["GRSP_Frames.csv"] = f["GRSP_Frames.csv"].replace("1,1,1", "2,1,1")
        with self.assertRaisesRegex(ValueError, "mixed capture"):
            v.validate(f.__getitem__)

    def test_rejects_bad_count(self):
        f = fixture()
        f["GRSP_Frames.csv"] = f["GRSP_Frames.csv"].replace("1,1,1", "1,1,2")
        with self.assertRaisesRegex(ValueError, "count disagreement"):
            v.validate(f.__getitem__)

    def test_rejects_bad_attribution(self):
        f = fixture()
        f["Developer/RSP_FunctionMap.csv"] = f["Developer/RSP_FunctionMap.csv"].replace(",Probe", ",Wrong")
        with self.assertRaisesRegex(ValueError, "attribution"):
            v.validate(f.__getitem__)

    def test_rejects_bad_exclusive_time(self):
        f = fixture()
        f["GRSP_ByMod.csv"] = f["GRSP_ByMod.csv"].replace("0.300000", "0.400000")
        with self.assertRaisesRegex(ValueError, "exclusive time"):
            v.validate(f.__getitem__)

    def test_rejects_incomplete_shards(self):
        f = fixture()
        f["GRSP_Status.txt"] = f["GRSP_Status.txt"].replace("Merged thread shards: 2", "Merged thread shards: 1")
        with self.assertRaisesRegex(ValueError, "shard count"):
            v.validate(f.__getitem__)

    def test_empty_is_not_positive_proof(self):
        f = fixture()
        f["GRSP_Summary.csv"] = f["GRSP_Summary.csv"].replace("1,3,1000", "1,0,1000").replace("true,2,2,0,0.300000", "true,2,0,0,0.000000")
        for key in ("Developer/RSP_CallSites.csv", "GRSP_ByFunction.csv", "GRSP_ByMod.csv"):
            f[key] = f[key].splitlines()[0] + "\n"
        f["GRSP_Frames.csv"] = "capture_id,frame_id,total_calls,exclusive_instrumented_ms\n1,0,0,0.000000\n1,1,0,0.000000\n"
        f["GRSP_Status.txt"] = f["GRSP_Status.txt"].replace("observed calls: 3", "observed calls: 0").replace("callsite rows: 2", "callsite rows: 0")
        with self.assertRaisesRegex(ValueError, "no measured mod calls"):
            v.validate(f.__getitem__)
        self.assertEqual(v.validate(f.__getitem__, allow_empty=True)["result"], "EMPTY_DIAGNOSTIC")


if __name__ == "__main__":
    unittest.main()
