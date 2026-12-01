//! CP2.5 developer-only startup admission. No VM hook or per-call work here.
use std::{env, ffi::c_void, fs, mem, os::windows::ffi::OsStrExt, path::Path, ptr};

// RED4ext.SDK 5246e659, Api/v1/Runtime.hpp: 2.50 = 3.0.88.46235.
// This exact file version is narrower than a generic "2.5 or later" gate.
const FILE_VERSION_MS: u32 = 3 << 16;
const FILE_VERSION_LS: u32 = (88 << 16) | 46235;
const FIXED_INFO_SIGNATURE: u32 = 0xFEEF04BD;
const MARKER: &str = "CP25-EXPERIMENTAL-ALLOW.txt";
const ACK: &str = "I_ACCEPT_UNVERIFIED_CP25_ABI";

#[link(name = "version")]
unsafe extern "system" {
    fn GetFileVersionInfoSizeW(filename: *const u16, handle: *mut u32) -> u32;
    fn GetFileVersionInfoW(filename: *const u16, handle: u32, length: u32, data: *mut c_void) -> i32;
    fn VerQueryValueW(block: *const c_void, subblock: *const u16, value: *mut *mut c_void, length: *mut u32) -> i32;
}

#[link(name = "kernel32")]
unsafe extern "system" {
    fn GetModuleHandleW(name: *const u16) -> *mut c_void;
    fn GetProcAddress(module: *mut c_void, name: *const u8) -> *mut c_void;
}

/// RED4ext's own exported lookup returns zero for an unknown hash.
/// Unlike SDK UniversalRelocBase::Resolve it does not terminate the game.
pub(crate) fn try_resolve(hash: u32) -> usize {
    let name: Vec<u16> = "RED4ext.dll".encode_utf16().chain([0]).collect();
    let module = unsafe { GetModuleHandleW(name.as_ptr()) };
    if module.is_null() {
        return 0;
    }
    let export = unsafe { GetProcAddress(module, b"RED4ext_ResolveAddress\0".as_ptr()) };
    if export.is_null() {
        return 0;
    }
    let resolve: unsafe extern "C" fn(u32) -> usize = unsafe { mem::transmute(export) };
    unsafe { resolve(hash) }
}

fn matches_game_version(signature: u32, ms: u32, ls: u32) -> bool {
    signature == FIXED_INFO_SIGNATURE && ms == FILE_VERSION_MS && ls == FILE_VERSION_LS
}

fn read_version(exe: &Path) -> Result<(u32, u32, u32), &'static str> {
    let wide: Vec<u16> = exe.as_os_str().encode_wide().chain([0]).collect();
    let mut ignored = 0;
    let size = unsafe { GetFileVersionInfoSizeW(wide.as_ptr(), &mut ignored) };
    // A real executable version resource is small; refuse missing/corrupt values.
    if !(52..=1_048_576).contains(&size) {
        return Err("missing or invalid executable version resource");
    }
    let mut data = vec![0u32; (size as usize).div_ceil(4)];
    if unsafe { GetFileVersionInfoW(wide.as_ptr(), 0, size, data.as_mut_ptr().cast()) } == 0 {
        return Err("cannot read executable version resource");
    }
    let root = [b'\\' as u16, 0];
    let mut value: *mut c_void = ptr::null_mut();
    let mut length = 0;
    if unsafe { VerQueryValueW(data.as_ptr().cast(), root.as_ptr(), &mut value, &mut length) } == 0
        || value.is_null() || length < 52
    {
        return Err("missing fixed executable version info");
    }
    let first = value as usize;
    let base = data.as_ptr() as usize;
    let end = base.checked_add(size as usize).ok_or("invalid version buffer")?;
    if first < base || first.checked_add(16).is_none_or(|last| last > end) {
        return Err("fixed executable version info outside resource buffer");
    }
    // VS_FIXEDFILEINFO starts with signature, structure version, MS and LS.
    let [sig, _, ms, ls] = unsafe { ptr::read_unaligned(value.cast::<[u32; 4]>()) };
    Ok((sig, ms, ls))
}

pub(crate) fn admit() -> Result<(), &'static str> {
    let exe = env::current_exe().map_err(|_| "cannot locate game executable")?;
    if !exe.file_name().and_then(|n| n.to_str()).is_some_and(|n| n.eq_ignore_ascii_case("Cyberpunk2077.exe")) {
        return Err("not Cyberpunk2077.exe");
    }
    let (sig, ms, ls) = read_version(&exe)?;
    if !matches_game_version(sig, ms, ls) {
        return Err("unsupported game executable version; requires exact CP2.5 build 3.0.88.46235");
    }
    let root = exe.parent().and_then(Path::parent).and_then(Path::parent).ok_or("game path unavailable")?;
    let marker = root.join("red4ext").join("plugins").join("G-REDscript-Profiler").join(MARKER);
    if fs::metadata(&marker).map_or(true, |m| !m.is_file() || m.len() > 128) {
        return Err("developer opt-in marker absent or invalid; native ABI not runtime-validated");
    }
    let contents = fs::read_to_string(marker).map_err(|_| "cannot read developer opt-in marker")?;
    if contents.trim() != ACK {
        return Err("developer opt-in marker does not acknowledge the unverified ABI");
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn exact_game_version_only() {
        assert!(matches_game_version(FIXED_INFO_SIGNATURE, FILE_VERSION_MS, FILE_VERSION_LS));
        assert!(!matches_game_version(FIXED_INFO_SIGNATURE, 3 << 16, (80 << 16) | 51928));
        assert!(!matches_game_version(FIXED_INFO_SIGNATURE, FILE_VERSION_MS, FILE_VERSION_LS + 1));
        assert!(!matches_game_version(0, FILE_VERSION_MS, FILE_VERSION_LS));
    }
}
