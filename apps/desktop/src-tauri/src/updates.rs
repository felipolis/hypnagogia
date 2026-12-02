//! New versions of the Atelier, looked for on GitHub Releases when the
//! interface asks, and installed only when the user says so.

use std::sync::{Mutex, MutexGuard, PoisonError};

use serde::Serialize;
use tauri::AppHandle;
use tauri_plugin_updater::{Update, UpdaterExt};

use crate::error::{Error, Result};

/// A newer version, as the interface shows it.
#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct AvailableUpdate {
    version: String,
}

/// The newer version found by the last check, ready to install; kept until
/// it installs, so an install that failed can be tried again.
#[derive(Default)]
pub(crate) struct UpdateState(Mutex<Option<Update>>);

/// Written by hand: the updater's `Update` does not implement `Debug`.
impl std::fmt::Debug for UpdateState {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str("UpdateState")
    }
}

impl UpdateState {
    fn lock(&self) -> MutexGuard<'_, Option<Update>> {
        self.0.lock().unwrap_or_else(PoisonError::into_inner)
    }
}

/// Looks for a newer version, and remembers it for `install`.
pub(crate) async fn check(app: &AppHandle, state: &UpdateState) -> Result<Option<AvailableUpdate>> {
    let before_exit = app.clone();
    let update = app
        .updater_builder()
        // On Windows the updater ends the Atelier itself once the installer
        // starts, without the exit event that stops the helpers; this hook
        // replaces the plugin's own, so it does the plugin's cleanup too.
        .on_before_exit(move || {
            crate::stop_helpers(&before_exit);
            before_exit.cleanup_before_exit();
        })
        .build()?
        .check()
        .await?;
    let available = update.as_ref().map(|update| AvailableUpdate {
        version: update.version.clone(),
    });
    *state.lock() = update;
    Ok(available)
}

/// Installs the version the last check found, and restarts into it.
pub(crate) async fn install(app: &AppHandle, state: &UpdateState) -> Result<()> {
    let update = state.lock().clone().ok_or(Error::NoUpdate)?;
    update.download_and_install(|_, _| {}, || {}).await?;
    app.restart();
}
