//! What the interface can ask of the Atelier. Each mirrors a function in
//! `src/lib/ipc.ts`. They are async so that none of them runs on the main
//! thread, where it would hold up the window.
//!
//! The interface never names a place on disk for the Atelier to use: folders
//! are chosen in a dialog the Atelier opens, and paths it is given back are
//! only shown if they are in the dreams folder.

use std::path::{Path, PathBuf};

use chrono::Local;
use serde::Serialize;
use tauri::{AppHandle, Manager, State, WebviewWindow, Wry};
use tauri_plugin_dialog::{DialogExt, FileDialogBuilder};
use tauri_plugin_opener::OpenerExt;

use crate::dreams::{self, Ids, SavedDream};
use crate::engine::{Engine, Request};
use crate::error::{Context, Error, Result};
use crate::install;
use crate::links::Link;
use crate::locations::Locations;
use crate::models::{self, Downloaded, Kind};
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
    install::start(&app)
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
    ids: State<'_, Ids>,
    preferences: State<'_, SettingsState>,
) -> Result<Ticket> {
    let (id, folder) = ids.new_folder(&preferences.dreams_folder(), prompt, Local::now());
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

/// Shows a dream's file or folder in the system's file manager.
#[tauri::command]
pub(crate) async fn reveal(
    app: AppHandle,
    path: PathBuf,
    preferences: State<'_, SettingsState>,
) -> Result<()> {
    dreams::ensure_inside(&preferences.dreams_folder(), &path)?;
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
    /// Why the saved settings could not be read, until new ones are saved.
    unreadable: Option<String>,
}

#[tauri::command]
pub(crate) async fn get_settings(preferences: State<'_, SettingsState>) -> Result<SettingsView> {
    Ok(settings_view(&preferences))
}

fn settings_view(preferences: &SettingsState) -> SettingsView {
    SettingsView {
        default_dreams_folder: preferences.get().dreams_folder.is_none(),
        dreams_folder: preferences.dreams_folder(),
        unreadable: preferences.unreadable(),
    }
}

/// Asks the user for a folder to save dreams in from now on; `None` when
/// they close the dialog without choosing one.
#[tauri::command]
pub(crate) async fn choose_dreams_folder(
    app: AppHandle,
    window: WebviewWindow,
    preferences: State<'_, SettingsState>,
) -> Result<Option<SettingsView>> {
    let dialog = over(
        app.dialog()
            .file()
            .set_directory(preferences.dreams_folder()),
        &window,
    );
    // Blocking is fine: commands run off the main thread, as the dialog
    // plugin's own `open` command relies on.
    let Some(folder) = dialog.blocking_pick_folder() else {
        return Ok(None);
    };
    let folder = folder
        .into_path()
        .map_err(tauri_plugin_dialog::Error::from)?;
    save_dreams_folder(&app, &preferences, Some(folder)).map(Some)
}

/// The dialog, over the Atelier's window, as the dialog plugin's own picker
/// places it on Windows and macOS.
#[cfg(any(windows, target_os = "macos"))]
fn over(dialog: FileDialogBuilder<Wry>, window: &WebviewWindow) -> FileDialogBuilder<Wry> {
    dialog.set_parent(window)
}

/// On Linux the dialog plugin's own picker opens without a parent window.
#[cfg(not(any(windows, target_os = "macos")))]
fn over(dialog: FileDialogBuilder<Wry>, _window: &WebviewWindow) -> FileDialogBuilder<Wry> {
    dialog
}

/// Saves dreams in the default folder from now on. This also replaces
/// settings that could not be read.
#[tauri::command]
pub(crate) async fn use_default_dreams_folder(
    app: AppHandle,
    preferences: State<'_, SettingsState>,
) -> Result<SettingsView> {
    save_dreams_folder(&app, &preferences, None)
}

fn save_dreams_folder(
    app: &AppHandle,
    preferences: &SettingsState,
    folder: Option<PathBuf>,
) -> Result<SettingsView> {
    preferences.set(Settings {
        dreams_folder: folder,
    })?;
    allow_dreams_folder(app, preferences)?;
    Ok(settings_view(preferences))
}

/// Lets the interface show the dreams in the dreams folder.
///
/// A folder used before stays allowed until the Atelier closes: Tauri's scope
/// can only forbid a folder for good, which would break choosing it again,
/// and every folder in it was chosen by the user in a dialog.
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

/// Opens one of the Atelier's web pages in the user's browser.
#[tauri::command]
pub(crate) async fn open_link(app: AppHandle, link: Link) -> Result<()> {
    let url = link.url();
    app.opener()
        .open_url(url, None::<&str>)
        .map_err(|source| Error::Open {
            path: url.to_owned(),
            source: Box::new(source),
        })
}

/// Where the logs are, for when something goes wrong.
#[tauri::command]
pub(crate) async fn reveal_logs(app: AppHandle) -> Result<()> {
    let logs = app.state::<Locations>().logs();
    std::fs::create_dir_all(&logs).context("create", &logs)?;
    show_in_folder(&app, &logs)
}

/// The models the engine has downloaded, largest first.
#[tauri::command]
pub(crate) async fn list_models(locations: State<'_, Locations>) -> Result<Vec<Downloaded>> {
    models::list(&locations.models())
}

/// Removes a downloaded model, to free its space; returns what is left.
#[tauri::command]
pub(crate) async fn remove_model(
    kind: Kind,
    name: &str,
    locations: State<'_, Locations>,
) -> Result<Vec<Downloaded>> {
    let folder = locations.models();
    models::remove(&folder, kind, name)?;
    models::list(&folder)
}

/// Moves a saved dream to the system's trash; returns the dreams left.
#[tauri::command]
pub(crate) async fn trash_dream(
    folder: PathBuf,
    preferences: State<'_, SettingsState>,
) -> Result<Vec<SavedDream>> {
    let dreams = preferences.dreams_folder();
    dreams::trash(&dreams, &folder)?;
    dreams::list(&dreams)
}
