//! The engine's Python environment: the engine's project, bundled with the
//! Atelier, installed by uv with exactly the versions of its `uv.lock`.

use std::fs::{self, File, OpenOptions};
use std::io::{Read, Write};
use std::path::Path;
use std::process::Stdio;
use std::sync::{Arc, Mutex, PoisonError};
use std::thread::JoinHandle;

use tauri::path::BaseDirectory;
use tauri::{AppHandle, Manager};

use crate::error::{Error, Result};
use crate::locations::Locations;
use crate::process;

/// Where the bundle keeps the engine's project (see `bundle.resources`).
const BUNDLED_PROJECT: &str = "engine";
const LOG_FILE: &str = "install.log";

/// Copies the engine's project out of the bundle (which may be read-only) and
/// lets uv install it, passing on every line uv reports.
pub(crate) fn install(
    app: &AppHandle,
    locations: &Locations,
    report: impl Fn(String) + Send + Sync + 'static,
) -> Result<()> {
    let bundled = app
        .path()
        .resolve(BUNDLED_PROJECT, BaseDirectory::Resource)?;
    let project = locations.project();
    if project.exists() {
        fs::remove_dir_all(&project)?;
    }
    copy_folder(&bundled, &project)?;

    fs::create_dir_all(locations.logs())?;
    let log = OpenOptions::new()
        .create(true)
        .append(true)
        .open(locations.logs().join(LOG_FILE))?;
    let log = Arc::new(Mutex::new(log));

    let mut child = process::background(locations.uv())
        .arg("sync")
        .arg("--project")
        .arg(&project)
        // Exactly the versions the engine was tested with, nothing for development,
        // and a Python of uv's own rather than whichever the system has.
        .args(["--locked", "--no-dev", "--no-editable", "--managed-python"])
        .env("UV_PYTHON_INSTALL_DIR", locations.pythons())
        .env("UV_CACHE_DIR", locations.cache())
        .env("UV_PROJECT_ENVIRONMENT", locations.environment())
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()?;

    let report: Report = Arc::new(report);
    let mut readers = Vec::new();
    if let Some(stdout) = child.stdout.take() {
        readers.push(forward("uv-stdout", stdout, &log, &report)?);
    }
    if let Some(stderr) = child.stderr.take() {
        readers.push(forward("uv-stderr", stderr, &log, &report)?);
    }

    let status = child.wait()?;
    for reader in readers {
        reader
            .join()
            .map_err(|_| Error::Thread("reading uv's output"))??;
    }
    if status.success() {
        Ok(())
    } else {
        Err(Error::Install(status))
    }
}

type Report = Arc<dyn Fn(String) + Send + Sync>;

/// Writes each line uv prints to the log, and reports it.
fn forward(
    name: &str,
    stream: impl Read + Send + 'static,
    log: &Arc<Mutex<File>>,
    report: &Report,
) -> std::io::Result<JoinHandle<std::io::Result<()>>> {
    let log = Arc::clone(log);
    let report = Arc::clone(report);
    process::follow_lines(name, stream, move |line| {
        let mut file = log.lock().unwrap_or_else(PoisonError::into_inner);
        if let Err(error) = writeln!(file, "{line}") {
            tracing::warn!(%error, "could not write the installation log");
        }
        report(line);
    })
}

fn copy_folder(from: &Path, to: &Path) -> Result<()> {
    fs::create_dir_all(to)?;
    for entry in fs::read_dir(from)? {
        let entry = entry?;
        let target = to.join(entry.file_name());
        if entry.file_type()?.is_dir() {
            copy_folder(&entry.path(), &target)?;
        } else {
            fs::copy(entry.path(), target)?;
        }
    }
    Ok(())
}
