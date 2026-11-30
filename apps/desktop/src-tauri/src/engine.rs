//! The engine, running in the background while the Atelier is open.
//!
//! The Atelier starts `hypnagogia serve` from the engine's environment, writes
//! requests to it and passes every event it prints on to the interface as it
//! is: the protocol is the engine's (`hypnagogia_engine.service.messages`),
//! and the interface reads it. The engine's own log goes to a file.

use std::fs::OpenOptions;
use std::io::Write;
use std::path::Path;
use std::process::{Child, ChildStdin, Stdio};
use std::sync::{Mutex, MutexGuard, PoisonError};
use std::thread;

use serde::Serialize;
use tauri::{AppHandle, Emitter};

use crate::error::{Error, Result};
use crate::events;
use crate::locations::Locations;
use crate::process;

const LOG_FILE: &str = "engine.log";

/// A request, as the engine reads it.
#[derive(Debug, Serialize)]
#[serde(tag = "type", rename_all = "camelCase")]
pub(crate) enum Request<'a> {
    Dream {
        id: &'a str,
        settings: &'a serde_json::Value,
        folder: &'a Path,
    },
    Cancel {
        id: &'a str,
    },
}

#[derive(Debug)]
struct Running {
    child: Child,
    stdin: ChildStdin,
}

#[derive(Debug, Default)]
pub(crate) struct Engine(Mutex<Option<Running>>);

impl Engine {
    fn lock(&self) -> MutexGuard<'_, Option<Running>> {
        self.0.lock().unwrap_or_else(PoisonError::into_inner)
    }

    /// Starts the engine, unless it is already running.
    pub(crate) fn start(&self, app: &AppHandle, locations: &Locations) -> Result<()> {
        let mut running = self.lock();
        if let Some(engine) = running.as_mut()
            && engine.child.try_wait()?.is_none()
        {
            return Ok(());
        }
        std::fs::create_dir_all(locations.logs())?;
        let mut log = OpenOptions::new()
            .create(true)
            .append(true)
            .open(locations.logs().join(LOG_FILE))?;

        let mut child = process::background(locations.engine())
            .arg("--models")
            .arg(locations.models())
            .arg("serve")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()?;
        let (Some(stdin), Some(stdout), Some(stderr)) =
            (child.stdin.take(), child.stdout.take(), child.stderr.take())
        else {
            return Err(Error::EngineStopped);
        };

        let events_app = app.clone();
        let events = process::follow_lines("engine-events", stdout, move |line| {
            match serde_json::from_str::<serde_json::Value>(&line) {
                Ok(event) => {
                    if let Err(error) = events_app.emit(events::ENGINE, event) {
                        tracing::warn!(%error, "could not pass an engine event on");
                    }
                }
                Err(error) => {
                    tracing::warn!(%error, line, "the engine printed something that is not an event");
                }
            }
        })?;
        process::follow_lines("engine-log", stderr, move |line| {
            if let Err(error) = writeln!(log, "{line}") {
                tracing::warn!(%error, "could not write the engine's log");
            }
        })?;

        // The events end when the engine does: tell the interface, so it can say so.
        let stopped_app = app.clone();
        thread::Builder::new()
            .name("engine-watch".to_owned())
            .spawn(move || {
                match events.join() {
                    Ok(Ok(())) => {}
                    Ok(Err(error)) => tracing::warn!(%error, "reading the engine's events failed"),
                    Err(_) => tracing::error!("the thread reading the engine's events panicked"),
                }
                if let Err(error) = stopped_app.emit(events::ENGINE_STOPPED, ()) {
                    tracing::warn!(%error, "could not report that the engine stopped");
                }
            })?;

        *running = Some(Running { child, stdin });
        Ok(())
    }

    /// Writes one request to the engine.
    pub(crate) fn send(&self, request: &Request<'_>) -> Result<()> {
        let mut running = self.lock();
        let engine = running.as_mut().ok_or(Error::EngineStopped)?;
        let line = serde_json::to_string(request)?;
        writeln!(engine.stdin, "{line}")
            .and_then(|()| engine.stdin.flush())
            .map_err(|error| {
                if error.kind() == std::io::ErrorKind::BrokenPipe {
                    Error::EngineStopped
                } else {
                    error.into()
                }
            })
    }

    /// Stops the engine at once, with whatever dream it was dreaming.
    pub(crate) fn stop(&self) {
        if let Some(mut engine) = self.lock().take()
            && let Err(error) = engine.child.kill()
        {
            tracing::warn!(%error, "could not stop the engine");
        }
    }
}
