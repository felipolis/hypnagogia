//! The engine, running in the background while the Atelier is open.
//!
//! The Atelier starts `hypnagogia serve` from the engine's environment, writes
//! requests to it and passes every event it prints on to the interface as it
//! is: the protocol is the engine's (`hypnagogia_engine.service.messages`),
//! and the interface reads it. The one event the Atelier looks into is
//! `ready`, which the engine sends once: it is kept, so an interface that
//! loads again (a reload of the window) can be told the engine is ready.
//! The engine's own log goes to a file.

use std::fs::{File, OpenOptions};
use std::io::Write;
use std::path::Path;
use std::process::{Child, ChildStdin, Stdio};
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};
use std::thread;

use serde::Serialize;
use serde_json::Value;
use tauri::{AppHandle, Emitter};

use crate::error::{Context, Error, Result};
use crate::events;
use crate::locations::Locations;
use crate::process;

const LOG_FILE: &str = "engine.log";
/// The `type` of the event the engine sends once it is waiting for requests.
const READY_EVENT: &str = "ready";

/// A request, as the engine reads it.
#[derive(Debug, Serialize)]
#[serde(tag = "type", rename_all = "camelCase")]
pub(crate) enum Request<'a> {
    Dream {
        id: &'a str,
        settings: &'a Value,
        folder: &'a Path,
    },
    Cancel {
        id: &'a str,
    },
}

/// The engine's `ready` event, once it has sent it.
type Ready = Arc<Mutex<Option<Value>>>;

#[derive(Debug)]
struct Running {
    child: Child,
    stdin: ChildStdin,
    ready: Ready,
}

#[derive(Debug, Default)]
pub(crate) struct Engine(Mutex<Option<Running>>);

impl Engine {
    fn lock(&self) -> MutexGuard<'_, Option<Running>> {
        self.0.lock().unwrap_or_else(PoisonError::into_inner)
    }

    /// Starts the engine, unless it is already running; then it tells the
    /// interface again that it is ready, if it has said so already.
    pub(crate) fn start(&self, app: &AppHandle, locations: &Locations) -> Result<()> {
        let mut running = self.lock();
        if let Some(engine) = running.as_mut()
            && engine.child.try_wait()?.is_none()
        {
            let ready = engine
                .ready
                .lock()
                .unwrap_or_else(PoisonError::into_inner)
                .clone();
            if let Some(ready) = ready {
                app.emit(events::ENGINE, ready)?;
            }
            return Ok(());
        }
        let logs = locations.logs();
        std::fs::create_dir_all(&logs).context("create", &logs)?;
        let log_file = logs.join(LOG_FILE);
        let log = OpenOptions::new()
            .create(true)
            .append(true)
            .open(&log_file)
            .context("open", &log_file)?;

        let program = locations.engine();
        let mut child = process::helper(&program)
            .arg("--models")
            .arg(locations.models())
            .arg("serve")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()
            .context("start", &program)?;
        match follow(app, &mut child, log) {
            Ok((stdin, ready)) => {
                *running = Some(Running {
                    child,
                    stdin,
                    ready,
                });
                Ok(())
            }
            Err(error) => {
                // An engine nobody listens to would only hold the graphics card.
                process::end(&mut child, "the engine");
                Err(error)
            }
        }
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
        if let Some(mut engine) = self.lock().take() {
            process::end(&mut engine.child, "the engine");
        }
    }
}

/// Passes the engine's events on and writes its log, each on a thread of its
/// own; returns where to write its requests, and where its `ready` event goes.
fn follow(app: &AppHandle, child: &mut Child, mut log: File) -> Result<(ChildStdin, Ready)> {
    let (Some(stdin), Some(stdout), Some(stderr)) =
        (child.stdin.take(), child.stdout.take(), child.stderr.take())
    else {
        return Err(Error::Pipes("the engine"));
    };

    let ready = Ready::default();
    let events_ready = Arc::clone(&ready);
    let events_app = app.clone();
    let events = process::follow_lines("engine-events", stdout, move |line| {
        match serde_json::from_str::<Value>(&line) {
            Ok(event) => {
                if is_ready(&event) {
                    *events_ready.lock().unwrap_or_else(PoisonError::into_inner) =
                        Some(event.clone());
                }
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
    Ok((stdin, ready))
}

fn is_ready(event: &Value) -> bool {
    event.get("type").and_then(Value::as_str) == Some(READY_EVENT)
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::*;

    #[test]
    fn keeps_only_the_ready_event() {
        assert!(is_ready(&json!({ "type": "ready", "device": {} })));
        assert!(!is_ready(&json!({ "type": "step", "id": "a" })));
    }
}
