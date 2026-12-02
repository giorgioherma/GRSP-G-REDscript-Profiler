# GRSP Cyberpunk 2.5 native port candidate

Developer-only branch `dev/cp25-native-port`; forked from the actual GCO v1.2.7 owner-native source `4df3d5847795ab42b5e6d01b1fc3bbade2000976`. No changes to GRSP main, native-instrumentation or GCO production pins.

## Changes

- Pin red4ext-rs 0.11.2 `1ea91e760c0626245449f21e184e9f860b943c48` (its SDK submodule is `5246e659d783e5834cc08a90e56c8932c9ed3449`). Prefer this first CP2.5-compatible release over the broader 0.12.0 dependency update. Migrate Plugin::on_init to on_load and all state callbacks to typed StateHandlerResult. Preserve running false/continue and strict F11 completion.
- Compiler asserts StackFrame 0xA8, Function 0xF0, existing 14-byte InvokeStatic/Virtual operands and opcode identities 36/37. SDK retains code at offset 0, function at offset 8, fullName at offset 8. This proves compiled shapes only; it is not native disassembly or live validation.
- Keep existing three VM hook targets and original measurement, attribution, aggregation, CSV writers and hot paths unchanged. Refuse capture on unresolved/null targets or incomplete hook registration. Use RED4ext's exported zero-returning `RED4ext_ResolveAddress` for startup lookups, not the SDK wrapper that terminates the game on a missing hash; precheck the name pool dependency before binding.
- Startup gate checks exact executable file version 3.0.88.46235 per upstream SDK and requires explicit local opt-in. No unapproved execution on 2.31 or other builds.
- **Private metadata static proof (exact supplied PE):** the 2.31 donor layout is incorrect. FunctionInfo size 0x150, bound function +0x40, source definition +0x140, source line u32 +0x148. SourceFileInfo size 0x70 and CString path +0x50. Corrected the layouts and verify both private vtables before attribution; skip unsuccessful/unknown definitions. No additional VM hook. The bind hash and three-argument bool ABI are confirmed statically. The opcode table address and original InvokeStatic/InvokeVirtual registrations are confirmed statically (see below); live entries and execution remain unverified. Redirected definitions and in-game reload need separate validation.
- Exact executable hash admission (startup only, after opt-in), and three ASLR-relative resolver targets must match the supplied map. No game executable, address-map contents, or third-party assets are committed. A successful CI is not runtime compatibility.

## Static binary evidence — supplied x64.zip

- Cyberpunk2077.exe: 66,704,848 bytes, SHA-256 `d36e74c47592e9c656ae250078cb40b2be63c782af5bfbeff2280d43e653fab4`. PE file version 3.0.88.46235, timestamp 0x6ad55daf, matching the map.
- cyberpunk2077_addresses.json SHA-256 `eab304f38074145ab5ef53e2aa741576ba00674138761fafff23252005948fd4`. 1,118,540 entries; all three relevant hashes occur exactly once. Image base 0x140000000. Bind 777921665 -> .text RVA 0x6bc254; opcode table 961751128 -> .data RVA 0x3b3bd30; CNamePool_Get 1759447004 -> .text RVA 0x4f292c. Opcode table is zero-fill at disk; its initialization code establishes the expected original handlers below. Live entries require a runtime test.
- Binder caller RVA 0x6ba7b6 invokes target with RCX/RDX/R8, tests AL. Binder RVA 0x6bc403 reads [R14+0x40]; 0x6bc920 stores the bound native function there. 0x6bc924 onward operates on it. Error strings identify native function creation and parameter/local binding. Function-definition vtable RVA 0x358b808 returns type 5 at slot +0x10; deleting destructor RVA 0x246bf00 frees 0x150.
- Native function definition serializer RVA 0x264bae3 reads [RSI+0x140] and serializes the definition reference, then reads a dword [RSI+0x148] at 0x264baf2. The named CScriptDataBinder::LoadOpcodes path RVA 0x6b9ef4 reads source definition +0x140, source index [RAX+0x44], and uses the low 16 bits of source line +0x148 for runtime code metadata. The upstream compiler definition format independently confirms file reference + u32 line.
- Source-file definition vtable RVA 0x3077170 returns type 9; serializer RVA 0x264b842 reads three dwords +0x44,+0x48,+0x40 then passes +0x50 to string serialization at 0x264b899. Deserializer RVA 0xd93ced also passes +0x50 to the string reader. Destructor RVA 0xa7b700 destroys the string and frees size 0x70 at 0xa7b726. Upstream SourceFile format confirms index, path hash, CRC, then string. These independent paths establish the layout, not merely a guessed size delta.
- Function binder may choose a replacement definition through +0xf0. Do not follow that private redirect pointer speculatively; current candidate reads only recognized successfully bound definitions. Explicitly test attribution coverage, original gameplay, and reload separately.

