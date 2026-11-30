//! What the interface can ask of the Atelier. Each mirrors a function in
//! `src/lib/ipc.ts`. They are async so that none of them runs on the main
//! thread, where it would hold up the window.

use std::path::{Path, PathBuf};

use chrono::Local;
use serde::Serialize;
use tauri::{AppHandle, Manager, State};
use tauri_plugin_opener::OpenerExt;

use crate::dreams::{self, SavedDream};
use crate::engine::{Engine, Request};
use crate::error::{Error, Result};
use crate::install;
use crate::locations::Locations;
use crate::settings::{Settings, SettingsState};
use crate::updates::{self, AvailableUpdate, UpdateState};

/// Whether the engine is installed for this version of the Atelier.
#[tauri::command]
pub(crate) async fn is_installed(app: AppHandle, locations: State<'_, Locations>) -> Result<bool> {
    Ok(install::is_ready(&app, &locations))
}

/// Starts preparing the atelier; progress arrives as `install` events.
#[tauri::command]
pub(crate) async fn install_engine(app: AppHandle) -> Result<()> {
    install::start(app)
}

/// Starts the engine, unless it is running; it says `ready` when it is.
#[tauri::command]
pub(crate) async fn start_engine(
    app: AppHandle,
    engine: State<'_, Engine>,
    locations: State<'_, Locations>,
) -> Result<()> {
    engine.start(&app, &locations)
}

/// A dream asked of the engine: the id its events will carry, and where it will be saved.
#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct Ticket {
    id: String,
    folder: PathBuf,
}

/// Asks the engine for a dream. `prompt` names its folder; `settings` are the
/// engine's `DreamSettings`, which the engine checks.
#[tauri::command]
pub(crate) async fn dream(
    prompt: &str,
    settings: serde_json::Value,
    engine: State<'_, Engine>,
    preferences: State<'_, SettingsState>,
) -> Result<Ticket> {
    let (id, folder) = dreams::new_folder(&preferences.dreams_folder(), prompt, Local::now());
    engine.send(&Request::Dream {
        id: &id,
        settings: &settings,
        folder: &folder,
    })?;
    Ok(Ticket { id, folder })
}

#[tauri::command]
pub(crate) async fn cancel_dream(id: &str, engine: State<'_, Engine>) -> Result<()> {
    engine.send(&Request::Cancel { id })
}

/// Every finished dream, newest first.
#[tauri::command]
pub(crate) async fn list_dreams(preferences: State<'_, SettingsState>) -> Result<Vec<SavedDream>> {
    dreams::list(&preferences.dreams_folder())
}

/// Shows a file or folder in the system's file manager.
#[tauri::command]
pub(crate) async fn reveal(app: AppHandle, path: PathBuf) -> Result<()> {
    show_in_folder(&app, &path)
}

fn show_in_folder(app: &AppHandle, path: &Path) -> Result<()> {
    app.opener()
        .reveal_item_in_dir(path)
        .map_err(|source| Error::Open {
            path: path.display().to_string(),
            source: Box::new(source),
        })
}

/// The settings, with the dreams folder in use filled in.
#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct SettingsView {
    dreams_folder: PathBuf,
    /// Whether the dreams folder is the default one.
    default_dreams_folder: bool,
}

#[tauri::command]
pub(crate) async fn get_settings(preferences: State<'_, SettingsState>) -> Result<SettingsView> {
    Ok(settings_view(&preferences))
}

fn settings_view(preferences: &SettingsState) -> SettingsView {
    SettingsView {
        default_dreams_folder: preferences.get().dreams_folder.is_none(),
        dreams_folder: preferences.dreams_folder(),
    }
}

/// Saves dreams in `folder` from now on, or in the default folder when it is `None`.
#[tauri::command]
pub(crate) async fn set_dreams_folder(
    app: AppHandle,
    folder: Option<PathBuf>,
    preferences: State<'_, SettingsState>,
) -> Result<SettingsView> {
    preferences.set(Settings {
        dreams_folder: folder,
    })?;
    allow_dreams_folder(&app, &preferences)?;
    Ok(settings_view(&preferences))
}

/// Lets the interface show the dreams in the dreams folder, and nothing else on disk.
pub(crate) fn allow_dreams_folder(app: &AppHandle, preferences: &SettingsState) -> Result<()> {
    Ok(app
        .asset_protocol_scope()
        .allow_directory(preferences.dreams_folder(), true)?)
}

#[tauri::command]
pub(crate) async fn check_for_update(
    app: AppHandle,
    state: State<'_, UpdateState>,
) -> Result<Option<AvailableUpdate>> {
    updates::check(&app, &state).await
}

#[tauri::command]
pub(crate) async fn install_update(app: AppHandle, state: State<'_, UpdateState>) -> Result<()> {
    updates::install(&app, &state).await
}

/// Opens a web page in the user's browser.
#[tauri::command]
pub(crate) async fn open_url(app: AppHandle, url: String) -> Result<()> {
    app.opener()
        .open_url(&url, None::<&str>)
        .map_err(|source| Error::Open {
            path: url,
            source: Box::new(source),
        })
}

/// Where the engine's logs are, for when something goes wrong.
#[tauri::command]
pub(crate) async fn reveal_logs(app: AppHandle) -> Result<()> {
    let logs = app.state::<Locations>().logs();
    std::fs::create_dir_all(&logs)?;
    show_in_folder(&app, &logs)
}
