//! The logs: the Atelier's own, of what went wrong in its code, kept beside
//! the engine's and the installation's, so "Show the logs" finds them all. A
//! released Atelier has no console, so without the file every warning would
//! be lost.
//!
//! Each log is appended to while it is small. One that has grown past
//! `MAX_LOG_BYTES` is kept as `<name>.old`, replacing the one before, and a
//! new one starts, so the logs never take more than twice that each.

use std::fs::{self, File, OpenOptions};
use std::path::{Path, PathBuf};
use std::sync::Mutex;

use tracing::level_filters::LevelFilter;
use tracing_subscriber::layer::SubscriberExt;
use tracing_subscriber::util::SubscriberInitExt;
use tracing_subscriber::{EnvFilter, fmt};

use crate::error::{Context, Result};
use crate::locations::Locations;

const LOG_FILE: &str = "atelier.log";
/// Warnings and errors only: what someone looking into a problem needs.
/// `RUST_LOG` asks for more.
const DEFAULT_LEVEL: LevelFilter = LevelFilter::WARN;

/// How large a log grows before a new one starts: room for weeks of an
/// install's or the engine's messages, and far more of the Atelier's warnings.
const MAX_LOG_BYTES: u64 = 5 * 1024 * 1024;
/// What is added to a full log's name when it is set aside.
const OLD_SUFFIX: &str = ".old";

/// The log `name` in the logs folder, open for appending; a log that has
/// grown too large is set aside first.
pub(crate) fn open(locations: &Locations, name: &str) -> Result<File> {
    open_in(&locations.logs(), name)
}

fn open_in(logs: &Path, name: &str) -> Result<File> {
    fs::create_dir_all(logs).context("create", logs)?;
    let path = logs.join(name);
    if fs::metadata(&path).is_ok_and(|log| log.len() > MAX_LOG_BYTES) {
        let mut old = path.clone().into_os_string();
        old.push(OLD_SUFFIX);
        // Replaces the log set aside before, on every system.
        fs::rename(&path, PathBuf::from(old)).context("set aside", &path)?;
    }
    OpenOptions::new()
        .create(true)
        .append(true)
        .open(&path)
        .context("open", &path)
}

/// Starts logging to the log file, and to the console when there is one
/// (while developing).
pub(crate) fn init(locations: &Locations) -> Result<()> {
    let file = open(locations, LOG_FILE)?;
    let filter = EnvFilter::builder()
        .with_default_directive(DEFAULT_LEVEL.into())
        .from_env_lossy();
    tracing_subscriber::registry()
        .with(filter)
        .with(fmt::layer().with_ansi(false).with_writer(Mutex::new(file)))
        .with(fmt::layer().with_writer(std::io::stderr))
        .try_init()?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use std::io::Write;

    use super::*;

    #[test]
    fn sets_a_full_log_aside_and_starts_a_new_one() {
        let logs = std::env::temp_dir().join(format!("hypnagogia-logs-{}", std::process::id()));
        let full = vec![b'x'; usize::try_from(MAX_LOG_BYTES).unwrap() + 1];
        fs::create_dir_all(&logs).unwrap();
        fs::write(logs.join("engine.log"), &full).unwrap();
        fs::write(logs.join("engine.log.old"), b"older").unwrap();

        let mut log = open_in(&logs, "engine.log").unwrap();
        log.write_all(b"new").unwrap();
        drop(log);
        let current = fs::read(logs.join("engine.log")).unwrap();
        let old = fs::read(logs.join("engine.log.old")).unwrap();
        fs::remove_dir_all(&logs).unwrap();

        assert_eq!(current, b"new");
        assert_eq!(old, full);
    }

    #[test]
    fn appends_to_a_log_that_is_not_full() {
        let logs =
            std::env::temp_dir().join(format!("hypnagogia-logs-small-{}", std::process::id()));
        fs::create_dir_all(&logs).unwrap();
        fs::write(logs.join("install.log"), b"before ").unwrap();

        let mut log = open_in(&logs, "install.log").unwrap();
        log.write_all(b"after").unwrap();
        drop(log);
        let current = fs::read(logs.join("install.log")).unwrap();
        let set_aside = logs.join("install.log.old").exists();
        fs::remove_dir_all(&logs).unwrap();

        assert_eq!(current, b"before after");
        assert!(!set_aside);
    }
}