## Additional static proof: opcode registration and operand ABI

The same exact SHA-pinned executable establishes both existing GRSP opcode targets without guessing their addresses from the SDK:

| Evidence | Game RVA |
|---|---|
| Opcode registration routine (writes RDX to table[CL]) | 0xAE13FC |
| InvokeStatic registration (CL = 0x24) | 0xAE1020 |
| InvokeStatic original handler | 0x278B18 |
| InvokeVirtual registration (CL = 0x25) | 0xAE102E |
| InvokeVirtual original handler | 0x1B8CBC |

- Registration routine reads unsigned CL, loads table base RVA 0x3B3BD30, and writes the handler pointer into the corresponding 8-byte slot. Both registrations use that same routine.
- Static handler at 0x278B38 reads the code pointer from [RDX+0], obtains a 16-bit skip at operand +0, reads the 64-bit target at +4 (0x278B65), and reads flags at +12 (0x278B6C). It advances the code pointer by 14 bytes before dispatching the actual call. Virtual handler at 0x1B8CD2 does the same, using the 64-bit method name at +4 (0x1B8D09), line at +2 (0x1B8D02) and flags at +12 (0x1B8D17). The operand shapes match existing packed Rust types.
- Both handlers preserve incoming context (RCX), frame (RDX), output (R8), auxiliary (R9). The calling sites at 0x188470–0x188482 and 0x20657C4–0x20657D1 read the opcode byte and increment frame.code by one before calling the table entry with those four registers. This supports the existing GRSP instr_at(-OPCODE_SIZE) convention and handler ABI.
- This is proof of the **original engine registration**, not proof of the live table after other plugins have loaded. Do not add a new per-call guard, hook, or reject another plugin's otherwise legitimate detour just because the disk handler address differs. First test actual attachment and capture behavior. The current native build commit remains unchanged.

## Explicit CI requests (CP2.5 branch only)

Change `CI-CP25.txt` only when intentionally requesting CI. Line 1 is `test` or `build`; line 2 is a unique request ID. Ordinary source, workflow, and documentation pushes do not trigger this workflow. `test` runs Python source/capture integrity contracts on Linux, without Rust compilation or an artifact. `build` runs those checks first, then one Windows 2022 job resolves dependencies once, executes both Rust test/check variants, and builds and packages the strict-F11 DLL. Existing PE/provenance checks are unchanged. No cancellation of a running job on a new request. No release or production-branch changes.

Offline capture check: `python tools/validate_cp25_capture.py path/to/raw-capture.zip` (or its extracted capture folder). The strict smoke gate checks F11 markers, capture IDs, hook statuses, shard merge, positive static and virtual invokes, source-map identity, and independently exported call counts and exclusive time totals. `--allow-empty` explicitly labels a zero-call capture EMPTY_DIAGNOSTIC. Synthetic regression cases exercise rejection paths; this is not a game/VM emulator, overhead benchmark, or ground-truth callback-entry test. No raw user capture is committed.

