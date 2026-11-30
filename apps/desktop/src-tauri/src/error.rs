//! Everything that can go wrong in the Atelier's own code, and how the
//! interface hears about it.
//!
//! The errors of Tauri and its plugins are boxed: on Linux some of them carry
//! D-Bus errors and grow large, and every `Result` in the app would carry
//! that size.

use serde::{Serialize, Serializer};

#[derive(Debug, thiserror::Error)]
pub(crate) enum Error {
    #[error(transparent)]
    Io(#[from] std::io::Error),
    #[error(transparent)]
    Tauri(Box<tauri::Error>),
    #[error(transparent)]
    Json(#[from] serde_json::Error),
    #[error("could not download {url}: {source}")]
    Download {
        url: &'static str,
        source: reqwest::Error,
    },
    #[error("the download of {url} is not the file that was pinned (SHA-256 {actual})")]
    Checksum { url: &'static str, actual: String },
    #[error("could not unpack uv: {0}")]
    Unpack(String),
    #[error("installing the engine failed: {}", install_reason(*.status, .reason.as_deref()))]
    Install {
        status: std::process::ExitStatus,
        /// uv's own explanation, when it gave one.
        reason: Option<String>,
    },
    #[error("{0} stopped unexpectedly")]
    Thread(&'static str),
    #[error("the engine is not running")]
    EngineStopped,
    #[error("the update failed: {0}")]
    Update(Box<tauri_plugin_updater::Error>),
    #[error("could not open {path}: {source}")]
    Open {
        path: String,
        source: Box<tauri_plugin_opener::Error>,
    },
}

impl From<tauri::Error> for Error {
    fn from(error: tauri::Error) -> Self {
        Self::Tauri(Box::new(error))
    }
}

impl From<tauri_plugin_updater::Error> for Error {
    fn from(error: tauri_plugin_updater::Error) -> Self {
        Self::Update(Box::new(error))
    }
}

pub(crate) type Result<T> = std::result::Result<T, Error>;

fn install_reason(status: std::process::ExitStatus, reason: Option<&str>) -> String {
    reason.map_or_else(
        || format!("uv stopped ({status}); the installation log has the details"),
        str::to_owned,
    )
}

/// Commands report failures to the interface as their message alone.
impl Serialize for Error {
    fn serialize<S: Serializer>(&self, serializer: S) -> std::result::Result<S::Ok, S::Error> {
        serializer.serialize_str(&self.to_string())
    }
}

#[cfg(test)]
mod tests {
    use super::Error;

    /// Clippy's `result_large_err` limit: errors past it slow every `Result` down.
    const LARGEST_ERROR_BYTES: usize = 128;

    #[test]
    fn stays_small_on_every_platform() {
        assert!(
            size_of::<Error>() <= LARGEST_ERROR_BYTES,
            "{} bytes",
            size_of::<Error>()
        );
    }
}
