//! The dreams the user has made, one folder each in their dreams folder.
//!
//! A folder is named after when its dream began and what it was asked to
//! dream, so the folder listing reads like a diary; the name is also the
//! dream's id.

use std::collections::HashSet;
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::{Mutex, PoisonError};

use chrono::{DateTime, Local};
use serde::Serialize;

use crate::error::{Context, Error, Result};

const IMAGE_NAME: &str = "dream.png";
const VIDEO_NAME: &str = "dream.mp4";
const RECIPE_NAME: &str = "recipe.json";
/// Enough of the prompt to recognize the dream by, short enough for any file system.
const MAX_NAME_CHARS: usize = 48;
const TIME_FORMAT: &str = "%Y-%m-%d %H.%M.%S";

/// A finished dream, as the interface shows it.
#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct SavedDream {
    id: String,
    folder: PathBuf,
    image: PathBuf,
    video: PathBuf,
    /// The recipe the engine saved, as it saved it.
    recipe: serde_json::Value,
}

/// The ids given to dreams while the Atelier is open. The engine creates a
/// dream's folder only when it starts dreaming it, so a folder that does not
/// exist yet may still be taken by a dream that is waiting its turn.
#[derive(Debug, Default)]
pub(crate) struct Ids(Mutex<HashSet<String>>);

impl Ids {
    /// A new dream's id, unlike any folder in `dreams` and any id given
    /// before, and the folder it will be saved in.
    pub(crate) fn new_folder(
        &self,
        dreams: &Path,
        prompt: &str,
        now: DateTime<Local>,
    ) -> (String, PathBuf) {
        let mut given = self.0.lock().unwrap_or_else(PoisonError::into_inner);
        let base = format!("{} {}", now.format(TIME_FORMAT), file_name(prompt));
        let base = base.trim_end().to_owned();
        let mut id = base.clone();
        let mut copy = 1;
        while given.contains(&id) || dreams.join(&id).exists() {
            copy += 1;
            id = format!("{base} {copy}");
        }
        given.insert(id.clone());
        let folder = dreams.join(&id);
        (id, folder)
    }
}

/// Fails unless `path` is in the dreams folder: the only place on disk the
/// interface may ask to show.
pub(crate) fn ensure_inside(dreams: &Path, path: &Path) -> Result<()> {
    // Compared resolved, so `..` and links cannot lead out of the folder.
    let folder = dreams.canonicalize().context("find", dreams)?;
    let resolved = path.canonicalize().context("find", path)?;
    if resolved.starts_with(&folder) {
        Ok(())
    } else {
        Err(Error::OutsideDreams(path.to_owned()))
    }
}

/// Moves one dream's folder to the system's trash, where the user can still
/// bring it back. Only a folder directly in the dreams folder can go: never
/// the dreams folder itself, nor anything deeper or elsewhere.
pub(crate) fn trash(dreams: &Path, folder: &Path) -> Result<()> {
    let dreams = dreams.canonicalize().context("find", dreams)?;
    let resolved = folder.canonicalize().context("find", folder)?;
    if resolved.parent() != Some(dreams.as_path()) || !resolved.is_dir() {
        return Err(Error::NotADream(folder.to_owned()));
    }
    trash::delete(&resolved).map_err(|source| Error::Trash {
        path: folder.to_owned(),
        source: Box::new(source),
    })
}

/// Every finished dream, newest first.
pub(crate) fn list(dreams: &Path) -> Result<Vec<SavedDream>> {
    if !dreams.exists() {
        return Ok(Vec::new());
    }
    let mut saved = Vec::new();
    for entry in fs::read_dir(dreams).context("read", dreams)? {
        let entry = entry.context("read", dreams)?;
        let folder = entry.path();
        let recipe_file = folder.join(RECIPE_NAME);
        // The recipe is the last file a dream saves: without it, the dream is not finished.
        if !recipe_file.is_file() {
            continue;
        }
        // One damaged recipe should not hide every other dream.
        let recipe = match read_recipe(&recipe_file) {
            Ok(recipe) => recipe,
            Err(error) => {
                tracing::warn!(%error, path = %recipe_file.display(), "skipping a dream whose recipe cannot be read");
                continue;
            }
        };
        saved.push(SavedDream {
            id: entry.file_name().to_string_lossy().into_owned(),
            image: folder.join(IMAGE_NAME),
            video: folder.join(VIDEO_NAME),
            recipe,
            folder,
        });
    }
    // Ids begin with the date and time, so sorting them sorts the dreams by age.
    saved.sort_by(|a, b| b.id.cmp(&a.id));
    Ok(saved)
}

