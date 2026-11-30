//! The user's choices, kept in a small JSON file.

use std::fs;
use std::path::PathBuf;
use std::sync::{Mutex, MutexGuard, PoisonError};

use serde::{Deserialize, Serialize};

use crate::error::Result;
use crate::locations::Locations;

#[derive(Debug, Clone, Default, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct Settings {
    /// Where dreams are saved; the default folder when the user picked none.
    pub(crate) dreams_folder: Option<PathBuf>,
}

/// The settings, loaded once and saved on every change.
#[derive(Debug)]
pub(crate) struct SettingsState {
    file: PathBuf,
    default_dreams: PathBuf,
    current: Mutex<Settings>,
}

impl SettingsState {
    pub(crate) fn load(locations: &Locations) -> Result<Self> {
        let file = locations.settings_file();
        let current = match fs::read_to_string(&file) {
            Ok(text) => serde_json::from_str(&text)?,
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => Settings::default(),
            Err(error) => return Err(error.into()),
        };
        Ok(Self {
            file,
            default_dreams: locations.default_dreams.clone(),
            current: Mutex::new(current),
        })
    }

    fn lock(&self) -> MutexGuard<'_, Settings> {
        self.current.lock().unwrap_or_else(PoisonError::into_inner)
    }

    pub(crate) fn get(&self) -> Settings {
        self.lock().clone()
    }

    pub(crate) fn dreams_folder(&self) -> PathBuf {
        self.lock()
            .dreams_folder
            .clone()
            .unwrap_or_else(|| self.default_dreams.clone())
    }

    pub(crate) fn set(&self, settings: Settings) -> Result<()> {
        if let Some(parent) = self.file.parent() {
            fs::create_dir_all(parent)?;
        }
        fs::write(&self.file, serde_json::to_string_pretty(&settings)?)?;
        *self.lock() = settings;
        Ok(())
    }
}
