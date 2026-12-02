//! Preparing the atelier: everything the engine needs, installed on the first
//! run (and again after an update of the Atelier, which may bring a newer
//! engine).
//!
//! The installer stays small because Python and `PyTorch` are not in it: uv
//! fetches them, with the exact versions of the engine's `uv.lock`, into the
//! Atelier's data folder.

mod environment;
mod uv;

use std::fs;
use std::process::Child;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Mutex, MutexGuard, PoisonError};
use std::thread;

use serde::{Deserialize, Serialize};
use tauri::{AppHandle, Emitter, Manager};

use crate::atomic_file;
use crate::error::Result;
use crate::events;
use crate::locations::Locations;
use crate::process;

/// How far preparing the atelier has come, as the interface shows it.
#[derive(Debug, Clone, Serialize)]
#[serde(
    tag = "stage",
    rename_all = "camelCase",
    rename_all_fields = "camelCase"
)]
pub(crate) enum Progress {
    /// Downloading uv.
    Uv {
        done_bytes: u64,
        total_bytes: Option<u64>,
    },
    /// Installing Python, `PyTorch` and the engine: one line of uv's report.
    Engine {
        line: String,
    },
    Ready,
    Failed {
        message: String,
    },
}

/// What `installed.json` says: which Atelier installed the engine.
#[derive(Debug, Serialize, Deserialize, PartialEq, Eq)]
struct Installed {
    atelier: String,
}

/// The installation under way, if any: one at a time, since two would
/// replace the engine's project and environment under each other.
#[derive(Debug, Default)]
pub(crate) struct Installer {
    busy: AtomicBool,
    /// The uv installing the engine, so that closing the Atelier stops it
    /// instead of leaving it downloading, unseen, in the background.
    uv: Mutex<Option<Child>>,
}

impl Installer {
    fn uv(&self) -> MutexGuard<'_, Option<Child>> {
        self.uv.lock().unwrap_or_else(PoisonError::into_inner)
    }

    /// Stops the uv the installation is running, if any.
    pub(crate) fn stop(&self) {
        if let Some(mut uv) = self.uv().take() {
            process::end(&mut uv, "uv");
        }
    }
}

/// Whether the engine this version of the Atelier needs is installed.
pub(crate) fn is_ready(app: &AppHandle, locations: &Locations) -> bool {
    let current = Installed {
        atelier: app.package_info().version.to_string(),
    };
    // A missing or unreadable marker means the engine has to be installed (again).
    let installed = fs::read_to_string(locations.installed_marker())
        .ok()
        .and_then(|text| serde_json::from_str::<Installed>(&text).ok());
    installed.as_ref() == Some(&current) && locations.engine().is_file()
}

/// Prepares the atelier on a thread of its own, reporting as it goes. While
/// it is already being prepared, this does nothing: the installation under
/// way keeps reporting to every window that listens.
pub(crate) fn start(app: &AppHandle) -> Result<()> {
    if app.state::<Installer>().busy.swap(true, Ordering::SeqCst) {
        return Ok(());
    }
    let worker = app.clone();
    let spawned = thread::Builder::new()
        .name("install".to_owned())
        .spawn(move || {
            let outcome = match prepare(&worker) {
                Ok(()) => Progress::Ready,
                Err(error) => {
                    tracing::error!(%error, "preparing the atelier failed");
                    Progress::Failed {
                        message: error.to_string(),
                    }
                }
            };
            worker
                .state::<Installer>()
                .busy
                .store(false, Ordering::SeqCst);
            report(&worker, outcome);
        });
    if let Err(error) = spawned {
        app.state::<Installer>().busy.store(false, Ordering::SeqCst);
        return Err(error.into());
    }
    Ok(())
}

fn prepare(app: &AppHandle) -> Result<()> {
    let locations = app.state::<Locations>();
    if !uv::binary(&locations).is_file() {
        uv::install(&locations, |done_bytes, total_bytes| {
            report(
                app,
                Progress::Uv {
                    done_bytes,
                    total_bytes,
                },
            );
        })?;
    }
    // uv's output is read on threads of their own, which need a handle of their own.
    let reporter = app.clone();
    environment::install(app, &locations, move |line| {
        report(&reporter, Progress::Engine { line });
    })?;
    let installed = Installed {
        atelier: app.package_info().version.to_string(),
    };
    atomic_file::write(
        &locations.installed_marker(),
        serde_json::to_string(&installed)?,
    )
}

fn report(app: &AppHandle, progress: Progress) {
    if let Err(error) = app.emit(events::INSTALL, progress) {
        tracing::warn!(%error, "could not report the installation's progress");
    }
}
