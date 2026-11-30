//! uv, the tool that installs Python and the engine: downloaded once from its
//! official releases and checked against the SHA-256 pinned here before it
//! is unpacked.

use std::fs;
use std::io::Read;
use std::path::Path;

use sha2::{Digest, Sha256};

use crate::error::{Error, Result};

/// The release every Atelier installs, so every engine is installed the same way.
macro_rules! release_url {
    ($asset:literal) => {
        concat!(
            "https://github.com/astral-sh/uv/releases/download/0.13.10/",
            $asset
        )
    };
}

/// How a release's archive holds the `uv` binary.
#[derive(Debug, Clone, Copy)]
enum Archive {
    /// At the root of a zip file.
    #[cfg(windows)]
    Zip,
    /// In a folder named after the target, in a gzipped tarball.
    #[cfg(not(windows))]
    TarGz { folder: &'static str },
}

#[derive(Debug, Clone, Copy)]
struct Release {
    url: &'static str,
    /// From the `.sha256` file published with the release.
    sha256: &'static str,
    archive: Archive,
}

#[cfg(all(target_os = "windows", target_arch = "x86_64"))]
const RELEASE: Release = Release {
    url: release_url!("uv-x86_64-pc-windows-msvc.zip"),
    sha256: "297b3881fe1adfb922becc2c1613202abb41dc83ea5ff43d472aa087ca1f8683",
    archive: Archive::Zip,
};

#[cfg(all(target_os = "macos", target_arch = "aarch64"))]
const RELEASE: Release = Release {
    url: release_url!("uv-aarch64-apple-darwin.tar.gz"),
    sha256: "e419bf07533bdbf48795fc793601c834dd79db57a8c49ce8e25cfe3a8639958d",
    archive: Archive::TarGz {
        folder: "uv-aarch64-apple-darwin",
    },
};

#[cfg(all(target_os = "macos", target_arch = "x86_64"))]
const RELEASE: Release = Release {
    url: release_url!("uv-x86_64-apple-darwin.tar.gz"),
    sha256: "153e03197588204c04fc4c81cc4bafbfa4280222a385e4ee36a87aeec0ae63b4",
    archive: Archive::TarGz {
        folder: "uv-x86_64-apple-darwin",
    },
};

#[cfg(all(target_os = "linux", target_arch = "x86_64"))]
const RELEASE: Release = Release {
    url: release_url!("uv-x86_64-unknown-linux-gnu.tar.gz"),
    sha256: "bf65ac1a0af10f92c522d91ac096c7c0a39657647b155577e7836c2cbbb4526c",
    archive: Archive::TarGz {
        folder: "uv-x86_64-unknown-linux-gnu",
    },
};

#[cfg(all(target_os = "linux", target_arch = "aarch64"))]
const RELEASE: Release = Release {
    url: release_url!("uv-aarch64-unknown-linux-gnu.tar.gz"),
    sha256: "14590f644805a6234ffe071154340669e38137f38e60aa9629690119704107d2",
    archive: Archive::TarGz {
        folder: "uv-aarch64-unknown-linux-gnu",
    },
};

const CHUNK_BYTES: usize = 64 * 1024;

/// Downloads uv and unpacks its binary to `destination`, telling `progress`
/// how many bytes of how many have arrived.
pub(crate) fn install(destination: &Path, progress: impl Fn(u64, Option<u64>)) -> Result<()> {
    let archive = download(progress)?;
    let actual = hex(&Sha256::digest(&archive));
    if actual != RELEASE.sha256 {
        return Err(Error::Checksum {
            url: RELEASE.url,
            actual,
        });
    }
    if let Some(folder) = destination.parent() {
        fs::create_dir_all(folder)?;
    }
    unpack(&archive, RELEASE.archive, destination)
}

fn download(progress: impl Fn(u64, Option<u64>)) -> Result<Vec<u8>> {
    let failed = |source| Error::Download {
        url: RELEASE.url,
        source,
    };
    let mut response = reqwest::blocking::get(RELEASE.url)
        .and_then(reqwest::blocking::Response::error_for_status)
        .map_err(failed)?;
    let total = response.content_length();
    let mut archive = Vec::new();
    let mut chunk = vec![0; CHUNK_BYTES];
    loop {
        let read = response.read(&mut chunk)?;
        if read == 0 {
            return Ok(archive);
        }
        archive.extend_from_slice(&chunk[..read]);
        progress(archive.len() as u64, total);
    }
}

#[cfg(windows)]
fn unpack(archive: &[u8], Archive::Zip: Archive, destination: &Path) -> Result<()> {
    let unreadable = |error: zip::result::ZipError| Error::Unpack(error.to_string());
    let mut zip = zip::ZipArchive::new(std::io::Cursor::new(archive)).map_err(unreadable)?;
    let mut binary = zip.by_name("uv.exe").map_err(unreadable)?;
    let mut file = fs::File::create(destination)?;
    std::io::copy(&mut binary, &mut file)?;
    Ok(())
}

#[cfg(not(windows))]
fn unpack(archive: &[u8], Archive::TarGz { folder }: Archive, destination: &Path) -> Result<()> {
    let wanted = Path::new(folder).join("uv");
    let mut tarball = tar::Archive::new(flate2::read::GzDecoder::new(archive));
    for entry in tarball.entries()? {
        let mut entry = entry?;
        if entry.path()? == wanted {
            // Keeps the binary's permissions, so it can be run.
            entry.unpack(destination)?;
            return Ok(());
        }
    }
    Err(Error::Unpack(format!(
        "{} is not in the archive",
        wanted.display()
    )))
}

fn hex(bytes: &[u8]) -> String {
    const DIGITS: &[u8; 16] = b"0123456789abcdef";
    bytes
        .iter()
        .flat_map(|byte| {
            [
                DIGITS[usize::from(byte >> 4)],
                DIGITS[usize::from(byte & 0x0f)],
            ]
        })
        .map(char::from)
        .collect()
}
