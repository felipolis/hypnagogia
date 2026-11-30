//! The names of the events the Atelier sends its interface.

/// How far preparing the atelier has come (`install::Progress`).
pub(crate) const INSTALL: &str = "install";
/// Something the engine reported, exactly as it reported it.
pub(crate) const ENGINE: &str = "engine";
/// The engine stopped, whether it was asked to or not.
pub(crate) const ENGINE_STOPPED: &str = "engine-stopped";
