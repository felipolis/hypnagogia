//! The Atelier's own log: what went wrong in its code, kept in a file beside
//! the engine's and the installation's, so "Show the logs" finds it too. A
//! released Atelier has no console, so without the file every warning would
//! be lost.

use std::fs::{self, OpenOptions};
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

/// Starts logging to the log file, and to the console when there is one
/// (while developing).
pub(crate) fn init(locations: &Locations) -> Result<()> {
    let logs = locations.logs();
    fs::create_dir_all(&logs).context("create", &logs)?;
    let path = logs.join(LOG_FILE);
    let file = OpenOptions::new()
        .create(true)
        .append(true)
        .open(&path)
        .context("open", &path)?;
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
