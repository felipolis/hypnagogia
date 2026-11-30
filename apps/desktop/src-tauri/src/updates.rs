//! New versions of the Atelier, looked for on GitHub Releases when the
//! interface asks, and installed only when the user says so.

use std::sync::{Mutex, MutexGuard, PoisonError};

use serde::Serialize;
use tauri::AppHandle;
use tauri_plugin_updater::{Update, UpdaterExt};

use crate::error::Result;

/// A newer version, as the interface shows it.
#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct AvailableUpdate {
    version: String,
    /// The release notes, when the release has any.
    notes: Option<String>,
}

/// The newer version found by the last check, ready to install.
#[derive(Default)]
pub(crate) struct UpdateState(Mutex<Option<Update>>);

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
    let update = app.updater()?.check().await?;
    let available = update.as_ref().map(|update| AvailableUpdate {
        version: update.version.clone(),
        notes: update.body.clone(),
    });
    *state.lock() = update;
    Ok(available)
}

/// Installs the version the last check found, and restarts into it.
pub(crate) async fn install(app: &AppHandle, state: &UpdateState) -> Result<()> {
    let Some(update) = state.lock().take() else {
        return Ok(());
    };
    update.download_and_install(|_, _| {}, || {}).await?;
    app.restart();
}
