//! Running the helper programs the Atelier relies on (uv and the engine):
//! without a console window of their own, reading what they print line by
//! line, and stopping them.

use std::io::{BufRead, BufReader, Read};
use std::process::{Child, Command};
use std::thread::{self, JoinHandle};

/// Python reads these to find its standard library and extra modules. Set
/// for the whole system (some GIS and scientific installers do), they would
/// point the engine's Python, and the Pythons uv runs, at someone else's.
const FOREIGN_PYTHON_VARIABLES: [&str; 2] = ["PYTHONHOME", "PYTHONPATH"];

/// A helper program, ready to start in the background. Both helpers run
/// Python, so Python is put in UTF-8 mode: otherwise, on Windows, it writes
/// to pipes in the system's code page (Python's `sys.stdout` documentation),
/// and a path with an accent in it reaches the log garbled.
pub(crate) fn helper(program: impl AsRef<std::ffi::OsStr>) -> Command {
    let mut command = Command::new(program);
    hide_console(&mut command);
    command.env("PYTHONUTF8", "1");
    for variable in FOREIGN_PYTHON_VARIABLES {
        command.env_remove(variable);
    }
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
///
/// Lines are decoded leniently: what a helper prints is not guaranteed to be
/// UTF-8, and a line that cannot be decoded must not stop the reading, since
/// a pipe nobody reads fills up and then blocks the program writing to it.
pub(crate) fn follow_lines(
    name: &str,
    stream: impl Read + Send + 'static,
    mut handle: impl FnMut(String) + Send + 'static,
) -> std::io::Result<JoinHandle<std::io::Result<()>>> {
    thread::Builder::new().name(name.to_owned()).spawn(move || {
        let mut reader = BufReader::new(stream);
        let mut line = Vec::new();
        loop {
            line.clear();
            if reader.read_until(b'\n', &mut line)? == 0 {
                return Ok(());
            }
            handle(decode(&line));
        }
    })
}

/// A line as text, without its line ending.
fn decode(line: &[u8]) -> String {
    let line = line.strip_suffix(b"\n").unwrap_or(line);
    let line = line.strip_suffix(b"\r").unwrap_or(line);
    String::from_utf8_lossy(line).into_owned()
}

/// Stops `child` at once and waits for it, so it leaves no zombie behind;
/// `name` says which helper it was if that fails.
pub(crate) fn end(child: &mut Child, name: &str) {
    if let Err(error) = child.kill().and_then(|()| child.wait().map(drop)) {
        tracing::warn!(%error, name, "could not stop a helper program");
    }
}

#[cfg(test)]
mod tests {
    use std::sync::mpsc;

    use super::*;

    #[test]
    fn keeps_reading_past_a_line_that_is_not_utf8() {
        // "João" in Windows-1252, as Python writes it to a pipe outside UTF-8 mode.
        let stream: &[u8] = b"C:\\Users\\Jo\xe3o\r\nnext\n";
        let (sender, lines) = mpsc::channel();
        follow_lines("test", stream, move |line| sender.send(line).unwrap())
            .unwrap()
            .join()
            .unwrap()
            .unwrap();
        assert_eq!(
            lines.iter().collect::<Vec<_>>(),
            ["C:\\Users\\Jo\u{fffd}o", "next"]
        );
    }
}
