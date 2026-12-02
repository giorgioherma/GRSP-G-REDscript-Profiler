import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class CP25PortContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = (ROOT / "src/lib.rs").read_text(encoding="utf-8")
        cls.guard = (ROOT / "src/cp25_compat.rs").read_text(encoding="utf-8")
        cls.cargo = (ROOT / "Cargo.toml").read_text(encoding="utf-8")
        cls.ci = (ROOT / ".github/workflows/cp25-native-port.yml").read_text(encoding="utf-8")

    def test_exact_pins_and_typed_callbacks(self):
        self.assertIn("1ea91e760c0626245449f21e184e9f860b943c48", self.cargo)
        self.assertIn("fn on_load(env: &SdkEnv)", self.src)
        self.assertIn("with_on_update(on_running_update_compat)", self.src)
        self.assertIn("StateHandlerResult::Running", self.src)
        self.assertNotIn("let frame_cb:", self.src)
        self.assertIn("mem::size_of::<StackFrame>(), 0xA8", self.src)
        self.assertIn("mem::size_of::<Function>(), 0xF0", self.src)

    def test_startup_gates_precede_hook_resolution(self):
        start = self.src.index("fn on_load(env: &SdkEnv)")
        end = self.src.index("unsafe extern \"C\" fn on_app_init", start)
        load = self.src[start:end]
        self.assertLess(load.index("cp25_compat::admit()"), load.index("cp25_compat::try_resolve(BIND_FUNCTION_HASH)"))
        self.assertLess(load.index("bind_function_addr == 0"), load.index("env.attach_hook("))
        self.assertIn("FILE_VERSION_LS: u32 = (88 << 16) | 46235", self.guard)
        self.assertIn("I_ACCEPT_UNVERIFIED_CP25_ABI", self.guard)
        self.assertIn("RED4ext_ResolveAddress", self.guard)
        self.assertNotIn("addr_hashes::resolve(", self.src)
        self.assertLess(load.index("try_resolve(addr_hashes::CNamePool_Get)"), load.index("env.attach_hook("))
        self.assertLess(load.index("try_resolve(addr_hashes::OpcodeHandlers)"), load.index("env.attach_hook("))
        init = self.src[end:self.src.index("fn on_running_update_compat", end)]
        self.assertLess(init.index("handlers.is_null()"), init.index("*handlers.add("))
        self.assertLess(init.index("if !static_ok || !virtual_ok"), init.index("start_control_thread()"))
        self.assertEqual(self.src.count("env.attach_hook("), 3)

    def test_private_layout_from_exact_game_image(self):
        for token in ("mem::size_of::<FunctionInfo>(), 0x150",
                      "mem::offset_of!(FunctionInfo, func), 0x40",
                      "mem::offset_of!(FunctionInfo, source_info), 0x140",
                      "mem::offset_of!(FunctionInfo, source_line), 0x148",
                      "mem::size_of::<SourceFileInfo>(), 0x70",
                      "mem::offset_of!(SourceFileInfo, path), 0x50",
                      "matches_function_definition(info.vft as usize)",
                      "matches_source_definition(source.vft as usize)"):
            self.assertIn(token, self.src)
        for token in ("d36e74c47592e9c656ae250078cb40b2be63c782af5bfbeff2280d43e653fab4", "verify_game_hash(&exe)?",
                      "Some(0x6bc254)", "Some(0x3b3bd30)", "Some(0x4f292c)",
                      "FUNCTION_DEFINITION_VFT_RVA: usize = 0x358b808",
                      "SOURCE_DEFINITION_VFT_RVA: usize = 0x3077170"):
            self.assertIn(token, self.guard)
        self.assertIn("windows-2022", self.ci)
        self.assertNotIn("windows-latest", self.ci)

    def test_explicit_ci_request_only(self):
        trigger = self.ci.split("on:\n", 1)[1].split("\npermissions:", 1)[0]
        self.assertIn("branches: [ 'dev/cp25-native-port' ]", trigger)
        self.assertEqual([x.strip() for x in trigger.splitlines() if x.strip().startswith("- ")],
                         ["- 'CI-CP25.txt'"])
        self.assertNotIn("workflow_dispatch:", trigger)
        self.assertIn("needs.source-contracts.outputs.mode == 'build'", self.ci)
        self.assertIn("runs-on: ubuntu-latest", self.ci)
        self.assertEqual(self.ci.count("cargo generate-lockfile"), 1)
        self.assertIn("cancel-in-progress: false", self.ci)

    def test_cp25_manager_owns_admission_marker(self):
        manager = (ROOT / "manager/ManagerServices.cs").read_text(encoding="utf-8")
        self.assertIn('Cp25AdmissionFileName = "CP25-EXPERIMENTAL-ALLOW.txt"', manager)
        self.assertIn('Cp25AdmissionText = "I_ACCEPT_UNVERIFIED_CP25_ABI"', manager)
        install = manager.split("public static InstallResult Install(string gameRoot)", 1)[1].split("public static InstallResult InstallOrUpdate", 1)[0]
        self.assertLess(install.index("DirectoryHasEntries(dataDir)"), install.index("SaveState(statePath, state)"))
        self.assertLess(install.index("SaveState(statePath, state)"), install.index("new FileStream(Cp25AdmissionPath(gameRoot)"))
        self.assertIn("FileMode.CreateNew", install)
        self.assertIn("HasCp25Admission(gameRoot)", install)
        self.assertIn('status.State = "MANAGED_ADMISSION_MISSING"', manager)
        restore = manager.split("public static string Restore(string gameRoot)", 1)[1]
        self.assertIn("DeleteDirectoryContentsForce(managedDataDir)", restore)
        self.assertIn('I_ACCEPT_UNVERIFIED_CP25_ABI', self.guard)

    def test_isolated_ci_and_honest_provenance(self):
        self.assertIn("dev/cp25-native-port", self.ci)
        self.assertIn("GRSP-CP25-EXPERIMENTAL-", self.ci)
        self.assertIn("runtimeValidated=$false", self.ci)
        self.assertIn("privateBindLayoutVerified=$false", self.ci)
        self.assertIn("--features gco_explicit_f11", self.ci)

if __name__ == "__main__":
    unittest.main()