fn read_recipe(file: &Path) -> Result<serde_json::Value> {
    Ok(serde_json::from_str(&fs::read_to_string(file)?)?)
}

/// The prompt, kept to lowercase letters, digits and single spaces.
fn file_name(prompt: &str) -> String {
    let words: String = prompt
        .chars()
        .map(|character| {
            if character.is_alphanumeric() {
                character
            } else {
                ' '
            }
        })
        .flat_map(char::to_lowercase)
        .collect();
    words
        .split_whitespace()
        .collect::<Vec<_>>()
        .join(" ")
        .chars()
        .take(MAX_NAME_CHARS)
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn names_folders_after_the_prompt_in_plain_words() {
        assert_eq!(
            file_name("A lighthouse | fog:-0.5, Trending on ArtStation!"),
            "a lighthouse fog 0 5 trending on artstation"
        );
    }

    #[test]
    fn keeps_folder_names_short() {
        assert_eq!(
            file_name(&"word ".repeat(40)).chars().count(),
            MAX_NAME_CHARS
        );
    }

    fn scratch(name: &str) -> PathBuf {
        let folder =
            std::env::temp_dir().join(format!("hypnagogia-dreams-{name}-{}", std::process::id()));
        fs::create_dir_all(&folder).unwrap();
        folder
    }

    #[test]
    fn numbers_a_dream_that_starts_in_the_same_second_as_a_saved_one() {
        let dreams = scratch("saved");
        let now = Local::now();
        let (first, folder) = Ids::default().new_folder(&dreams, "an owl", now);
        fs::create_dir_all(&folder).unwrap();
        let (second, _) = Ids::default().new_folder(&dreams, "an owl", now);
        fs::remove_dir_all(&dreams).unwrap();
        assert_eq!(second, format!("{first} 2"));
    }

    #[test]
    fn numbers_a_dream_asked_for_in_the_same_second_as_a_waiting_one() {
        let dreams = scratch("waiting");
        let ids = Ids::default();
        let now = Local::now();
        let (first, _) = ids.new_folder(&dreams, "an owl", now);
        let (second, _) = ids.new_folder(&dreams, "an owl", now);
        let left = fs::read_dir(&dreams).unwrap().count();
        fs::remove_dir_all(&dreams).unwrap();
        assert_eq!(second, format!("{first} 2"));
        assert_eq!(left, 0, "no folder is made before the engine dreams");
    }

    #[test]
    fn shows_only_what_is_in_the_dreams_folder() {
        let root = scratch("inside");
        let dreams = root.join("dreams");
        let dream = dreams.join("an owl");
        fs::create_dir_all(&dream).unwrap();
        let inside_it = ensure_inside(&dreams, &dream);
        let escaping = ensure_inside(&dreams, &dream.join("..").join(".."));
        fs::remove_dir_all(&root).unwrap();
        assert!(inside_it.is_ok());
        assert!(matches!(escaping, Err(Error::OutsideDreams(_))));
    }

    #[test]
    fn trashes_only_a_dream_folder_directly_in_the_dreams_folder() {
        let root = scratch("trash");
        let dreams = root.join("dreams");
        let dream = dreams.join("an owl");
        fs::create_dir_all(&dream).unwrap();
        fs::write(dream.join(RECIPE_NAME), b"{}").unwrap();
        let the_folder_itself = trash(&dreams, &dreams);
        let a_file_in_a_dream = trash(&dreams, &dream.join(RECIPE_NAME));
        let outside = trash(&dreams, &root);
        let still_there = dream.join(RECIPE_NAME).is_file();
        fs::remove_dir_all(&root).unwrap();
        assert!(matches!(the_folder_itself, Err(Error::NotADream(_))));
        assert!(matches!(a_file_in_a_dream, Err(Error::NotADream(_))));
        assert!(matches!(outside, Err(Error::NotADream(_))));
        assert!(still_there);
    }
}
