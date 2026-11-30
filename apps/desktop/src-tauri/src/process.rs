//! Running the helper programs the Atelier relies on (uv and the engine):
//! without a console window of their own, reading what they print line by
//! line.

use std::io::{BufRead, BufReader, Read};
use std::process::Command;
use std::thread::{self, JoinHandle};

/// A command that runs in the background, with no console window on Windows.
pub(crate) fn background(program: impl AsRef<std::ffi::OsStr>) -> Command {
    let mut command = Command::new(program);
    hide_console(&mut command);
    command
}

#[cfg(windows)]
fn hide_console(command: &mut Command) {
    use std::os::windows::process::CommandExt;
    /// `CREATE_NO_WINDOW`, from the Windows process creation flags.
    const CREATE_NO_WINDOW: u32 = 0x0800_0000;
    command.creation_flags(CREATE_NO_WINDOW);
}

/// Elsewhere, programs started in the background open no console of their own.
#[cfg(not(windows))]
fn hide_console(_command: &mut Command) {}

/// Calls `handle` with every line `stream` prints, on a thread of its own,
/// until the stream ends or fails; the thread returns the failure, if any.
pub(crate) fn follow_lines(
    name: &str,
    stream: impl Read + Send + 'static,
    mut handle: impl FnMut(String) + Send + 'static,
) -> std::io::Result<JoinHandle<std::io::Result<()>>> {
    thread::Builder::new().name(name.to_owned()).spawn(move || {
        for line in BufReader::new(stream).lines() {
            handle(line?);
        }
        Ok(())
    })
}
