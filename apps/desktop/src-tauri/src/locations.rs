//! Where the Atelier keeps things on disk.
//!
//! The engine, its Python and the models live in one folder named after the
//! app in the user's local data folder: the same folder the engine's command
//! line uses by default, so models downloaded by either are shared. Its paths
//! stay short, since `PyTorch`'s files are nested deep and Windows limits paths
//! to 260 characters unless long paths are turned on.

use std::path::PathBuf;

use tauri::{AppHandle, Manager};

use crate::error::Result;

const APP_FOLDER: &str = "Hypnagogia";
const SETTINGS_FILE: &str = "settings.json";

#[derive(Debug, Clone)]
pub(crate) struct Locations {
    root: PathBuf,
    config: PathBuf,
    /// Where dreams go unless the user picks another folder.
    pub(crate) default_dreams: PathBuf,
}

impl Locations {
    pub(crate) fn resolve(app: &AppHandle) -> Result<Self> {
        let paths = app.path();
        // Dreams are pictures: they go with the user's other pictures where the
        // system has such a folder.
        let pictures = paths.picture_dir().or_else(|_| paths.home_dir())?;
        Ok(Self {
            root: paths.local_data_dir()?.join(APP_FOLDER),
            config: paths.app_config_dir()?,
            default_dreams: pictures.join(APP_FOLDER),
        })
    }

    pub(crate) fn settings_file(&self) -> PathBuf {
        self.config.join(SETTINGS_FILE)
    }

    pub(crate) fn models(&self) -> PathBuf {
        self.root.join("models")
    }

    /// The logs of the Atelier, the engine and the installation, side by side.
    pub(crate) fn logs(&self) -> PathBuf {
        self.root.join("logs")
    }

    /// The folder every release of uv is unpacked into, one folder each.
    pub(crate) fn uv_releases(&self) -> PathBuf {
        self.root.join("bin")
    }

    /// uv, as unpacked from `release`: each release has a folder of its own,
    /// so an Atelier that pins a newer uv does not mistake an older one for it.
    pub(crate) fn uv(&self, release: &str) -> PathBuf {
        self.uv_releases().join(release).join(executable("uv"))
    }

    /// The Pythons uv installs.
    pub(crate) fn pythons(&self) -> PathBuf {
        self.root.join("python")
    }

    /// uv's downloads; the environment links to them instead of copying.
    pub(crate) fn cache(&self) -> PathBuf {
        self.root.join("cache")
    }

    /// The copy of the engine's project the environment is installed from.
    pub(crate) fn project(&self) -> PathBuf {
        self.root.join("project")
    }

    /// The Python environment the engine runs in.
    pub(crate) fn environment(&self) -> PathBuf {
        self.root.join("env")
    }

    /// The engine's command, as installed in its environment.
    pub(crate) fn engine(&self) -> PathBuf {
        let scripts = if cfg!(windows) { "Scripts" } else { "bin" };
        self.environment()
            .join(scripts)
            .join(executable("hypnagogia"))
    }

    /// Written last when the engine is installed: which version of the Atelier
    /// installed it.
    pub(crate) fn installed_marker(&self) -> PathBuf {
        self.root.join("installed.json")
    }
}

fn executable(name: &str) -> String {
    format!("{name}{}", std::env::consts::EXE_SUFFIX)
}
