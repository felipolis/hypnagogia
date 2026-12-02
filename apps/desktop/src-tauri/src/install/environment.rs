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

use super::{Installer, uv};
use crate::error::{Context, Error, Result};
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
        fs::remove_dir_all(&project).context("remove the old copy of the engine at", &project)?;
    }
    copy_folder(&bundled, &project)?;

    let logs = locations.logs();
    fs::create_dir_all(&logs).context("create", &logs)?;
    let log_file = logs.join(LOG_FILE);
    let log = OpenOptions::new()
        .create(true)
        .append(true)
        .open(&log_file)
        .context("open", &log_file)?;
    let log = Arc::new(Mutex::new(log));

    let uv = uv::binary(locations);
    let mut child = process::helper(&uv)
        // Plain text: uv's colours would hide where its error begins, and
        // FORCE_COLOR in the user's environment would turn them on.
        .args(["--color", "never", "sync", "--project"])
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
        .spawn()
        .context("start", &uv)?;

    let output = Output {
        log,
        report: Arc::new(report),
        error: Arc::new(Mutex::new(Vec::new())),
    };
    let readers = output.follow_all(&mut child);
    // From here the installer owns uv, so that closing the Atelier can stop it.
    let installer = app.state::<Installer>();
    *installer.uv() = Some(child);
    let readers = match readers {
        Ok(readers) => readers,
        Err(error) => {
            installer.stop();
            return Err(error);
        }
    };

    // The streams end when uv does, or when the installer stops it.
    for reader in readers {
        reader
            .join()
            .map_err(|_| Error::Thread("reading uv's output"))??;
    }
    let Some(mut child) = installer.uv().take() else {
        return Err(Error::InstallStopped);
    };
    let status = child.wait().context("wait for", &uv)?;
    if status.success() {
        Ok(())
    } else {
        let explained = output
            .error
            .lock()
            .unwrap_or_else(PoisonError::into_inner)
            .join("\n");
        Err(Error::Install {
            status,
            reason: (!explained.is_empty()).then_some(explained),
        })
    }
}

/// uv begins explaining a failure with a line that starts like this; the lines
/// after it ("Caused by: …") say why.
const UV_ERROR: &str = "error: ";

/// Where what uv prints goes: the log, the interface, and the error it explained.
struct Output {
    log: Arc<Mutex<File>>,
    report: Arc<dyn Fn(String) + Send + Sync>,
    /// uv's explanation, from its `error: ` line to the end of what it printed.
    error: Arc<Mutex<Vec<String>>>,
}

type Reader = JoinHandle<std::io::Result<()>>;

impl Output {
    fn follow_all(&self, child: &mut std::process::Child) -> Result<Vec<Reader>> {
        let (Some(stdout), Some(stderr)) = (child.stdout.take(), child.stderr.take()) else {
            return Err(Error::Pipes("uv"));
        };
        Ok(vec![
            self.follow("uv-stdout", stdout)?,
            self.follow("uv-stderr", stderr)?,
        ])
    }

    fn follow(&self, name: &str, stream: impl Read + Send + 'static) -> std::io::Result<Reader> {
        let log = Arc::clone(&self.log);
        let report = Arc::clone(&self.report);
        let error = Arc::clone(&self.error);
        process::follow_lines(name, stream, move |line| {
            let mut file = log.lock().unwrap_or_else(PoisonError::into_inner);
            if let Err(error) = writeln!(file, "{line}") {
                tracing::warn!(%error, "could not write the installation log");
            }
            collect_error(
                &mut error.lock().unwrap_or_else(PoisonError::into_inner),
                &line,
            );
            report(line);
        })
    }
}

/// Keeps the lines of uv's last explained failure.
fn collect_error(explanation: &mut Vec<String>, line: &str) {
    if let Some(reason) = line.strip_prefix(UV_ERROR) {
        explanation.clear();
        explanation.push(reason.to_owned());
    } else if !explanation.is_empty() {
        explanation.push(line.to_owned());
    }
}

fn copy_folder(from: &Path, to: &Path) -> Result<()> {
    fs::create_dir_all(to).context("create", to)?;
    for entry in fs::read_dir(from).context("read", from)? {
        let entry = entry.context("read", from)?;
        let source = entry.path();
        let target = to.join(entry.file_name());
        if entry.file_type().context("read", &source)?.is_dir() {
            copy_folder(&source, &target)?;
        } else {
            fs::copy(&source, &target).context("copy", &source)?;
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn keeps_why_uv_failed_and_not_what_it_did_before() {
        let mut explanation = Vec::new();
        for line in [
            "Resolved 80 packages",
            "error: Failed to install: torch-2.9.0-cp313-cp313-win_amd64.whl",
            "  Caused by: failed to hardlink file",
            "  Caused by: Access is denied. (os error 5)",
        ] {
            collect_error(&mut explanation, line);
        }
        assert_eq!(
            explanation,
            [
                "Failed to install: torch-2.9.0-cp313-cp313-win_amd64.whl",
                "  Caused by: failed to hardlink file",
                "  Caused by: Access is denied. (os error 5)",
            ]
        );
    }
}
