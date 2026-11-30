//! The Hypnagogia Atelier: a window onto the dream engine, which it installs
//! on first run and keeps running in the background while it is open.

mod commands;
mod dreams;
mod engine;
mod error;
mod events;
mod install;
mod locations;
mod process;
mod settings;
mod updates;

use tauri::{Manager, RunEvent};
use tracing_subscriber::EnvFilter;

use crate::engine::Engine;
use crate::locations::Locations;
use crate::settings::SettingsState;
use crate::updates::UpdateState;

const MAIN_WINDOW: &str = "main";

/// Runs the Atelier until its window closes.
///
/// # Errors
///
/// When the app cannot start: its configuration is broken or its folders
/// cannot be found.
pub fn run() -> Result<(), tauri::Error> {
    tracing_subscriber::fmt()
        .with_env_filter(EnvFilter::from_default_env())
        .init();
    // Downloads (uv, and updates) go over rustls with the ring provider, the
    // same the updater uses. Another part of the app may have installed it
    // first, which is just as good.
    if rustls::crypto::ring::default_provider()
        .install_default()
        .is_err()
    {
        tracing::debug!("a TLS provider was already installed");
    }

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
        .setup(|app| {
            let locations = Locations::resolve(app.handle())?;
            let preferences = SettingsState::load(&locations)?;
            commands::allow_dreams_folder(app.handle(), &preferences)?;
            app.manage(locations);
            app.manage(preferences);
            app.manage(Engine::default());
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
            commands::set_dreams_folder,
            commands::check_for_update,
            commands::install_update,
            commands::open_url,
        ])
        .build(tauri::generate_context!())?;

    app.run(|app, event| {
        // The engine must not outlive the window that started it.
        if let RunEvent::Exit = event {
            app.state::<Engine>().stop();
        }
    });
    Ok(())
}
