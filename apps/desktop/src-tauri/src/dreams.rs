//! The dreams the user has made, one folder each in their dreams folder.
//!
//! A folder is named after when its dream began and what it was asked to
//! dream, so the folder listing reads like a diary; the name is also the
//! dream's id.

use std::fs;
use std::path::{Path, PathBuf};

use chrono::{DateTime, Local};
use serde::Serialize;

use crate::error::Result;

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

/// A new dream's id, and the folder it will be saved in.
pub(crate) fn new_folder(dreams: &Path, prompt: &str, now: DateTime<Local>) -> (String, PathBuf) {
    let base = format!("{} {}", now.format(TIME_FORMAT), file_name(prompt));
    let base = base.trim_end().to_owned();
    let mut id = base.clone();
    let mut copy = 1;
    while dreams.join(&id).exists() {
        copy += 1;
        id = format!("{base} {copy}");
    }
    let folder = dreams.join(&id);
    (id, folder)
}

/// Every finished dream, newest first.
pub(crate) fn list(dreams: &Path) -> Result<Vec<SavedDream>> {
    if !dreams.exists() {
        return Ok(Vec::new());
    }
    let mut saved = Vec::new();
    for entry in fs::read_dir(dreams)? {
        let entry = entry?;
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

    #[test]
    fn numbers_a_dream_that_starts_in_the_same_second_as_another() {
        let dreams = std::env::temp_dir().join("hypnagogia-dream-names");
        let now = Local::now();
        let (first, folder) = new_folder(&dreams, "an owl", now);
        fs::create_dir_all(&folder).unwrap();
        let (second, _) = new_folder(&dreams, "an owl", now);
        fs::remove_dir_all(&dreams).unwrap();
        assert_eq!(second, format!("{first} 2"));
    }
}
