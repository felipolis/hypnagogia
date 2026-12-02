//! Replacing a file whole or not at all.
//!
//! A file written in place is left half-written when the app is stopped or the
//! computer loses power midway, and a half-written settings file or uv binary
//! breaks every later launch. So the new contents go to a file beside it, are
//! flushed to the disk, and only then take the old file's name: a rename
//! within one folder replaces the file in one step.

use std::fs::{self, OpenOptions};
use std::io::ErrorKind;
use std::path::{Path, PathBuf};

use crate::error::{Context, Result};

/// Added to the file's name while its new contents are being written.
const PARTIAL_SUFFIX: &str = ".partial";

/// Replaces `path` with what `write` writes to the path it is given.
pub(crate) fn replace(path: &Path, write: impl FnOnce(&Path) -> Result<()>) -> Result<()> {
    let partial = partial_path(path);
    // A partial file left by an earlier attempt is worthless.
    match fs::remove_file(&partial) {
        Err(error) if error.kind() != ErrorKind::NotFound => {
            return Err(error).context("remove", &partial);
        }
        _ => {}
    }
    write(&partial)?;
    // Windows only flushes a file opened for writing.
    OpenOptions::new()
        .write(true)
        .open(&partial)
        .and_then(|file| file.sync_all())
        .context("save", &partial)?;
    fs::rename(&partial, path).context("replace", path)
}

/// Writes `contents` as the whole of `path`.
pub(crate) fn write(path: &Path, contents: impl AsRef<[u8]>) -> Result<()> {
    replace(path, |partial| {
        fs::write(partial, contents).context("write", partial)
    })
}

fn partial_path(path: &Path) -> PathBuf {
    let mut name = path.as_os_str().to_owned();
    name.push(PARTIAL_SUFFIX);
    PathBuf::from(name)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn scratch(name: &str) -> PathBuf {
        let folder =
            std::env::temp_dir().join(format!("hypnagogia-atomic-{name}-{}", std::process::id()));
        fs::create_dir_all(&folder).unwrap();
        folder
    }

    #[test]
    fn replaces_the_whole_file_and_leaves_nothing_beside_it() {
        let folder = scratch("replace");
        let file = folder.join("settings.json");
        fs::write(&file, "old and longer").unwrap();
        write(&file, "new").unwrap();
        let left: Vec<_> = fs::read_dir(&folder).unwrap().collect();
        let contents = fs::read_to_string(&file).unwrap();
        fs::remove_dir_all(&folder).unwrap();
        assert_eq!(contents, "new");
        assert_eq!(left.len(), 1);
    }

    #[test]
    fn keeps_the_old_file_when_writing_fails() {
        let folder = scratch("failure");
        let file = folder.join("settings.json");
        fs::write(&file, "old").unwrap();
        let outcome = replace(&file, |partial| {
            fs::write(partial, "half").context("write", partial)?;
            Err(std::io::Error::other("stopped midway")).context("write", partial)
        });
        let contents = fs::read_to_string(&file).unwrap();
        fs::remove_dir_all(&folder).unwrap();
        assert!(outcome.is_err());
        assert_eq!(contents, "old");
    }
}
