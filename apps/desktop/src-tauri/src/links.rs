//! The web pages the Atelier links to. The interface names one and the
//! address is decided here: the system opens whatever it is given, programs
//! and local files included, so the window never hands it an address.

use serde::Deserialize;

#[derive(Debug, Clone, Copy, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) enum Link {
    /// The gallery, and how dreaming works.
    Website,
    /// The source code.
    Repository,
}

impl Link {
    pub(crate) fn url(self) -> &'static str {
        match self {
            Self::Website => "https://hypnagogia.felipolis.workers.dev",
            Self::Repository => "https://github.com/felipolis/hypnagogia",
        }
    }
}
