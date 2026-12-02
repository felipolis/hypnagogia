//! The models the engine has downloaded, and what each takes on disk, so the
//! user can see it and free the space.
//!
//! The engine keeps a folder per kind of model and, in it, one entry per
//! model, named by its id in the catalog (`vqgan/imagenet-16384`,
//! `clip/vit-b-32`). Anything else in those folders, such as an older
//! version's cache or a download left half done, is listed as it is, so it
//! can be removed too. A model that is removed is downloaded again the next
//! time a dream needs it.

use std::fs;
use std::path::{Component, Path};

use serde::{Deserialize, Serialize};

use crate::error::{Context, Error, Result};

/// What the engine names a file it is still downloading (`weights.py`'s `PARTIAL_SUFFIX`).
const PARTIAL_SUFFIX: &str = ".part";

/// The kinds of model, each in its own folder.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) enum Kind {
    Vqgan,
    Clip,
}

impl Kind {
    const ALL: [Self; 2] = [Self::Vqgan, Self::Clip];

    /// The engine's folder for this kind (`store.py`'s `VQGAN_FOLDER` and `CLIP_FOLDER`).
    fn folder(self) -> &'static str {
        match self {
            Self::Vqgan => "vqgan",
            Self::Clip => "clip",
        }
    }
}

/// One entry of a kind's folder, and the bytes it takes.
#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct Downloaded {
    kind: Kind,
    /// The entry's name: a model's id, or whatever else the folder holds.
    name: String,
    bytes: u64,
    /// Whether it holds a download that stopped before the end: the next dream that needs
    /// the model resumes it.
    partial: bool,
}

/// Everything in the folders of every kind, largest first.
pub(crate) fn list(models: &Path) -> Result<Vec<Downloaded>> {
    let mut downloaded = Vec::new();
    for kind in Kind::ALL {
        let folder = models.join(kind.folder());
        if !folder.is_dir() {
            continue;
        }
        for entry in fs::read_dir(&folder).context("read", &folder)? {
            let entry = entry.context("read", &folder)?;
            let Footprint { bytes, partial } = footprint(&entry.path())?;
            downloaded.push(Downloaded {
                kind,
                name: entry.file_name().to_string_lossy().into_owned(),
                bytes,
                partial,
            });
        }
    }
    downloaded.sort_by_key(|entry| std::cmp::Reverse(entry.bytes));
    Ok(downloaded)
}

/// Removes one entry of a kind's folder, and nothing outside it.
pub(crate) fn remove(models: &Path, kind: Kind, name: &str) -> Result<()> {
    // A single plain name: never a path that reaches into another folder.
    let mut parts = Path::new(name).components();
    if !matches!(
        (parts.next(), parts.next()),
        (Some(Component::Normal(_)), None)
    ) {
        return Err(Error::NotAModel(name.to_owned()));
    }
    let path = models.join(kind.folder()).join(name);
    let metadata = fs::symlink_metadata(&path).context("find", &path)?;
    if metadata.is_dir() {
        fs::remove_dir_all(&path).context("remove", &path)
    } else {
        fs::remove_file(&path).context("remove", &path)
    }
}

/// What a file or a folder takes on disk, and whether a download in it stopped midway.
#[derive(Debug, Default)]
struct Footprint {
    bytes: u64,
    partial: bool,
}

/// The footprint of a file or a folder, without following links out of it.
fn footprint(path: &Path) -> Result<Footprint> {
    let metadata = fs::symlink_metadata(path).context("read", path)?;
    if !metadata.is_dir() {
        return Ok(Footprint {
            bytes: metadata.len(),
            partial: path
                .file_name()
                .is_some_and(|name| name.to_string_lossy().ends_with(PARTIAL_SUFFIX)),
        });
    }
    let mut total = Footprint::default();
    for entry in fs::read_dir(path).context("read", path)? {
        let inside = footprint(&entry.context("read", path)?.path())?;
        total.bytes += inside.bytes;
        total.partial |= inside.partial;
    }
    Ok(total)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn scratch(name: &str) -> std::path::PathBuf {
        let models =
            std::env::temp_dir().join(format!("hypnagogia-models-{name}-{}", std::process::id()));
        fs::create_dir_all(models.join("vqgan").join("imagenet-16384")).unwrap();
        fs::create_dir_all(models.join("clip").join("vit-b-32")).unwrap();
        fs::write(models.join("vqgan/imagenet-16384/model.ckpt"), [0; 300]).unwrap();
        fs::write(models.join("vqgan/imagenet-16384/config.yaml"), [0; 20]).unwrap();
        fs::write(models.join("clip/vit-b-32/weights.safetensors"), [0; 100]).unwrap();
        fs::write(models.join("clip/CACHEDIR.TAG"), [0; 5]).unwrap();
        models
    }

    #[test]
    fn lists_every_model_with_its_size_largest_first() {
        let models = scratch("list");
        let listed = list(&models).unwrap();
        fs::remove_dir_all(&models).unwrap();
        let summary: Vec<_> = listed
            .iter()
            .map(|entry| (entry.kind, entry.name.as_str(), entry.bytes))
            .collect();
        assert_eq!(
            summary,
            [
                (Kind::Vqgan, "imagenet-16384", 320),
                (Kind::Clip, "vit-b-32", 100),
                (Kind::Clip, "CACHEDIR.TAG", 5),
            ]
        );
    }

    #[test]
    fn tells_a_model_whose_download_stopped_midway() {
        let models = scratch("partial");
        fs::create_dir_all(models.join("clip/rn50")).unwrap();
        fs::write(models.join("clip/rn50/weights.safetensors.part"), [0; 50]).unwrap();
        let listed = list(&models).unwrap();
        fs::remove_dir_all(&models).unwrap();
        let partial: Vec<_> = listed
            .iter()
            .map(|entry| (entry.name.as_str(), entry.partial))
            .collect();
        assert_eq!(
            partial,
            [
                ("imagenet-16384", false),
                ("vit-b-32", false),
                ("rn50", true),
                ("CACHEDIR.TAG", false),
            ]
        );
    }

    #[test]
    fn removes_a_model_and_leaves_the_others() {
        let models = scratch("remove");
        remove(&models, Kind::Vqgan, "imagenet-16384").unwrap();
        let left: Vec<_> = list(&models)
            .unwrap()
            .into_iter()
            .map(|entry| entry.name)
            .collect();
        fs::remove_dir_all(&models).unwrap();
        assert_eq!(left, ["vit-b-32", "CACHEDIR.TAG"]);
    }

    #[test]
    fn removes_nothing_outside_a_kind_folder() {
        let models = scratch("outside");
        let escaping = remove(&models, Kind::Clip, "../vqgan");
        let nested = remove(&models, Kind::Clip, "vit-b-32/weights.safetensors");
        let still_there = models.join("vqgan/imagenet-16384").is_dir();
        fs::remove_dir_all(&models).unwrap();
        assert!(matches!(escaping, Err(Error::NotAModel(_))));
        assert!(matches!(nested, Err(Error::NotAModel(_))));
        assert!(still_there);
    }
}
