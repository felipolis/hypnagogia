//! The user's choices, kept in a small JSON file.
//!
//! A file that cannot be read does not stop the Atelier: it runs with the
//! default choices, leaves the file as it is, and says why, so the user can
//! decide to replace it (any saved choice does).

use std::fs;
use std::path::{Path, PathBuf};
use std::sync::{Mutex, MutexGuard, PoisonError};

use serde::{Deserialize, Serialize};

use crate::atomic_file;
use crate::error::{Context, Result};
use crate::locations::Locations;

#[derive(Debug, Clone, Default, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct Settings {
    /// Where dreams are saved; the default folder when the user picked none.
    pub(crate) dreams_folder: Option<PathBuf>,
}

#[derive(Debug)]
struct Current {
    settings: Settings,
    /// Why the saved settings could not be read, until new ones replace them.
    unreadable: Option<String>,
}

/// The settings, loaded once and saved on every change.
#[derive(Debug)]
pub(crate) struct SettingsState {
    file: PathBuf,
    default_dreams: PathBuf,
    current: Mutex<Current>,
}

impl SettingsState {
    pub(crate) fn load(locations: &Locations) -> Self {
        let file = locations.settings_file();
        let current = match read(&file) {
            Ok(settings) => Current {
                settings,
                unreadable: None,
            },
            Err(error) => {
                tracing::error!(%error, "the settings cannot be read; using the defaults");
                Current {
                    settings: Settings::default(),
                    unreadable: Some(error.to_string()),
                }
            }
        };
        Self {
            file,
            default_dreams: locations.default_dreams.clone(),
            current: Mutex::new(current),
        }
    }

    fn lock(&self) -> MutexGuard<'_, Current> {
        self.current.lock().unwrap_or_else(PoisonError::into_inner)
    }

    pub(crate) fn get(&self) -> Settings {
        self.lock().settings.clone()
    }

    /// Why the saved settings could not be read, if they could not.
    pub(crate) fn unreadable(&self) -> Option<String> {
        self.lock().unreadable.clone()
    }

    pub(crate) fn dreams_folder(&self) -> PathBuf {
        self.lock()
            .settings
            .dreams_folder
            .clone()
            .unwrap_or_else(|| self.default_dreams.clone())
    }

    /// Saves `settings`, replacing the file whole, and uses them from now on.
    pub(crate) fn set(&self, settings: Settings) -> Result<()> {
        // Held while saving, so two changes at once cannot leave the file
        // saying one thing and the Atelier using the other.
        let mut current = self.lock();
        if let Some(parent) = self.file.parent() {
            fs::create_dir_all(parent).context("create", parent)?;
        }
        atomic_file::write(&self.file, serde_json::to_string_pretty(&settings)?)?;
        *current = Current {
            settings,
            unreadable: None,
        };
        Ok(())
    }
}

/// The saved settings; the defaults when none were saved yet.
fn read(file: &Path) -> Result<Settings> {
    match fs::read_to_string(file) {
        Ok(text) => serde_json::from_str(&text)
            .map_err(|source| std::io::Error::new(std::io::ErrorKind::InvalidData, source))
            .context("read", file),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(Settings::default()),
        Err(error) => Err(error).context("read", file),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn state(name: &str) -> (SettingsState, PathBuf) {
        let folder =
            std::env::temp_dir().join(format!("hypnagogia-settings-{name}-{}", std::process::id()));
        fs::create_dir_all(&folder).unwrap();
        let file = folder.join("settings.json");
        let state = SettingsState {
            current: Mutex::new(Current {
                settings: Settings::default(),
                unreadable: None,
            }),
            default_dreams: folder.join("dreams"),
            file: file.clone(),
        };
        (state, folder)
    }

    #[test]
    fn a_damaged_file_gives_the_defaults_and_says_why() {
        let (state, folder) = state("damaged");
        fs::write(&state.file, "{\"dreamsFolder\": ").unwrap();
        let outcome = read(&state.file);
        fs::remove_dir_all(&folder).unwrap();
        let message = outcome.unwrap_err().to_string();
        assert!(message.contains("settings.json"), "{message}");
    }

    #[test]
    fn saving_replaces_a_damaged_file() {
        let (state, folder) = state("replaced");
        fs::write(&state.file, "not json").unwrap();
        state.lock().unreadable = Some("damaged".to_owned());
        let chosen = folder.join("chosen");
        state
            .set(Settings {
                dreams_folder: Some(chosen.clone()),
            })
            .unwrap();
        let saved = read(&state.file).unwrap();
        fs::remove_dir_all(&folder).unwrap();
        assert_eq!(saved.dreams_folder, Some(chosen));
        assert_eq!(state.unreadable(), None);
    }
}
