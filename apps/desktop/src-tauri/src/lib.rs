//! The Hypnagogia Atelier: a window onto the dream engine, which it installs
//! on first run and keeps running in the background while it is open.

mod atomic_file;
mod commands;
mod dreams;
mod engine;
mod error;
mod events;
mod install;
mod links;
mod locations;
mod logging;
mod models;
mod process;
mod settings;
mod updates;

use tauri::{AppHandle, Manager, RunEvent};

use crate::dreams::Ids;
use crate::engine::Engine;
use crate::install::Installer;
use crate::locations::Locations;
use crate::settings::SettingsState;
use crate::updates::UpdateState;

const MAIN_WINDOW: &str = "main";

/// Runs the Atelier until its window closes.
///
/// # Errors
///
/// When Tauri cannot build the app from its configuration. Failures while
/// setting it up (its folders cannot be found, its log cannot be opened)
/// happen in Tauri's setup hook, which stops the app with a panic instead.
pub fn run() -> Result<(), tauri::Error> {
    // Downloads (uv, and updates) go over rustls with the ring provider, the
    // same the updater uses. Another part of the app may have installed it
    // first, which is just as good.
    let provider_installed = rustls::crypto::ring::default_provider()
        .install_default()
        .is_err();

    let app = tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(
            |app, _arguments, _cwd| {
                // A second launch shows the window that is already open.
                if let Some(window) = app.get_webview_window(MAIN_WINDOW)
                    && let Err(error) = window.set_focus()
                {
                    tracing::warn!(%error, "could not bring the Atelier to the front");
                }
            },
        ))
        .plugin(tauri_plugin_window_state::Builder::new().build())
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_updater::Builder::new().build())
        .setup(move |app| {
            let locations = Locations::resolve(app.handle())?;
            logging::init(&locations)?;
            if provider_installed {
                tracing::debug!("a TLS provider was already installed");
            }
            let preferences = SettingsState::load(&locations);
            commands::allow_dreams_folder(app.handle(), &preferences)?;
            app.manage(locations);
            app.manage(preferences);
            app.manage(Engine::default());
            app.manage(Installer::default());
            app.manage(Ids::default());
            app.manage(UpdateState::default());
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            commands::is_installed,
            commands::install_engine,
            commands::start_engine,
            commands::dream,
            commands::cancel_dream,
            commands::list_dreams,
            commands::reveal,
            commands::reveal_logs,
            commands::get_settings,
            commands::choose_dreams_folder,
            commands::use_default_dreams_folder,
            commands::check_for_update,
            commands::install_update,
            commands::open_link,
            commands::list_models,
            commands::remove_model,
            commands::trash_dream,
        ])
        .build(tauri::generate_context!())?;

    app.run(|app, event| {
        if let RunEvent::Exit = event {
            stop_helpers(app);
        }
    });
    Ok(())
}

/// Stops the engine and the installation, which must not outlive the window
/// that started them.
pub(crate) fn stop_helpers(app: &AppHandle) {
    app.state::<Engine>().stop();
    app.state::<Installer>().stop();
}
