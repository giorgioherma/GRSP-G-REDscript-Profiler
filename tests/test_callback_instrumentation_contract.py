"""Source-level regression guard for GRSP's independent callback evidence writer.

Rust unit tests in src/callback_pressure.rs test classification and burst
statistics on real compiled code; this test protects integration boundaries.
"""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent

class CallbackInstrumentationContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.native = (ROOT / "src" / "lib.rs").read_text(encoding="utf-8")
        cls.callback = (ROOT / "src" / "callback_pressure.rs").read_text(encoding="utf-8")
        cls.workflow = (ROOT / ".github" / "workflows" / "native-instrumentation.yml").read_text(encoding="utf-8")

    def test_callback_csv_written_by_native_after_stop(self):
        body = self.native.split("fn dump_results()", 1)[1].split("#[derive", 1)[0]
        self.assertIn('callback_pressure::export(&developer_dir)?', body)
        self.assertGreater(body.index('callback_pressure::export(&developer_dir)?'),
                           body.index('dump_work_map_csv(&developer_dir.join("RSP_WorkMap.csv"))?'))
        self.assertIn('mod callback_pressure;', self.native)
        self.assertIn('not(feature = "gco_explicit_f11")', self.native)
        self.assertIn('if dump_ok && play_stop_signal', self.native)
        self.assertIn('GCO-F11-Complete.flag', self.native)
        self.assertIn('RSP_CallbackPressure.csv', self.callback)
        self.assertIn('RSP_CallbackTargets.csv', self.callback)
        self.assertIn('RSP_CallbackReuse.csv', self.callback)
        self.assertIn('export_shared_reads(developer_dir, &funcs, &targets, &callsites)', self.callback)
        self.assertIn('MAX_FRAME_KEYS_PER_TARGET: usize = 65_536', self.callback)
        self.assertIn('for (key, _, _) in selected', self.callback)
        self.assertIn('let mut frames: HashMap<u64, ReadFrame> = HashMap::new()', self.callback)
        self.assertIn('accumulate_read_frame(&mut frames, &mut dropped_frames', self.callback)
        self.assertIn('frame_budget_is_independent_per_target_and_repeat_calls_are_preserved', self.callback)
        self.assertNotIn('MAX_FRAME_KEYS: usize = 200_000', self.callback)
        self.assertIn('MAX_GROUPS: usize = 128', self.callback)
        self.assertIn('callback_entries_proven,cache_safe_proven', self.callback)
        self.assertIn('TRUNCATED_NOT_ZERO_WORK', self.callback)
        self.assertIn('repeated_reads_are_frame_overlaps_not_proven_redundant_calls', self.callback)
        self.assertIn("'RSP_CallbackReuse.csv'", self.workflow)
        # Native callback entry hooks and source rewrites are explicitly out of scope.
        self.assertNotIn('attach_hook(', self.callback)
        self.assertNotIn('hooks! {', self.callback)

    def test_no_new_hooks_or_false_callback_entry_claims(self):
        self.assertNotIn('hooks!', self.callback)
        self.assertNotIn('attach_hook(', self.callback)
        self.assertIn('OUTGOING_EDGES_OBSERVED_CALLBACK_ENTRIES_UNKNOWN', self.callback)
        self.assertIn('NO_OUTGOING_EDGES_OBSERVED_CALLBACK_ENTRIES_UNKNOWN', self.callback)
        self.assertIn('UNRESOLVED_TARGET_NO_CAUSAL_ATTRIBUTION', self.callback)
        self.assertIn('callback_frame_distribution', self.callback.replace('fn frame_pressure', 'callback_frame_distribution'))

    def test_hot_path_and_spike_retention_does_not_stop_at_event_count_caps(self):
        # Both event vectors must retain every admitted sparse event; keep
        # the historical dropped-count output fields for schema compatibility.
        self.assertNotIn("const MAX_SPIKE_EVENTS", self.native)
        self.assertNotIn("const MAX_HOT_PATH_EVENTS", self.native)
        body = self.native.split("if let Some((spike, hot_path)) = sparse_event {", 1)[1].split("\n    }\n}", 1)[0]
        self.assertIn("spikes.push(spike);", body)
        self.assertIn("paths.push(hot_path);", body)
        self.assertNotIn("spikes.len() <", body)
        self.assertNotIn("paths.len() <", body)
        self.assertNotIn("SPIKES_DROPPED.fetch_add", body)
        self.assertNotIn("HOT_PATHS_DROPPED.fetch_add", body)
        self.assertIn("SPIKES_DROPPED.store(0, Ordering::Relaxed)", self.native)
        self.assertIn("HOT_PATHS_DROPPED.store(0, Ordering::Relaxed)", self.native)
        self.assertIn("let mut spikes = SPIKES.read().clone();", self.native)
        self.assertIn("let mut paths = HOT_PATHS.read().clone();", self.native)

    def test_native_package_requires_independent_owner_ci(self):
        self.assertIn('workflow_dispatch:', self.workflow)
        self.assertIn("if: github.ref == 'refs/heads/dev/native-instrumentation'", self.workflow)
        self.assertIn("needs: source-contracts", self.workflow)
        self.assertIn("cargo test --lib --locked", self.workflow)
        self.assertIn("cargo build --release --locked", self.workflow)
        self.assertIn("SHA256.txt", self.workflow)
        self.assertIn("--features gco_explicit_f11", self.workflow)
        self.assertIn("strictF11StopOnly=$true", self.workflow)
        self.assertIn("provenance.json", self.workflow)
        self.assertIn("GRSP-native-callback-instrumentation-", self.workflow)
        self.assertNotIn('GCO_', self.workflow)

if __name__ == "__main__":
    unittest.main()