Verification: [CI #4](https://github.com/giorgioherma/GRSP-G-REDscript-Profiler/actions/runs/46794100943) passed all 23 Python contracts in 0.011 seconds; Windows job skipped as requested by test mode. Exact committed validator blob `b5574cbd5a67fa309d0682369ae7fea2d42a65a3` was independently run locally against both user-supplied raw captures: positive 291 calls (248 static, 43 virtual), 7,247 frames and 0.553600 ms exclusive work passed; first 0-call capture correctly refused by default (exit 1) and accepted solely as EMPTY_DIAGNOSTIC with --allow-empty. No raw capture published. Full revised build-mode execution not yet verified; existing CI #3 DLL remains the live-tested candidate. This documentation-only commit leaves CI-CP25.txt unchanged.

## Build and evidence

Dedicated owner CI `.github/workflows/cp25-native-port.yml` runs existing Python/Rust contracts plus port-specific source/shape checks, then creates the strict-F11 DLL with SHA-256, Cargo.lock and provenance. Distinct artifact name GRSP-CP25-EXPERIMENTAL-<commit>. No production promotion. CI #2 source contracts passed but dependency binding generation failed before compiling GRSP: Windows latest MSVC 14.52 headers require Clang 22, runner LLVM was 20. Both jobs now pin Windows 2022 to avoid that toolchain mismatch; CI #3 (46671245330; native source commit 78b7a041022189079acc75c30f4cb0d09606e5a2) passed all source-contract checks, Rust unit tests, cargo check and strict-F11 feature compile/tests. Release DLL job passed; CI #3 GREEN 2/2. See runtime evidence below.

Sources:
- https://github.com/jac3km4/red4ext-rs/commit/39865da530c04e801f5e39dad52b90e68820081a
- https://github.com/jac3km4/red4ext-rs/tree/1ea91e760c0626245449f21e184e9f860b943c48
- https://github.com/wopss/RED4ext.SDK/tree/5246e659d783e5834cc08a90e56c8932c9ed3449
- https://github.com/jac3km4/redscript/pull/202
- https://github.com/wopss/RED4ext/blob/v1.31.0/src/dll/Addresses.cpp
- https://github.com/wopss/RED4ext.SDK/blob/5246e659d783e5834cc08a90e56c8932c9ed3449/include/RED4ext/Relocation-inl.hpp

## Next gate: controlled game proof

Use a separate 2.5 game installation and RED4ext 1.31.0. Do not install on the 2.31 reference. Static inspection of the supplied CP2.5 executable/metadata established the binding signature and private layouts above. Before opt-in, require successful owner CI; verify actual runtime attachment, names and probe counts. Use a disposable save and backed-up installation. No in-game mod reload in the first test.

After successful CI, for controlled runtime verification only, the developer may install the candidate DLL (no competing GRSP), create a text file at `red4ext/plugins/G-REDscript-Profiler/CP25-EXPERIMENTAL-ALLOW.txt` containing exactly `I_ACCEPT_UNVERIFIED_CP25_ABI`, then launch. The marker is intentionally not shipped. Without it, startup refuses all hooks. Remove marker and DLL for rollback. This is not a public installation workflow.

Check RED4ext log: bind-function, running-frame listener and both invoke hooks must be OK. For the existing OPTIONAL_PROBE scripts, install all three as a set (B calls A) and verify compilation against 0.5.32. B and C run on PlayerPuppet.OnGameAttached, so load a disposable save **after** starting F11 if using these probes, rather than expecting attachment edges from a capture that began after the player was attached. Resume gameplay and exercise several mod actions before stopping F11. Capture the full native RESULTS folder and RED4ext/profiler logs after exit.

Review the new raw Capture_* folder, not an earlier result:
- GCO-F11-Complete.flag contains F11_STOP; GRSP_Markers.csv has START, STOP_REQUEST and quiescence. Summary duration positive, observed calls and frames positive, frame_quality GOOD, shard_merge_ok true. Review unresolved static and dropped-event counts.
- Developer/RSP_FunctionMap.csv contains correct nonzero source lines, paths, function names and owner mapping for probe A/B/C and actual installed REDscript mods. RSP_CallSites.csv must contain attributed positive static and virtual edges overall. B's wrapper should call A and its own marker; C's wrapper should call its own marker. A's field-write-only body need not have outgoing call edges. These probes are not deterministic evidence of the total callback entry count or proof of the precise number of attachments.
- Verify original function outcomes, no duplicate execution, strict F11 completion, stop/drain and clean exit. A separate repeat capture may be used for development lifecycle verification; it is not a second capture requirement for GCO end users. Compare with official uninstrumented control. If a probe, layout, attribution or lifecycle check fails, stop and retain stock behavior. Do not use partial/untrusted evidence for GCO optimization. The exact game executable/address map were supplied separately and inspected; the original compiled script bundle and live game execution remain unavailable here.

After live proof: review version-specific owner manager/payload packaging, GCO integration and exact pins independently. Do not migrate the optimizer or semantic rules in this repository.

## 2026-12-02 — first positive Cyberpunk 2.5 runtime capture

- [CI #3](https://github.com/giorgioherma/GRSP-G-REDscript-Profiler/actions/runs/46671245330) GREEN 2/2; native source `78b7a041022189079acc75c30f4cb0d09606e5a2`, [artifact 15502940319](https://github.com/giorgioherma/GRSP-G-REDscript-Profiler/actions/runs/46671245330/artifacts/15502940319). User supplied `Capture_0001_UNLABELED_1796177007418.zip` after installing the test candidate. Archive does not independently attest the loaded DLL hash.
- 85.959023 s, 7,247 frame rows, 7,246 frame callbacks, GOOD frame quality, 12/12 shards merged, COMPLETE, F11_STOP flag, START/STOP_REQUEST/QUIESCENT markers and successful CSV dump. No dropped spikes/hot-path rows. All four hook/listener statuses OK.
- 291 outgoing invoke edges across 14 callsites and three mapped functions of `arasaka_smart_knife/ask_collision.reds`; 248 static (8 named targets, zero unresolved static calls), 43 virtual (named operands; runtime receiver unresolved by design), 56 roots and 235 descendants. Function-map IDs match callsite source IDs; callsite and frame aggregates independently sum to 291 calls and 0.553600 ms exclusive measured work. This is native instrumentation evidence, not proof of exact method-entry counts or all mod execution.
- Source metadata: MeleeProjectile::AskRepeatedHit line 16 (192 outgoing edges), BaseProjectile::wrapper$209160 line 35 (49), ThrowingMeleeCollisionEvaluator::wrapper$209162 line 44 (50); callsite lines and static/virtual targets are populated. Both native invoke paths and attribution are demonstrated in a real capture. No user paths/raw capture published.
- Remaining gates: broader mod stack, independent ground-truth probe counts, repeat capture/strict lifecycle and GCO 2.5 integration. Do not equate this narrow live proof with complete compatibility, redirected-definition coverage or performance improvement. No production changes or CI requested.


## 2026-12-02 — integrated manager ownership (no new native build)

GCO's CP2.5 branch is the authoritative integration assignment. The next user capture must use the integrated package, not manually installed DLLs. The isolated CP2.5 manager now creates the exact native admission marker in its already journaled, previously empty managed data scope, using CreateNew (no overwrite). Managed status refuses missing/changed marker; existing owner restore clears the managed directory including the marker. Native code, binary provenance and exact executable checks remain unchanged. No public release or stable branch change. Managed compile and actual integrated install/restore/MO2 fixture contracts remain required before shipping. This commit deliberately leaves the text CI trigger unchanged; no Rust rebuild. Owner source and native artifact provenance are separate pins.
