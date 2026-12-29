//! Explicit, bounded host reads of files on an XP5 session's virtual SD slots.
use fujimod_emulator_session::Session;
use std::{fs::OpenOptions, io::Write as _, path::PathBuf};

const MAX_BYTES: usize = 96 * 1024 * 1024;

/// A single file to read from a virtual SD slot, with a caller-chosen host path.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct CardFileExport {
    slot: u8,
    card_path: String,
    destination: PathBuf,
}

impl CardFileExport {
    /// Parse SLOT:/CARD/PATH=DESTINATION; the destination is a host path, not a card name.
    pub fn parse(spec: &str) -> Result<Self, String> {
        const USAGE: &str = "--export-card-file takes SLOT:/CARD/PATH=DESTINATION";
        let (source, destination) = spec.split_once('=').ok_or(USAGE)?;
        let (slot, card_path) = source.split_once(':').ok_or(USAGE)?;
        let slot = match slot {
            "1" => 1,
            "2" => 2,
            _ => return Err("--export-card-file slot must be 1 or 2".into()),
        };
        let components = card_path.strip_prefix('/').ok_or(USAGE)?;
        if components
            .split('/')
            .any(|part| part.is_empty() || part == "." || part == "..")
            || card_path.chars().any(|ch| matches!(ch, '\\' | ':' | '\0'))
            || destination.is_empty()
            || destination.contains('\0')
        {
            return Err(USAGE.into());
        }
        Ok(Self {
            slot,
            card_path: card_path.into(),
            destination: PathBuf::from(destination),
        })
    }

    fn card_name(&self) -> String {
        let address = match self.slot {
            1 => super::loader_card::SLOT,
            2 => super::loader_card::SLOT_2,
            _ => unreachable!("validated SD slot"),
        };
        format!("{address:#x}")
    }

    pub(super) fn export(&self, session: &Session) -> Result<(), String> {
        self.export_from(|name, path| {
            let state = session.card_state(name)?;
            let revision = state.revision.ok_or("SD medium has no revision")?;
            session.card_read(name, path, Some(revision), MAX_BYTES)
        })
    }

    // Read first: missing/busy media and read bounds cannot leave a host output.
    // Only create a new host file; never overwrite an input or another export.
    fn export_from(
        &self,
        read: impl FnOnce(&str, &str) -> Result<Vec<u8>, String>,
    ) -> Result<(), String> {
        let bytes = read(&self.card_name(), &self.card_path)
            .map_err(|error| format!("SD slot {} {}: {error}", self.slot, self.card_path))?;
        let mut output = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&self.destination)
            .map_err(|error| format!("{}: {error}", self.destination.display()))?;
        output.write_all(&bytes).map_err(|error| {
            format!(
                "{}: {error}; newly created export may be incomplete",
                self.destination.display()
            )
        })?;
        eprintln!(
            "FUJIMOD XP5 card slot {} {}: {} bytes exported to {}",
            self.slot,
            self.card_path,
            bytes.len(),
            self.destination.display()
        );
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::{SystemTime, UNIX_EPOCH};

    #[test]
    fn card_export_parses_slots_and_explicit_destinations() {
        let first = CardFileExport::parse("1:/DCIM/100_FUJI/DSCF0001.JPG=output.JPG").unwrap();
        assert_eq!(first.card_name(), "0xff9b0000");
        assert_eq!(first.card_path, "/DCIM/100_FUJI/DSCF0001.JPG");
        assert_eq!(first.destination, PathBuf::from("output.JPG"));
        let second = CardFileExport::parse(r"2:/SECOND.JPG=C:\data\output=2.JPG").unwrap();
        assert_eq!(second.card_name(), "0xff9b4000");
        assert_eq!(second.destination, PathBuf::from(r"C:\data\output=2.JPG"));
        for invalid in [
            "",
            "3:/A.JPG=a",
            "0:/A.JPG=a",
            "sd:/A.JPG=a",
            "1:A.JPG=a",
            "1:/=a",
            "1:/A.JPG=",
            "1:/A.JPG",
            "1:/../A.JPG=a",
            "1:/a//b=c",
            "1:/./A.JPG=a",
            r"1:/a\b=c",
            "1:/a:b=c",
        ] {
            assert!(CardFileExport::parse(invalid).is_err(), "{invalid}");
        }
    }

    #[test]
    fn export_reads_requested_file_and_never_clobbers_existing_destination() {
        let directory = std::env::temp_dir().join(format!(
            "xp5-card-export-{}-{}",
            std::process::id(),
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        std::fs::create_dir(&directory).unwrap();
        let destination = directory.join("frame.jpg");
        let request = CardFileExport::parse(&format!(
            "1:/DCIM/100_FUJI/A.JPG={}",
            destination.display()
        ))
        .unwrap();
        let read = |name: &str, path: &str| {
            assert_eq!(name, "0xff9b0000");
            assert_eq!(path, "/DCIM/100_FUJI/A.JPG");
            Ok(b"card bytes".to_vec())
        };
        request.export_from(read).unwrap();
        assert_eq!(std::fs::read(&destination).unwrap(), b"card bytes");
        assert!(
            request
                .export_from(|_, _| Ok(b"replacement".to_vec()))
                .is_err()
        );
        assert_eq!(std::fs::read(&destination).unwrap(), b"card bytes");
        let missing = CardFileExport::parse(&format!(
            "2:/MISSING.JPG={}",
            directory.join("missing.jpg").display()
        ))
        .unwrap();
        assert!(
            missing
                .export_from(|_, _| Err("SD medium is busy".into()))
                .is_err()
        );
        assert!(!missing.destination.exists());
        std::fs::remove_file(destination).unwrap();
        std::fs::remove_dir(directory).unwrap();
    }
}
