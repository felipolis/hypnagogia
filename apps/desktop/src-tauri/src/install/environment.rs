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

    let output = Output {
        log,
        report: Arc::new(report),
        last_error: Arc::new(Mutex::new(None)),
    };
    let mut readers = Vec::new();
    if let Some(stdout) = child.stdout.take() {
        readers.push(output.follow("uv-stdout", stdout)?);
    }
    if let Some(stderr) = child.stderr.take() {
        readers.push(output.follow("uv-stderr", stderr)?);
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
        let reason = output
            .last_error
            .lock()
            .unwrap_or_else(PoisonError::into_inner)
            .take();
        Err(Error::Install { status, reason })
    }
}

/// uv explains a failure on a line of its own that starts like this.
const UV_ERROR: &str = "error: ";

/// Where what uv prints goes: the log, the interface, and the last error it explained.
struct Output {
    log: Arc<Mutex<File>>,
    report: Arc<dyn Fn(String) + Send + Sync>,
    last_error: Arc<Mutex<Option<String>>>,
}

impl Output {
    fn follow(
        &self,
        name: &str,
        stream: impl Read + Send + 'static,
    ) -> std::io::Result<JoinHandle<std::io::Result<()>>> {
        let log = Arc::clone(&self.log);
        let report = Arc::clone(&self.report);
        let last_error = Arc::clone(&self.last_error);
        process::follow_lines(name, stream, move |line| {
            let mut file = log.lock().unwrap_or_else(PoisonError::into_inner);
            if let Err(error) = writeln!(file, "{line}") {
                tracing::warn!(%error, "could not write the installation log");
            }
            if let Some(reason) = line.strip_prefix(UV_ERROR) {
                *last_error.lock().unwrap_or_else(PoisonError::into_inner) =
                    Some(reason.to_owned());
            }
            report(line);
        })
    }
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
