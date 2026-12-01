# GRSP Cyberpunk 2.5 native port candidate

Developer-only branch `dev/cp25-native-port`; forked from the actual GCO v1.2.7 owner-native source `4df3d5847795ab42b5e6d01b1fc3bbade2000976`. No changes to GRSP main, native-instrumentation or GCO production pins.

## Changes

- Pin red4ext-rs 0.11.2 `1ea91e760c0626245449f21e184e9f860b943c48` (its SDK submodule is `5246e659d783e5834cc08a90e56c8932c9ed3449`). Prefer this first CP2.5-compatible release over the broader 0.12.0 dependency update. Migrate Plugin::on_init to on_load and all state callbacks to typed StateHandlerResult. Preserve running false/continue and strict F11 completion.
- Compiler asserts StackFrame 0xA8, Function 0xF0, existing 14-byte InvokeStatic/Virtual operands and opcode identities 36/37. SDK retains code at offset 0, function at offset 8, fullName at offset 8. This proves compiled shapes only; it is not native disassembly or live validation.
- Keep existing three VM hook targets and original measurement, attribution, aggregation, CSV writers and hot paths unchanged. Refuse capture on unresolved/null targets or incomplete hook registration. Use RED4ext's exported zero-returning `RED4ext_ResolveAddress` for startup lookups, not the SDK wrapper that terminates the game on a missing hash; precheck the name pool dependency before binding.
- Startup gate checks exact executable file version 3.0.88.46235 per upstream SDK and requires explicit local opt-in. No unapproved execution on 2.31 or other builds.
- **Private metadata static proof (exact supplied PE):** the 2.31 donor layout is incorrect. FunctionInfo size 0x150, bound function +0x40, source definition +0x140, source line u32 +0x148. SourceFileInfo size 0x70 and CString path +0x50. Corrected the layouts and verify both private vtables before attribution; skip unsuccessful/unknown definitions. No additional VM hook. The bind hash and three-argument bool ABI are confirmed statically. The opcode table address is confirmed; table entries are runtime-initialized, so their live targets and execution remain unverified. Redirected definitions and in-game reload need separate validation.
- Exact executable hash admission (startup only, after opt-in), and three ASLR-relative resolver targets must match the supplied map. No game executable, address-map contents, or third-party assets are committed. A successful CI is not runtime compatibility.

## Static binary evidence — supplied x64.zip

- Cyberpunk2077.exe: 66,704,848 bytes, SHA-256 `d36e74c47592e9c656ae250078cb40b2be63c782af5bfbeff2280d43e653fab4`. PE file version 3.0.88.46235, timestamp 0x6ad55daf, matching the map.
- cyberpunk2077_addresses.json SHA-256 `eab304f38074145ab5ef53e2aa741576ba00674138761fafff23252005948fd4`. 1,118,540 entries; all three relevant hashes occur exactly once. Image base 0x140000000. Bind 777921665 -> .text RVA 0x6bc254; opcode table 961751128 -> .data RVA 0x3b3bd30; CNamePool_Get 1759447004 -> .text RVA 0x4f292c. Opcode table is zero-fill at disk; live entries require a runtime test.
- Binder caller RVA 0x6ba7b6 invokes target with RCX/RDX/R8, tests AL. Binder RVA 0x6bc403 reads [R14+0x40]; 0x6bc920 stores the bound native function there. 0x6bc924 onward operates on it. Error strings identify native function creation and parameter/local binding. Function-definition vtable RVA 0x358b808 returns type 5 at slot +0x10; deleting destructor RVA 0x246bf00 frees 0x150.
- Native function definition serializer RVA 0x264bae3 reads [RSI+0x140] and serializes the definition reference, then reads a dword [RSI+0x148] at 0x264baf2. The named CScriptDataBinder::LoadOpcodes path RVA 0x6b9ef4 reads source definition +0x140, source index [RAX+0x44], and uses the low 16 bits of source line +0x148 for runtime code metadata. The upstream compiler definition format independently confirms file reference + u32 line.
- Source-file definition vtable RVA 0x3077170 returns type 9; serializer RVA 0x264b842 reads three dwords +0x44,+0x48,+0x40 then passes +0x50 to string serialization at 0x264b899. Deserializer RVA 0xd93ced also passes +0x50 to the string reader. Destructor RVA 0xa7b700 destroys the string and frees size 0x70 at 0xa7b726. Upstream SourceFile format confirms index, path hash, CRC, then string. These independent paths establish the layout, not merely a guessed size delta.
- Function binder may choose a replacement definition through +0xf0. Do not follow that private redirect pointer speculatively; current candidate reads only recognized successfully bound definitions. Explicitly test attribution coverage, original gameplay, and reload separately.

## Build and evidence

Dedicated owner CI `.github/workflows/cp25-native-port.yml` runs existing Python/Rust contracts plus port-specific source/shape checks, then creates the strict-F11 DLL with SHA-256, Cargo.lock and provenance. Distinct artifact name GRSP-CP25-EXPERIMENTAL-<commit>. No production promotion. CI #2 source contracts passed but dependency binding generation failed before compiling GRSP: Windows latest MSVC 14.52 headers require Clang 22, runner LLVM was 20. Both jobs now pin Windows 2022 to avoid that toolchain mismatch; replacement build outcome pending. Game not validated.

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

Check RED4ext log: bind-function, running-frame listener and both invoke hooks must be OK. Run the existing OPTIONAL_PROBE scripts (verify they compile against 0.5.32); verify original function outcomes, positive attributed static/virtual counts, source paths and line numbers, frame quality, no duplicate execution, F11 start/stop and complete flag, repeat capture, stop/drain, then clean exit. Compare with official uninstrumented control. If a probe, layout, attribution or lifecycle check fails, stop and retain stock behavior. Do not use partial/untrusted evidence for GCO optimization. The exact game executable/address map were supplied separately and inspected; the original compiled script bundle and live game execution remain unavailable here.

After live proof: review version-specific owner manager/payload packaging, GCO integration and exact pins independently. Do not migrate the optimizer or semantic rules in this repository.
