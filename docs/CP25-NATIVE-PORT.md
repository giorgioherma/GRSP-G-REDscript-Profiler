# GRSP Cyberpunk 2.5 native port candidate

Developer-only branch `dev/cp25-native-port`; forked from the actual GCO v1.2.7 owner-native source `4df3d5847795ab42b5e6d01b1fc3bbade2000976`. No changes to GRSP main, native-instrumentation or GCO production pins.

## Changes

- Pin red4ext-rs 0.11.2 `1ea91e760c0626245449f21e184e9f860b943c48` (its SDK submodule is `5246e659d783e5834cc08a90e56c8932c9ed3449`). Prefer this first CP2.5-compatible release over the broader 0.12.0 dependency update. Migrate Plugin::on_init to on_load and all state callbacks to typed StateHandlerResult. Preserve running false/continue and strict F11 completion.
- Compiler asserts StackFrame 0xA8, Function 0xF0, existing 14-byte InvokeStatic/Virtual operands and opcode identities 36/37. SDK retains code at offset 0, function at offset 8, fullName at offset 8. This proves compiled shapes only; it is not native disassembly or live validation.
- Keep existing three VM hook targets and original measurement, attribution, aggregation, CSV writers and hot paths unchanged. Refuse capture on unresolved/null targets or incomplete hook registration. Use RED4ext's exported zero-returning `RED4ext_ResolveAddress` for startup lookups, not the SDK wrapper that terminates the game on a missing hash; precheck the name pool dependency before binding.
- Startup gate checks exact executable file version 3.0.88.46235 per upstream SDK and requires explicit local opt-in. No unapproved execution on 2.31 or other builds.
- **Unverified blocker:** custom FunctionInfo/SourceFileInfo donor sizes and offsets are retained; they are not established by the public SDK. Binding hash 777921665, signature, private metadata, opcode table and VM call semantics must be checked against the actual 2.5 executable before enabling the candidate. A nonzero address is not proof. Extra 2.5 call-map/redirect state and in-game mod reload require separate validation. A successful CI is not runtime compatibility.

## Build and evidence

Dedicated owner CI `.github/workflows/cp25-native-port.yml` runs existing Python/Rust contracts plus port-specific source/shape checks, then creates the strict-F11 DLL with SHA-256, Cargo.lock and provenance. Distinct artifact name GRSP-CP25-EXPERIMENTAL-<commit>. No production promotion. At initial commit: build/game not validated.

Sources:
- https://github.com/jac3km4/red4ext-rs/commit/39865da530c04e801f5e39dad52b90e68820081a
- https://github.com/jac3km4/red4ext-rs/tree/1ea91e760c0626245449f21e184e9f860b943c48
- https://github.com/wopss/RED4ext.SDK/tree/5246e659d783e5834cc08a90e56c8932c9ed3449
- https://github.com/jac3km4/redscript/pull/202
- https://github.com/wopss/RED4ext/blob/v1.31.0/src/dll/Addresses.cpp
- https://github.com/wopss/RED4ext.SDK/blob/5246e659d783e5834cc08a90e56c8932c9ed3449/include/RED4ext/Relocation-inl.hpp

## Next gate: controlled game proof

Use a separate 2.5 game installation and RED4ext 1.31.0. Do not install on the 2.31 reference. Before any opt-in, inspect the actual CP2.5 executable/metadata and compare hook signatures/offsets to the donor. Use a disposable save and backed-up installation. No in-game mod reload in the first test.

Only after the private metadata/VM boundary has been verified, the developer may install the candidate DLL (no competing GRSP), create a text file at `red4ext/plugins/G-REDscript-Profiler/CP25-EXPERIMENTAL-ALLOW.txt` containing exactly `I_ACCEPT_UNVERIFIED_CP25_ABI`, then launch. The marker is intentionally not shipped. Without it, startup refuses all hooks. Remove marker and DLL for rollback. This is not a public installation workflow.

Check RED4ext log: bind-function, running-frame listener and both invoke hooks must be OK. Run the existing OPTIONAL_PROBE scripts (verify they compile against 0.5.32); verify original function outcomes, positive attributed static/virtual counts, source paths and line numbers, frame quality, no duplicate execution, F11 start/stop and complete flag, repeat capture, stop/drain, then clean exit. Compare with official uninstrumented control. If a probe, layout, attribution or lifecycle check fails, stop and retain stock behavior. Do not use partial/untrusted evidence for GCO optimization. A complete actual 2.5 game executable and original script bundle were not in the supplied framework archive.

After live proof: review version-specific owner manager/payload packaging, GCO integration and exact pins independently. Do not migrate the optimizer or semantic rules in this repository.
